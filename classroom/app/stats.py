"""大螢幕用的即時統計：在線人數、生成中、排隊、tok/s、硬體狀態。全部只存記憶體。"""
import asyncio
import re
import shutil
import time
from collections import deque
from pathlib import Path

from . import config, llm


class Stats:
    def __init__(self) -> None:
        self.started = time.time()
        self.sessions: dict[str, float] = {}          # session_id -> 最後活動時間
        self.tutor_questions: dict[str, int] = {}
        self.active_tutor = 0
        self.active_grader = 0
        self.queued = 0
        self.questions = 0
        self.graded = 0
        self.tokens_total = 0
        self._token_events: deque[tuple[float, int]] = deque()
        self.peak_tps = 0.0
        self.peak_sessions = 0
        self.peak_active = 0
        self.hw: dict = {}

    # ---- 事件 ----
    def touch(self, session_id: str) -> None:
        if session_id:
            self.sessions[session_id] = time.time()

    def add_tokens(self, n: int) -> None:
        if n > 0:
            self.tokens_total += n
            self._token_events.append((time.time(), n))

    # ---- 讀取 ----
    def _prune(self) -> None:
        now = time.time()
        cutoff = now - config.SESSION_TTL_SECONDS
        for sid in [s for s, t in self.sessions.items() if t < cutoff]:
            del self.sessions[sid]
            self.tutor_questions.pop(sid, None)
        while self._token_events and self._token_events[0][0] < now - 5:
            self._token_events.popleft()

    def tokens_per_second(self) -> float:
        self._prune()
        return sum(n for _, n in self._token_events) / 5.0

    def snapshot(self) -> dict:
        tps = self.tokens_per_second()
        online = len(self.sessions)
        active = self.active_tutor + self.active_grader
        self.peak_tps = max(self.peak_tps, tps)
        self.peak_sessions = max(self.peak_sessions, online)
        self.peak_active = max(self.peak_active, active)
        return {
            "device": config.DEVICE_NAME,
            "online": online,
            "generating": active,
            "generating_tutor": self.active_tutor,
            "generating_grader": self.active_grader,
            "queued": self.queued,
            "tokens_per_second": round(tps, 1),
            "per_user_tps": round(tps / active, 1) if active else None,
            "questions": self.questions,
            "graded": self.graded,
            "tokens_total": self.tokens_total,
            "peak_tps": round(self.peak_tps, 1),
            "peak_online": self.peak_sessions,
            "peak_generating": self.peak_active,
            "uptime_s": int(time.time() - self.started),
            "hw": self.hw,
        }


STATS = Stats()


# ---- 硬體輪詢(EdgeXpert 上才有 nvidia-smi 與 /proc/meminfo) ----
_KV_RE = re.compile(r"^vllm:(?:gpu_cache_usage_perc|kv_cache_usage_perc)\{[^}]*\}\s+([0-9.eE+-]+)", re.M)


async def _nvidia_smi() -> dict:
    if not shutil.which("nvidia-smi"):
        return {}
    proc = await asyncio.create_subprocess_exec(
        "nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu,power.draw",
        "--format=csv,noheader,nounits",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=2)
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
    parts = [p.strip() for p in out.decode().splitlines()[0].split(",")] if out else []

    def num(i):
        try:
            return float(parts[i])
        except (IndexError, ValueError):
            return None  # GB10 某些欄位可能回 [N/A]
    return {"gpu_util": num(0), "gpu_temp": num(1), "power_w": num(2)}


def _meminfo() -> dict:
    p = Path("/proc/meminfo")
    if not p.exists():
        return {}
    info = {}
    for line in p.read_text().splitlines():
        k, v = line.split(":", 1)
        info[k] = int(v.split()[0])  # kB
    total, avail = info.get("MemTotal"), info.get("MemAvailable")
    if not total or avail is None:
        return {}
    return {"mem_total_gb": round(total * 1024 / 1e9, 1), "mem_used_gb": round((total - avail) * 1024 / 1e9, 1)}


async def _kv_usage(base_url: str) -> float | None:
    root = base_url.rsplit("/v1", 1)[0]
    try:
        r = await llm.client().get(f"{root}/metrics", timeout=2.0)
        m = _KV_RE.search(r.text)
        return round(float(m.group(1)) * 100, 1) if m else None
    except Exception:
        return None


async def model_memory():
    """Ollama residency is distinct from GPU utilisation."""
    root = config.TUTOR_BASE_URL.rsplit("/v1", 1)[0]
    if root not in ("http://127.0.0.1:11434", "http://localhost:11434"):
        return {}
    try:
        data = (await llm.client().get(root + "/api/ps", timeout=2)).json()
        model = next((m for m in data["models"] if m["name"] == config.TUTOR_MODEL), None)
        if model is None:
            return {"model_loaded": False}
        return {"model_loaded": True, "model_gpu_gb": round(model["size_vram"]/1e9, 1)}
    except Exception:
        return {}


async def hardware_loop() -> None:
    while True:
        hw: dict = {}
        try:
            hw.update(await _nvidia_smi())
        except Exception:
            pass
        hw.update(_meminfo())
        hw.update(await model_memory())
        if "model_loaded" not in hw:
            hw["kv_tutor_pct"] = await _kv_usage(config.TUTOR_BASE_URL)
        if config.GRADER_BASE_URL != config.TUTOR_BASE_URL:
            hw["kv_grader_pct"] = await _kv_usage(config.GRADER_BASE_URL)
        STATS.hw = hw
        await asyncio.sleep(2)
