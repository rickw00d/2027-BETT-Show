"""Temporary, tool-free OpenClaw turns. Only anonymous counts leave the classroom process."""
import asyncio
import json
import os
from pathlib import Path
import shutil
import tempfile

from . import safety

RUNTIME = Path(__file__).resolve().parents[1] / "deploy/assistant-runtime"
CLI = RUNTIME / "node_modules/openclaw/openclaw.mjs"
NODE = shutil.which("node") or "/usr/lib/chatgpt/resources/node"
MODEL = "qwen2.5vl:7b"


def available():
    return CLI.is_file() and Path(NODE).is_file()


async def teaching_note(total, errors, incomplete):
    prompt = (
        "You are a UK maths teaching assistant. Reply in plain British English, maximum 60 words. "
        "Produce exactly two lines: 'Teaching idea' and 'Practice question'. "
        "Give one activity about preserving equality and one new linear equation with brackets. "
        "No answers, no tools, no names, no markdown. "
        f"Of {total} checked submissions, {errors} have a non-equivalent step and "
        f"{incomplete} have no isolated variable at the end. These counts may overlap."
    )
    with tempfile.TemporaryDirectory(prefix="bett-claw-") as tmp:
        env = {"HOME":tmp, "TMPDIR":tmp, "PATH":os.path.dirname(NODE)+":/usr/bin:/bin",
               "OLLAMA_API_KEY":"ollama-local", "OPENCLAW_STATE_DIR":tmp+"/state"}
        settings = {"tools":{"deny":["*"]}, "agents":{"defaults":{"skipBootstrap":True}},
                    "logging":{"level":"silent","file":tmp+"/turn.log"}}
        proc = await asyncio.create_subprocess_exec(
            NODE, str(CLI), "agent", "exec", "--isolated", "--cwd", tmp,
            "--config-override", json.dumps(settings), "--model", "ollama/"+MODEL,
            "--thinking", "off", "--message-file", "-", "--timeout", "55", "--json",
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, cwd=tmp, env=env)
        try:
            stdout, _ = await asyncio.wait_for(proc.communicate(prompt.encode()), timeout=75)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        result = json.loads(stdout)
        note = result.get("final", "").strip()
        if (proc.returncode or not result.get("ok") or result.get("provider") != "ollama"
                or result.get("model") != MODEL or not note or len(note)>1400
                or safety.final_output_violates(note)):
            raise ValueError("No usable teaching note")
        for marker in (r"\(", r"\)", r"\[", r"\]", "**"):
            note = note.replace(marker, "")
        return note
