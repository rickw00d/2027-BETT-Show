"""One-shot GB10 boot evidence. No student records or response text in logs."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

STATE = Path.home() / ".local/state/bett-classroom"
BOOT = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
MARK = STATE / "offline-armed"
HOT = "http://10.42.0.1:8001"


def routed():
    return any(subprocess.check_output(["ip", family, "route", "show", "table", "all", "default"]).strip()
               for family in ("-4", "-6"))


def record(message):
    line = f"{time.monotonic():.1f}s {message}"
    print(line, flush=True)
    with (STATE / f"boot-{BOOT}.log").open("a") as f:
        print(line, file=f)


def check(smoke=False):
    if not smoke:
        if not MARK.exists() or MARK.read_text().strip() == BOOT:
            return
        MARK.unlink()
    record("Local smoke test" if smoke else "New boot detected")
    deadline = time.monotonic() + (10 if smoke else 480)
    with httpx.Client(base_url="http://127.0.0.1:8001", trust_env=False, timeout=90) as client:
        while True:
            if not smoke and routed():
                raise RuntimeError("Default route present")
            try:
                for url in [HOT + "/m", "/teacher", "http://127.0.0.1:18181/health",
                            "http://127.0.0.1:11434/api/tags"]:
                    client.get(url, timeout=3).raise_for_status()
                break
            except httpx.HTTPError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(4)
        record("Student and teacher pages, tutor and Ollama ready")
        if not client.get(HOT + "/api/teacher/state").status_code == 403:
            raise RuntimeError("Teacher route exposed")
        audio = client.post("/api/speech", json={"text": "What is the next step?"})
        audio.raise_for_status()
        if audio.content[:4] != b"RIFF" or len(audio.content) <= 44:
            raise RuntimeError("Invalid voice audio")
        record("Teacher route blocked, British English WAV generated")
        reply = client.post("/api/tutor", json={"session_id": "station-boot-test",
            "messages": [{"role": "user", "content": "How does ice melt?"}]})
        reply.raise_for_status()
        if "event: done" not in reply.text or "event: token" not in reply.text or '"safety": true' in reply.text:
            raise RuntimeError("Tutor incomplete")
        record("Tutor stream complete")
        from PIL import Image, ImageDraw, ImageFont
        import base64
        import io
        image = Image.new("RGB", (640, 420), "white")
        ImageDraw.Draw(image).multiline_text((55, 50), "2x + 6 = 14\n2x = 8\nx = 4",
            font=ImageFont.load_default(size=46), fill="black", spacing=35)
        data = io.BytesIO()
        image.save(data, "PNG")
        grade = client.post("/api/grade", json={"session_id": "station-boot-test",
            "send_to_teacher": False, "image": "data:image/png;base64," + base64.b64encode(data.getvalue()).decode()})
        grade.raise_for_status()
        if not grade.json()["result"].get("readable"):
            raise RuntimeError("Synthetic worksheet unreadable")
        record("Synthetic photo processed without submission")
    if not smoke:
        if routed():
            raise RuntimeError("Default route present")
        sessions = subprocess.check_output(["loginctl", "show-user", str(os.getuid()), "-p", "Sessions", "--value"])
        record("Login sessions present" if sessions.strip() else "No login sessions detected")
        record("No default route detected at checks")
    record("Local probes passed")


if __name__ == "__main__":
    os.umask(0o077)
    STATE.mkdir(parents=True, exist_ok=True)
    try:
        check(sys.argv[1:] == ["--smoke"])
    except Exception as exc:
        record("CHECK " + str(exc) if type(exc) is RuntimeError else "CHECK " + type(exc).__name__)
        raise SystemExit(1)
