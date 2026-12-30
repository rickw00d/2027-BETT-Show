"""Speaker-only offline synthesis. Cache models, never classroom text or audio."""
import asyncio
import io
import re
import wave
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from . import safety

router = APIRouter()
MODEL = Path(__file__).resolve().parents[1] / ".bett/voice/en_GB-jenny_dioco-medium.onnx"
slot = asyncio.Lock()
WORDS = ("equals", "plus", "minus", "times", "divided by", "squared", "cubed")


class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=320)


@lru_cache(maxsize=1)
def speaker():
    from piper_tts import PiperVoice
    return PiperVoice.load(MODEL)


def spoken(text):
    text = re.sub(r"(?<=\d)(?=[a-zA-Z]\b)", " ", text)
    text = re.sub(r"(?<=[\w)])\s*/\s*(?=[\w(])", "÷", text)
    text = re.sub(r"(?<=\d)-|-(?=\d)|(?<=\s)-(?=\s)", "−", text)
    text = re.sub(r"(?<=[\w)])\s*\*\s*(?=[\w(])", "×", text)
    text = text.replace("＝", "=").replace("＋", "+")
    table = {ord(k): " "+v+" " for k, v in zip("=+−×÷²³", WORDS)}
    return " ".join(text.translate(table).split())


def synthesise(text):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        speaker().synthesize_wav(spoken(text), wav)
    return buffer.getvalue()


@router.post("/api/speech")
async def speech(body: Speech):
    text = body.text.strip()
    if not any(c.isalnum() for c in text) or safety.final_output_violates(text):
        raise HTTPException(422, "This passage cannot be read aloud.")
    try:
        await asyncio.wait_for(slot.acquire(), timeout=6)
    except TimeoutError:
        raise HTTPException(429, "The speaker is busy. Please try again.")
    try:
        audio = await asyncio.to_thread(synthesise, text)
    except Exception:
        raise HTTPException(503, "The local voice is unavailable.") from None
    finally:
        slot.release()
    return Response(audio, media_type="audio/wav", headers={"Cache-Control":"no-store", "Content-Language":"en-GB"})


if __name__ == "__main__":
    try:
        if len(synthesise("What is the next step?")) <= 44:
            raise RuntimeError("Empty audio")
    except Exception as exc:
        raise SystemExit(f"British English voice check failed: {exc}") from None
    print("Generated offline audio for British English.")
