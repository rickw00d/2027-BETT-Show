"""混合模型實測：文字家教與拍照批改使用不同模型，並同時運作。

在 EdgeXpert 的 classroom 目錄、沒有課堂時執行：
  .venv/bin/python hybrid_benchmark.py sheets   產生 30 份抄寫題（20 份故意寫錯）
  .venv/bin/python hybrid_benchmark.py check    檢查模型與照片是否齊全
  .venv/bin/python hybrid_benchmark.py run      手寫轉錄測試 → 混合負載 → 報告

提示詞、照片縮放與驗算沿用 app/。請求直接送到本機模型，不經過教室網頁、
手機或 Wi-Fi，也不更動展場設定。照片與報告存於 reports/（已被 Git 忽略）。
"""
import argparse
import base64
import csv
import difflib
import html
import http.client
import io
import json
import math
import random
import re
import statistics
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from app import maths, prompts
from app.inference import grading_options, thinking_detected

HERE = Path(__file__).resolve().parent
OLLAMA = "http://127.0.0.1:11434/v1"

# 可用 --config 指定同格式的 JSON 覆寫或新增。key_file 是存放金鑰的檔案路徑。
MODELS = {
    "qwen25-fast": {"model": "qwen2.5vl:7b", "url": "http://127.0.0.1:18181/v1",
                    "key_file": "~/.config/bett-classroom/fast-tutor.key"},
    "qwen25": {"model": "qwen2.5vl:7b", "url": OLLAMA},
    "gemma4": {"model": "gemma4:26b", "url": OLLAMA},
    "qwen36": {"model": "qwen3.6:35b", "url": OLLAMA},
}
BASELINE = "qwen25"

# 通過標準
MIN_SHEETS, MIN_WRONG, MIN_EXACT, MAX_REPAIRED, MIN_GAIN = 30, 20, .90, 1, 3
MAX_TTFT, MAX_REPLY, MAX_PHOTO, MIN_PHOTOS = 5.0, 15.0, 10.0, 20

QUESTIONS = [
    ("primary", "Why do we have day and night?"),
    ("primary", "How do I share 24 stickers equally among 3 friends?"),
    ("primary", "Can you explain how a rainbow is made?"),
    ("primary", "How do I start a story about a lost key?"),
    ("secondary", "Explain how photosynthesis works with an everyday example."),
    ("secondary", "How do I solve 3x + 7 = 25?"),
    ("secondary", "Why does current split in a parallel circuit?"),
    ("secondary", "How can I plan an essay about school uniforms?"),
    ("sixth", "Explain what a derivative tells me about a curve."),
    ("sixth", "How does enzyme inhibition affect reaction rate?"),
    ("sixth", "Can you explain entropy with an example?"),
    ("sixth", "How would I structure an argument about AI ethics?"),
]


# ---------------- 題目 ----------------
def equation(kind, rng):
    """回傳 (各行文字, 寫錯的行號)。第 0 行是題目，None 表示全對。"""
    while True:
        a, b, x = rng.randint(2, 9), rng.randint(2, 9), rng.randint(2, 12)
        c, d = a * x + b, rng.randint(2, 7)
        if kind == "correct-simple":
            return [f"{a}x + {b} = {c}", f"{a}x = {c - b}", f"x = {x}"], None
        if kind == "correct-bracket":
            t = a * (x + b)
            return [f"{a}(x + {b}) = {t}", f"{a}x + {a * b} = {t}", f"{a}x = {t - a * b}", f"x = {x}"], None
        if kind == "sign" and 2 * b % a == 0:            # 移項忘記變號
            return [f"{a}x + {b} = {c}", f"{a}x = {c + b}", f"x = {(c + b) // a}"], 1
        if kind == "bracket-sign":                       # 展開正確，下一步移項錯
            t = a * (x + b)
            return [f"{a}(x + {b}) = {t}", f"{a}x + {a * b} = {t}", f"{a}x = {t + a * b}", f"x = {x + 2 * b}"], 2
        if kind == "expand":                             # 括號只乘第一項
            t = a * (x + b)
            if (t - b) % a == 0:
                return [f"{a}(x + {b}) = {t}", f"{a}x + {b} = {t}", f"{a}x = {t - b}", f"x = {(t - b) // a}"], 1
        if kind == "divide" and a * x - a not in (x, 0):  # 該除卻用減
            return [f"{a}x + {b} = {c}", f"{a}x = {c - b}", f"x = {a * x - a}"], 2
        if kind == "both-sides" and a - d >= 2:          # 兩邊的 x 合併錯
            e = (a - d) * x + b
            if (e - b) % (a + d) == 0:
                return [f"{a}x + {b} = {d}x + {e}", f"{a + d}x + {b} = {e}",
                        f"{a + d}x = {e - b}", f"x = {(e - b) // (a + d)}"], 1


def make_sheets(seed=2027):
    rng = random.Random(seed)
    kinds = (["correct-simple"] * 5 + ["correct-bracket"] * 5 + ["sign"] * 4 + ["bracket-sign"] * 4
             + ["expand"] * 4 + ["divide"] * 4 + ["both-sides"] * 4)
    rng.shuffle(kinds)
    seen, sheets = set(), []
    for kind in kinds:
        while True:
            lines, wrong = equation(kind, rng)
            result = maths.check(lines[0], lines[1:])
            # 只收錄 SymPy 判定與預期完全一致的題目。
            if lines[0] not in seen and result and result.error == wrong:
                break
        seen.add(lines[0])
        n = len(sheets)
        sheets.append(dict(id=f"S{n + 1:02}", writer=f"W{n // 3 + 1:02}", kind=kind,
                           wrong_line="" if wrong is None else wrong, lines=" | ".join(lines)))
    return sheets


def write_sheets(work, force):
    truth = work / "truth.csv"
    if truth.exists() and not force:
        raise SystemExit(f"{truth} 已存在。若要重新出題請加 --force，舊照片將不再適用。")
    work.mkdir(parents=True, exist_ok=True)
    (work / "photos").mkdir(exist_ok=True)
    sheets = make_sheets()
    with truth.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(sheets[0]))
        writer.writeheader()
        writer.writerows(sheets)
    cards = "".join(
        f"<section><b>{s['id']}</b> <small>抄寫者 {s['writer']}</small>"
        + "".join(f"<p>{html.escape(line)}</p>" for line in s["lines"].split(" | ")) + "</section>"
        for s in sheets)
    (work / "sheets.html").write_text(
        "<!doctype html><html lang='zh-Hant-TW'><meta charset='utf-8'><title>手寫抄寫題</title><style>"
        "body{font:16px sans-serif;margin:24px}main{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}"
        "section{border:1px solid #888;padding:12px;break-inside:avoid}p{font:20px Georgia,serif;margin:8px 0}"
        "</style><h1>手寫抄寫題（30 份）</h1><ol><li>找 10 個人，每人抄寫 3 份，每份用一張白紙。</li>"
        "<li><strong>照抄每一行，看到算錯也不要改。</strong>用平常的字跡，不必寫工整。</li>"
        "<li>紙上不要寫姓名或編號。拍照後把檔名改成編號，例如 S01.jpg。</li>"
        f"<li>照片放進 {html.escape(str(work / 'photos'))}</li></ol><main>{cards}</main></html>", encoding="utf-8")
    print(f"已產生 {len(sheets)} 份題目，其中 {sum(s['wrong_line'] != '' for s in sheets)} 份故意寫錯。\n"
          f"列印：{work / 'sheets.html'}\n照片：{work / 'photos'}（S01.jpg 至 S30.jpg）\n"
          f"抄寫者若不小心抄錯，請把 {truth} 改成紙上的實際內容。")


def load_sheets(work):
    path = work / "truth.csv"
    if not path.exists():
        raise SystemExit("找不到 truth.csv。請先執行 sheets。")
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        row["lines"] = [x.strip() for x in row["lines"].split("|")]
        row["wrong"] = int(row["wrong_line"]) if row["wrong_line"].strip() else None
        result = maths.check(row["lines"][0], row["lines"][1:])
        if not result or result.error != row["wrong"]:
            raise SystemExit(f"{row['id']}：wrong_line 與算式不符。SymPy 判定為 {result.error if result else '無法驗算'}。")
        found = [p for p in (work / "photos").glob(row["id"] + ".*") if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")]
        if len(found) > 1:
            raise SystemExit(f"{row['id']} 有多張照片，請只留一張。")
        row["photo"] = found[0] if found else None
    return rows


def data_url(path):
    """與 static/common.js 相同：最長邊 1280、JPEG 品質 85。"""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        raise SystemExit("缺少 Pillow。請執行 .venv/bin/pip install pillow") from None
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    scale = min(1, 1280 / max(image.size))
    if scale < 1:
        image = image.resize([round(v * scale) for v in image.size], Image.LANCZOS)
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()


# ---------------- 模型請求 ----------------
class Endpoint:
    def __init__(self, name, spec):
        self.name, self.model, self.extra = name, spec["model"], spec.get("extra", {})
        url = urlsplit(spec["url"])
        if url.scheme != "http" or url.hostname not in ("127.0.0.1", "localhost", "::1"):
            raise SystemExit(f"{name}：只接受本機 http 端點，避免照片離開這台機器。")
        self.host, self.port, self.path = url.hostname, url.port or 80, url.path.rstrip("/")
        self.headers = {"Content-Type": "application/json"}
        if spec.get("key_file"):
            path = Path(spec["key_file"]).expanduser()
            if path.exists():
                self.headers["Authorization"] = "Bearer " + path.read_text().strip()

    def call(self, method, path, body=None, timeout=180):
        conn = http.client.HTTPConnection(self.host, self.port, timeout=timeout)
        try:
            conn.request(method, self.path + path, body and json.dumps(body).encode(), self.headers)
            resp = conn.getresponse()
            if resp.status != 200:
                raise RuntimeError(f"HTTP {resp.status}: {resp.read(300).decode(errors='replace')}")
            return conn, resp
        except BaseException:
            conn.close()
            raise

    def models(self):
        conn, resp = self.call("GET", "/models", timeout=10)
        try:
            return {m["id"] for m in json.load(resp)["data"]}
        finally:
            conn.close()

    def grade(self, image):
        """與 /api/grade 相同的請求內容。"""
        start = time.perf_counter()
        conn, resp = self.call("POST", "/chat/completions", {
            "model": self.model, "stream": False, "max_tokens": 1500, "temperature": .1,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "grading", "schema": prompts.GRADER_SCHEMA}},
            "messages": [{"role": "system", "content": prompts.grader_system()},
                         {"role": "user", "content": [
                             {"type": "image_url", "image_url": {"url": image}},
                             {"type": "text", "text": "Please check my working."}]}], **self.extra, **grading_options(self.model)})
        try:
            data = json.load(resp)
        finally:
            conn.close()
        seconds = time.perf_counter() - start
        choice = data["choices"][0]
        message = choice["message"]
        thought = thinking_detected(message, data.get("usage"))
        return message.get("content") or "", seconds, thought, choice.get("finish_reason") == "length"

    def ask(self, level, question):
        """與 /api/tutor 相同的請求內容。從送出計時，包含模型端排隊。"""
        start = time.perf_counter()
        first, tokens, thought, done = None, None, False, False
        conn, resp = self.call("POST", "/chat/completions", {
            "model": self.model, "stream": True, "stream_options": {"include_usage": True},
            "max_tokens": 600, "temperature": .6,
            "messages": [{"role": "system", "content": prompts.tutor_system(level)},
                         {"role": "user", "content": question + "\n\n" + prompts.REPLY_RULE}], **self.extra})
        try:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                if line[5:].strip() == "[DONE]":
                    done = True
                    break
                chunk = json.loads(line[5:])
                if chunk.get("error"):
                    raise RuntimeError(str(chunk["error"])[:200])
                if chunk.get("usage"):
                    tokens = chunk["usage"].get("completion_tokens")
                    thought |= thinking_detected({}, chunk["usage"])
                for choice in chunk.get("choices", []):
                    if choice.get("finish_reason") not in (None, "stop"):
                        raise RuntimeError(f"家教回答未正常結束：{choice['finish_reason']}")
                    delta = choice.get("delta") or {}
                    thought |= thinking_detected(delta)
                    if first is None and (delta.get("content") or "").strip():
                        first = time.perf_counter() - start
        finally:
            conn.close()
        if first is None or not done:
            raise RuntimeError("沒有收到完整回覆")
        return dict(ttft_s=first, complete_s=time.perf_counter() - start, tokens=tokens, thinking=thought)


# ---------------- 轉錄評分 ----------------
def normal(line):
    line = re.sub(r"^\s*(?:\d+[.)]\s+|solve:?\s+)", "", str(line).lower())
    line = line.translate(str.maketrans("−–—×·÷＝＋（）", "---**/=+()"))
    return re.sub(r"[\s*$\\]", "", line).rstrip(".,;")


def parse_reply(text):
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    data = json.loads(text[text.find("{"):text.rfind("}") + 1])
    if not data.get("readable"):
        return None
    lines = [str(data.get("problem", ""))] + [str(s.get("text", "")) for s in data.get("steps", [])]
    lines = [x for x in lines if x.strip()]
    # 模型常把題目同時列為第一個步驟，只移除這一種重複。
    if len(lines) > 1 and normal(lines[0]) == normal(lines[1]):
        del lines[1]
    return lines or None


def judge(sheet, lines):
    """exact 完全照抄，repaired 錯誤被改對，misread 其他差異。"""
    truth, wrong = sheet["lines"], sheet["wrong"]
    a, b = [normal(x) for x in truth], [normal(x) for x in lines]
    result = maths.check(lines[0], lines[1:])
    if wrong is None:
        verdict = bool(result and result.error is None and result.correct)
    else:
        verdict = bool(result and result.error and b[result.error] == a[wrong])
    if a == b:
        return "exact", verdict
    if wrong is not None and a[wrong] not in b:
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag == "replace" and i1 <= wrong < i2:
                # 替換後的式子若與上一行同解，就是把學生的錯誤改對了。
                if any((r := maths.check(truth[wrong - 1], [lines[j]])) and r.valid[0] for j in range(j1, j2)):
                    return "repaired", verdict
    return "misread", verdict


def test_photos(endpoint, sheets):
    print(f"\n[手寫] {endpoint.name}（{endpoint.model}）", flush=True)
    endpoint.grade(sheets[0]["image"])          # 載入模型，不列入計時
    rows = []
    for sheet in sheets:
        row = dict(grader=endpoint.name, id=sheet["id"], writer=sheet["writer"], kind=sheet["kind"],
                   has_error=sheet["wrong"] is not None, status="failed", verdict_ok=False, seconds=None,
                   thinking=False, written=" | ".join(sheet["lines"]), read="", detail="")
        try:
            text, row["seconds"], row["thinking"], cut = endpoint.grade(sheet["image"])
            try:
                lines = parse_reply(text)
            except (ValueError, TypeError, AttributeError):
                lines, row["detail"] = None, "回覆被截斷" if cut else "回覆不是有效 JSON"
            if cut:
                raise ValueError("回覆被截斷")
            if lines:
                row["read"] = " | ".join(lines)
                row["status"], row["verdict_ok"] = judge(sheet, lines)
            else:
                row["status"] = "unreadable"
        except Exception as exc:
            row["detail"] = str(exc)[:200]
        rows.append(row)
        print(f"  {row['id']} {row['status']:<10} {row['seconds'] or 0:5.1f}s {row['detail']}", flush=True)
    return rows


# ---------------- 混合負載 ----------------
def mem_available():
    try:
        return int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) / 1048576
    except (OSError, TypeError):
        return None


def test_mixed(tutor, grader, sheets, pupils, photos):
    """學生持續提問，同時逐張送出照片（教室的批改名額為 1）。"""
    print(f"\n[混合] 家教 {tutor.name} + 批改 {grader.name}，{pupils} 位學生、{photos} 張照片", flush=True)
    grader.grade(sheets[0]["image"])
    tutor.ask(*QUESTIONS[0])
    rows, lock, stop, gate = [], threading.Lock(), threading.Event(), threading.Barrier(pupils + 1)
    low = [mem_available()]

    def record(kind, work):
        row = dict(tutor=tutor.name, grader=grader.name, kind=kind, status="ok", ttft_s=None,
                   complete_s=None, tokens=None, thinking=False, detail="")
        start = time.perf_counter()
        try:
            row.update(work())
        except Exception as exc:
            row.update(status="failed", complete_s=time.perf_counter() - start, detail=str(exc)[:200])
        with lock:
            rows.append(row)
        return row["status"] == "ok"

    def pupil(number):
        gate.wait()
        turn = 0
        while turn == 0 or not stop.is_set():
            level, question = QUESTIONS[(number + turn * 5) % len(QUESTIONS)]
            ok = record("text", lambda: tutor.ask(level, question))
            turn += 1
            stop.wait(1 if ok else 3)            # 讀答案的短暫間隔

    def photo(image):
        text, seconds, thought, cut = grader.grade(image)
        if cut or not parse_reply(text):
            raise ValueError("未取得可讀的批改結果")
        return dict(complete_s=seconds, thinking=thought)

    threads = [threading.Thread(target=pupil, args=(i,), daemon=True) for i in range(pupils)]
    for thread in threads:
        thread.start()
    gate.wait()
    try:
        for i in range(photos):
            ok = record("photo", lambda: photo(sheets[i % len(sheets)]["image"]))
            low.append(mem_available())
            print(f"  照片 {i + 1}/{photos} {'ok' if ok else 'failed'}", flush=True)
    finally:
        stop.set()
    for thread in threads:
        thread.join()
    return rows, min((v for v in low if v is not None), default=None)


# ---------------- 報告 ----------------
def p95(values):
    values = sorted(values)
    return values[math.ceil(.95 * len(values)) - 1] if values else None


def wilson(k, n):
    if not n:
        return 0, 0
    z, p = 1.96, k / n
    mid, half = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (mid - half) / (1 + z * z / n), (mid + half) / (1 + z * z / n)


def photo_summary(rows):
    wrong = [r for r in rows if r["has_error"]]
    count = lambda s: sum(r["status"] == s for r in rows)
    low, high = wilson(count("exact"), len(rows))
    out = dict(grader=rows[0]["grader"], sheets=len(rows), wrong_sheets=len(wrong), exact=count("exact"),
               exact_ci95=f"{low:.0%}-{high:.0%}", repaired=count("repaired"), misread=count("misread"),
               unreadable=count("unreadable"), failed=count("failed"),
               verdict_ok=sum(r["verdict_ok"] for r in rows),
               p50_s=statistics.median([r["seconds"] for r in rows if r["seconds"]] or [0]),
               thinking=sum(r["thinking"] for r in rows))
    out["passed"] = (len(rows) >= MIN_SHEETS and len(wrong) >= MIN_WRONG and not out["failed"] and not out["thinking"]
                     and out["exact"] >= MIN_EXACT * len(rows) and out["repaired"] <= MAX_REPAIRED)
    return out


def mixed_summary(rows, memory, pupils=10):
    text = [r for r in rows if r["kind"] == "text"]
    photo = [r for r in rows if r["kind"] == "photo"]
    good = [r for r in text if r["status"] == "ok"]
    out = dict(tutor=rows[0]["tutor"], grader=rows[0]["grader"], pupils=pupils, text_requests=len(text), photos=len(photo),
               failed=sum(r["status"] != "ok" for r in rows),
               mean_tokens=statistics.mean([r["tokens"] for r in good if r["tokens"]] or [0]),
               p95_ttft_s=p95([r["ttft_s"] for r in good]), p95_reply_s=p95([r["complete_s"] for r in good]),
               p95_photo_s=p95([r["complete_s"] for r in photo if r["status"] == "ok"]),
               min_free_gib=memory, thinking=sum(r["thinking"] for r in rows))
    limits = ((out["p95_ttft_s"], MAX_TTFT), (out["p95_reply_s"], MAX_REPLY), (out["p95_photo_s"], MAX_PHOTO))
    out["passed"] = (pupils >= 10 and len(good) >= pupils and len(photo) >= MIN_PHOTOS
                     and not out["thinking"] and not out["failed"]
                     and all(v is not None and v <= top for v, top in limits))
    return out


def decide(vision, mixed):
    base = next((v for v in vision if v["grader"] == BASELINE), None)
    winners = []
    for v in vision:
        if v["grader"] == BASELINE or not v["passed"] or base is None:
            continue
        load = next((m for m in mixed if m["grader"] == v["grader"]), None)
        if load and load["passed"] and v["exact"] >= base["exact"] + MIN_GAIN and v["repaired"] <= base["repaired"]:
            winners.append((v["exact"], -v["repaired"], -load["p95_photo_s"], v["grader"]))
    if base is None:
        return None, f"沒有測試基準 {BASELINE}，無法比較。"
    if not winners:
        return None, "維持現有 Qwen2.5-VL。沒有任何混合組合通過全部門檻並明顯勝出。"
    name = max(winners)[-1]
    return name, f"建議拍照批改改用 {name}，文字家教維持不變。"


def cell(value):
    if isinstance(value, bool):
        return "通過" if value else "未通過"
    return "—" if value is None else f"{value:.2f}" if isinstance(value, float) else str(value)


def table(rows, columns):
    return "\n".join(["| " + " | ".join(columns.values()) + " |", "|" + " --- |" * len(columns)]
                     + ["| " + " | ".join(cell(r[k]) for k in columns) + " |" for r in rows])


def save(path, rows):
    if rows:
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows({k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()} for r in rows)


def write_review(folder, rows, sheets):
    images = {s["id"]: s["image"] for s in sheets}
    cards = "".join(
        f"<section><h2>{r['id']} · {html.escape(r['grader'])} · {r['status']}</h2><img src='{images[r['id']]}' alt='{r['id']}'>"
        f"<p>應抄寫<br><b>{html.escape(r['written']).replace(' | ', '<br>')}</b></p>"
        f"<p>模型讀到<br><b>{html.escape(r['read'] or r['detail'] or '無法辨識').replace(' | ', '<br>')}</b></p></section>"
        for r in rows if r["status"] != "exact")
    (folder / "review.html").write_text(
        "<!doctype html><html lang='zh-Hant-TW'><meta charset='utf-8'><title>人工複核</title><style>"
        "body{font:16px sans-serif;margin:24px}section{display:grid;grid-template-columns:2fr 1fr 1fr;gap:16px;"
        "border-top:1px solid #888;padding:16px 0}h2{grid-column:1/-1;margin:0}img{max-width:100%}</style>"
        "<h1>人工複核</h1><p>只列出與題目不同的結果。若是抄寫者抄錯，請更正 truth.csv 後重跑。</p>"
        f"{cards or '<p>全部一致。</p>'}</html>", encoding="utf-8")


def write_report(folder, vision, mixed, tutor):
    name, message = decide(vision, mixed)
    simulated = (folder.parent / "synthetic.json").exists()
    if simulated:
        name = None
        message = "模擬筆跡測試，僅供比較。正式模型維持原設定，仍需真人手寫驗收。"
    parts = ["# 模擬圖片混合模型測試" if simulated else "# 混合模型實測報告", "", f"**{message}**", "", "## 手寫轉錄", "",
             table(vision, dict(grader="批改模型", sheets="份數", exact="完全照抄", exact_ci95="95% 區間", repaired="錯誤被改對",
                                misread="讀錯", unreadable="無法辨識", failed="失敗", verdict_ok="判定正確", p50_s="中位秒數",
                                thinking="出現思考", passed="門檻"))]
    if mixed:
        parts += ["", f"## 混合負載（家教：{tutor}）", "",
                  table(mixed, dict(grader="批改模型", pupils="並行學生", text_requests="提問數", photos="照片數", failed="失敗",
                                    mean_tokens="平均 tokens", p95_ttft_s="首字 P95", p95_reply_s="完成 P95",
                                    p95_photo_s="照片 P95", min_free_gib="最低可用 GiB", thinking="出現思考", passed="門檻"))]
    parts += ["", "## 門檻", "",
              f"- 至少 {MIN_SHEETS} 份，其中至少 {MIN_WRONG} 份有錯。完全照抄 ≥ {MIN_EXACT:.0%}，錯誤被改對 ≤ {MAX_REPAIRED} 份。",
              f"- 首字 P95 ≤ {MAX_TTFT:g} 秒，完整回答 P95 ≤ {MAX_REPLY:g} 秒，照片 P95 ≤ {MAX_PHOTO:g} 秒，至少 10 人及 {MIN_PHOTOS} 張照片，沒有失敗。",
              f"- 比現有模型多 {MIN_GAIN} 份以上完全照抄，且錯誤被改對不可更多，才建議更換。", "",
              "## 限制", "", "- 請求直接送到本機模型，未經教室網頁、手機或 Wi-Fi。",
              "- 只測一元一次方程式。家教回答的正確性與安全性未評分。",
              "- 「出現思考」不是 0 時，延遲不能代表關閉思考後的表現。",
              "- 更換前請人工檢查 review.html。"]
    if name:
        parts += ["", "## 更換前必做", "", f"1. 在私人 classroom/.env 設定 GRADER_BASE_URL 與 GRADER_MODEL（{name}）。",
                  "2. 確認 /api/grade 與本測試使用相同的 grading_options，且「出現思考」為 0。",
                  "3. 沒有課堂時重啟服務，再從 /station 拍照複測。"]
    (folder / "report.md").write_text("\n".join(parts) + "\n", encoding="utf-8")
    print("\n" + "\n".join(parts[2:]) + f"\n\n報告：{folder / 'report.md'}")


def preflight(endpoints, sheets):
    problems = []
    for e in endpoints:
        try:
            if e.model not in e.models():
                hint = f"請執行 ollama pull {e.model}" if e.port == 11434 else "請確認服務的模型名稱"
                problems.append(f"{e.name}：找不到 {e.model}。{hint}")
        except Exception as exc:
            problems.append(f"{e.name}：無法連線到 {e.host}:{e.port}（{str(exc)[:120]}）")
    missing = [s["id"] for s in sheets if not s["photo"]]
    if missing:
        problems.append(f"缺少 {len(missing)} 張照片：{', '.join(missing)}")
    return problems, missing


def main(argv=None):
    parser = argparse.ArgumentParser(description="文字家教與拍照批改分用不同模型的實測")
    parser.add_argument("command", choices=("sheets", "check", "run"))
    parser.add_argument("--work", type=Path, default=HERE / "reports" / "hybrid", help="題目、照片與報告的資料夾")
    parser.add_argument("--config", type=Path, help="覆寫或新增模型的 JSON")
    parser.add_argument("--tutor", default="qwen25-fast", help="文字家教模型名稱")
    parser.add_argument("--graders", nargs="+", default=["qwen25", "gemma4", "qwen36"], help="拍照批改候選")
    parser.add_argument("--pupils", type=int, default=10, help="混合測試的同時提問人數")
    parser.add_argument("--photos", type=int, default=20, help="混合測試送出的照片數")
    parser.add_argument("--skip-mixed", action="store_true", help="只測手寫轉錄")
    parser.add_argument("--all-mixed", action="store_true", help="即使轉錄未達標也測混合負載，不降低驗收標準")
    parser.add_argument("--partial", action="store_true", help="照片不齊也執行，結果不會通過門檻")
    parser.add_argument("--force", action="store_true", help="重新產生題目")
    args = parser.parse_args(argv)
    if not 1 <= args.pupils <= 50 or not 1 <= args.photos <= 200:
        parser.error("--pupils 須為 1 至 50，--photos 須為 1 至 200")
    work = args.work.expanduser().resolve()
    if args.command == "sheets":
        write_sheets(work, args.force)
        return 0
    specs = MODELS | (json.loads(args.config.read_text(encoding="utf-8")) if args.config else {})
    unknown = {args.tutor, *args.graders} - specs.keys()
    if unknown:
        parser.error(f"未知模型：{', '.join(sorted(unknown))}。可用：{', '.join(specs)}")
    sheets = load_sheets(work)
    graders = [Endpoint(n, specs[n]) for n in dict.fromkeys(args.graders)]
    tutor = Endpoint(args.tutor, specs[args.tutor])
    problems, missing = preflight(graders + ([] if args.skip_mixed else [tutor]), sheets)
    for problem in problems:
        print("CHECK", problem)
    if args.command == "check":
        print("尚有項目待處理。" if problems else "全部就緒，可以執行 run。")
        return int(bool(problems))
    if len(problems) > bool(missing) or (missing and not args.partial):
        print("請先排除上述問題。照片不齊時可加 --partial 試跑。")
        return 1
    sheets = [s for s in sheets if s["photo"]]
    if not sheets:
        print("沒有任何照片。")
        return 1
    for sheet in sheets:
        sheet["image"] = data_url(sheet["photo"])
    folder = work / datetime.now().strftime("run-%Y%m%d-%H%M%S")
    folder.mkdir()
    photo_rows, mixed_rows, vision, mixed = [], [], [], []
    for grader in graders:
        try:
            rows = test_photos(grader, sheets)
        except Exception as exc:
            print(f"  {grader.name} 無法執行：{str(exc)[:200]}")
            continue
        photo_rows += rows
        vision.append(photo_summary(rows))
        save(folder / "photos.csv", photo_rows)      # 每個模型完成就存檔
    if not vision:
        return 1
    if not args.skip_mixed:
        ready = {v["grader"] for v in vision if v["passed"] or v["grader"] == BASELINE or args.partial or args.all_mixed}
        for grader in graders:
            if grader.name not in ready:
                print(f"\n[混合] 略過 {grader.name}：手寫轉錄未達門檻")
                continue
            try:
                rows, memory = test_mixed(tutor, grader, sheets, args.pupils, args.photos)
            except Exception as exc:
                print(f"  {grader.name} 無法執行：{str(exc)[:200]}")
                continue
            mixed_rows += rows
            mixed.append(mixed_summary(rows, memory, args.pupils))
            save(folder / "mixed.csv", mixed_rows)
    save(folder / "summary-photos.csv", vision)
    save(folder / "summary-mixed.csv", mixed)
    write_review(folder, photo_rows, sheets)
    write_report(folder, vision, mixed, args.tutor)
    return 0


if __name__ == "__main__":
    sys.exit(main())
