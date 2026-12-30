"""Assemble an offline comparison using only the seeded simulation directory."""
import argparse
import base64
import csv
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import hybrid_benchmark as bench
from simulate_worksheets import samples

NAMES = {"qwen25":"Qwen2.5-VL 7B", "gemma4":"Gemma 4 26B", "qwen36":"Qwen3.6 35B"}
LEVELS = ["Dim", "Low", "Very low"]


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def verify_dataset(work):
    from PIL import Image
    seed = json.loads((work/"synthetic.json").read_text())["seed"]
    rows = read(work/"truth.csv")
    if rows != [{k:str(v) for k,v in r.items()} for r in samples(seed)]:
        raise ValueError("Reference differs from seeded simulation")
    for r in rows:
        file = work/"photos"/(r["id"]+".jpg")
        data = file.read_bytes()
        with Image.open(file) as image:
            if image.size != (960,720) or image.format != "JPEG":
                raise ValueError(f"Unexpected file for {r['id']}")
            # Luma of the encoded file, not a reading from a light meter.
            hist = image.histogram()
            means = [sum(i*n for i,n in enumerate(hist[c:c+256]))/(960*720)
                     for c in (0,256,512)]
        r["luma"] = round(sum(w*m for w,m in zip((.299,.587,.114),means)),1)
        r["sha256"] = hashlib.sha256(data).hexdigest()
        r["photo"] = base64.b64encode(data).decode("ascii")
    if len({r["sha256"] for r in rows}) != 30:
        raise ValueError("Duplicate images")
    return rows


def equations_match(source, read):
    """Supplemental diagnostic. Never change strict grades or the decision."""
    if not read:
        return False
    lines = read.split(" | ")
    lines[0] = re.sub(r"^solve the equation: *", "", lines[0], flags=re.I)
    lines[0] = re.sub(r" for x[.]?$", "", lines[0], flags=re.I)
    actual = [bench.normal(x) for x in lines]
    if len(actual)>1 and actual[0]==actual[1]:
        actual.pop(0)
    if len(actual)>1 and actual[-1]==actual[-2]:
        actual.pop()
    return actual == [bench.normal(x) for x in source.split(" | ")]


def load_results(work, rows):
    photos, mixed, summary, breakdown = [], [], [], []
    for folder in sorted(work.glob("run-*")):
        if not (folder/"summary-mixed.csv").exists():
            continue
        photo_data, activity = read(folder/"photos.csv"), read(folder/"mixed.csv")
        for v in read(folder/"summary-photos.csv"):
            name = v["grader"]
            if name not in NAMES or any(s["grader"]==name for s in summary):
                raise ValueError("Unknown or duplicate model. Use a separate directory per run.")
            scores = [r for r in photo_data if r["grader"]==name]
            m, = [r for r in read(folder/"summary-mixed.csv") if r["grader"]==name]
            batch = [r for r in activity if r["grader"]==name]
            assert len(scores)==30 and sum(r["kind"]=="photo" for r in batch)==20
            assert m["pupils"]=="10" and m["tutor"]=="qwen25-fast"
            assert int(v["exact"])==sum(s["status"]=="exact" for s in scores)
            for source,score in zip(rows,scores):
                assert source["id"] == score["id"] and source["lines"] == score["written"]
                score["equations_match"] = equations_match(source["lines"],score["read"])
                source[name] = score
            photos.extend(scores)
            mixed.extend(batch)
            summary.append(dict(model=NAMES[name],grader=name,
                equations_match=sum(r["equations_match"] for r in scores),**{
                k:v[k] for k in ("exact","misread","repaired","unreadable","p50_s","verdict_ok")
            }, photo_failed=v["failed"], photo_pass=v["passed"],
                mixed_pass=m["passed"], thinking=int(v["thinking"])+int(m["thinking"]),
                **{k:m[k] for k in ("text_requests","photos","failed","p95_ttft_s","p95_reply_s","p95_photo_s","min_free_gib")}))
            for key in ("level","scratches","typo"):
                for value in (["0","1"] if key=="typo" else sorted({r[key] for r in rows})):
                    group=[r for r in rows if (str(int(bool(r["after"]))) if key=="typo" else r[key])==value]
                    breakdown.append(dict(model=NAMES[name],factor=key,value=value,total=len(group),
                        exact=sum(r[name]["status"]=="exact" for r in group),
                        repaired=sum(r[name]["status"]=="repaired" for r in group)))
    return photos, mixed, summary, breakdown


def assemble(work, preview=False):
    rows=verify_dataset(work)
    photos,mixed,summary,breakdown=load_results(work,rows)
    if not preview and len(summary)!=3:
        raise ValueError("Need three completed model runs")
    out=work/"comparison"
    out.mkdir(exist_ok=True)
    for name,records in [("photos",photos),("mixed",mixed),("summary",summary),("breakdown",breakdown)]:
        if records:
            bench.save(out/f"{name}.csv",records)
    bench.save(out/"manifest.csv",[{k:r[k] for k in ("id","level","exposure","luma","scratches","sha256")} for r in rows])
    template=Path(__file__).with_name("synthetic_report.html").read_text()
    payload=json.dumps(dict(rows=rows,models=summary,levels=LEVELS),ensure_ascii=False).replace("<","\\u003c")
    (out/"review.html").write_text(template.replace("/*DATA*/",payload))
    if preview:
        return
    text = ["# GB10-B · Synthetic worksheet comparison", "",
            "All graders saw the same 30 simulated images. A pre-warmed Qwen2.5-VL 7B served ten concurrent text sessions during each mixed run. No model was changed in the classroom.", "",
            bench.table(summary, {"model":"Photo grader", "exact":"Exact /30", "equations_match":"Equations /30",
                                 "repaired":"Repaired", "text_requests":"Text queries",
                                 "p95_ttft_s":"First text (s)", "p95_reply_s":"Full reply (s)",
                                 "p95_photo_s":"Photo (s)", "failed":"Load failures", "thinking":"Thinking detected"}),
            "", "The latency columns are P95. The three limits are 5, 15 and 10 seconds, with no failures or detected thinking. A transcription pass requires at least 27 exact sheets and at most one incorrectly repaired sheet. The supplemental equations column removes extra instruction text and one duplicated first or last line. It cannot change the pass marks.", "",
            "Every simulated writer has one sheet per brightness level. Each worksheet has one to three crossed-out numbers. Twenty have an additional single digit change on the first incorrect line. The other ten are correct controls. The brightness groups contain different equations, so this comparison does not isolate the effect of lighting.", "",
            "See review.html for every image, its expected lines and the returned text. This run does not establish performance on real handwriting, phones, Wi-Fi or end-to-end classroom traffic."]
    (out/"report.md").write_text("\n".join(text)+"\n")
    package=work/"simulation.zip"
    with ZipFile(package,"w",ZIP_DEFLATED) as z:
        for f in [work/"truth.csv",work/"synthetic.json",*sorted((work/"photos").glob("S??.jpg")),
                  *sorted(out.glob("*.csv")),out/"review.html",out/"report.md"]:
            z.write(f,f.relative_to(work))
    with ZipFile(package) as z:
        assert z.testzip() is None
    print(package)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    p.add_argument("--preview",action="store_true")
    args=p.parse_args()
    assemble(args.work,args.preview)
