"""EdgeXpert Offline AI Classroom — 展場主程式。

頁面：
  /m        觀眾手機(AI 家教 + 拍照批改)
  /station  展台批改站(俯拍攝影機)
  /wall     大螢幕即時儀表板
"""
import asyncio
import base64
import io
import json
import re
import time
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

import httpx
from opencc import OpenCC
import qrcode
import qrcode.image.svg
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, llm, prompts, safety, maths
from .stats import STATS, hardware_loop
from .room import room, router
from .voice import router as voice_router

STATIC = Path(__file__).resolve().parent.parent / "static"

tutor_slots = asyncio.Semaphore(config.MAX_TUTOR_GENERATIONS)
grader_slots = asyncio.Semaphore(config.MAX_GRADER_JOBS)


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(hardware_loop())
    yield
    task.cancel()
    await room.stop()
    await llm.close()


app = FastAPI(title="EdgeXpert Offline AI Classroom", lifespan=lifespan)
app.include_router(router)
app.include_router(voice_router)
room.slots = tutor_slots
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def no_stale_pages(request, call_next):
    """展場現場常改頁面：要求瀏覽器每次都向伺服器確認，避免顯示舊版。"""
    resp = await call_next(request)
    if not request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-cache"
    return resp


# ---------------- 頁面 ----------------
@app.get("/")
async def root():
    return RedirectResponse("/m")


@app.get("/m")
async def mobile():
    return FileResponse(STATIC / "mobile.html")


@app.get("/station")
async def station():
    return FileResponse(STATIC / "station.html")


@app.get("/wall")
async def wall():
    return FileResponse(STATIC / "wall.html")


@app.get("/qr.svg")
async def qr_svg():
    img = qrcode.make(f"{config.PUBLIC_URL}/m", image_factory=qrcode.image.svg.SvgPathImage, border=1)
    buf = io.BytesIO()
    img.save(buf)
    return Response(buf.getvalue(), media_type="image/svg+xml", headers={"Cache-Control": "no-store"})


# ---------------- API ----------------
class Hello(BaseModel):
    session_id: str = Field(max_length=64)


@app.post("/api/hello")
async def hello(body: Hello):
    STATS.touch(body.session_id)
    return {"ok": True}


@app.get("/api/stats")
async def stats():
    return {**STATS.snapshot(), "simulation": room.metrics()}


@app.get("/api/info")
async def info():
    return {
        "public_url": f"{config.PUBLIC_URL}/m",
        "wifi_ssid": config.BOOTH_WIFI_SSID,
        "device": config.DEVICE_NAME,
        "tutor_model": config.TUTOR_MODEL,
        "multilingual_tutor_model": config.MULTILINGUAL_TUTOR_MODEL,
        "grader_model": config.GRADER_MODEL,
        "max_tutor": config.MAX_TUTOR_GENERATIONS,
        "max_grader": config.MAX_GRADER_JOBS,
    }


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@lru_cache(maxsize=2)
def chinese_converter(lang):
    return OpenCC({"zh-CN": "t2s", "zh-TW": "s2tw"}[lang])


def feedback_text(text, lang):
    if lang in ("zh-CN", "zh-TW") and isinstance(text, str):
        return chinese_converter(lang).convert(text)
    return text


class ChatMessage(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=4000)


class TutorRequest(BaseModel):
    session_id: str = Field(max_length=64)
    messages: list[ChatMessage] = Field(min_length=1, max_length=50)
    level: str = "secondary"
    lang: str = "en"


@app.post("/api/tutor")
async def tutor(req: TutorRequest):
    last = req.messages[-1]
    if last.role != "user" or not last.content.strip():
        raise HTTPException(400, "last message must be a non-empty user message")
    if len(last.content) > config.MAX_INPUT_CHARS:
        raise HTTPException(400, f"message too long (max {config.MAX_INPUT_CHARS} characters)")

    STATS.touch(req.session_id)
    STATS.questions += 1

    model = config.MULTILINGUAL_TUTOR_MODEL if req.lang != "en" else config.TUTOR_MODEL
    options = {}
    if "gpt-oss" in model:
        options["reasoning_effort"] = "low"
    elif model.startswith("qwen3.6:"):
        options["reasoning_effort"] = "none"

    history = [m.model_dump() for m in req.messages[-config.MAX_HISTORY_MESSAGES:]]
    history[-1]["content"] += "\n\n" + prompts.REPLY_RULES.get(req.lang, prompts.REPLY_RULES["en"])
    messages = [{"role": "system", "content": prompts.tutor_system(req.level, req.lang)}, *history]

    async def gen():
        blocked = safety.check_input(last.content)
        if blocked:
            yield sse("token", {"text": blocked})
            yield sse("done", {"tokens": 0, "seconds": 0, "tps": None, "safety": True})
            return

        if tutor_slots.locked():
            STATS.queued += 1
            yield sse("queued", {"ahead": STATS.queued})
            try:
                await tutor_slots.acquire()
            finally:
                STATS.queued -= 1
        else:
            await tutor_slots.acquire()

        STATS.active_tutor += 1
        counted, answer = 0, ""
        t0 = time.perf_counter()
        first_token_at = None
        try:
            yield sse("start", {})
            async for ev in llm.stream_chat(
                config.TUTOR_BASE_URL, model, messages,
                max_tokens=config.MAX_TUTOR_TOKENS, temperature=0.6 if req.lang == "en" else 0.2,
                **options,
            ):
                if ev["type"] == "usage":
                    STATS.add_tokens(ev.get("completion_tokens", 0) - counted)
                    counted = ev.get("completion_tokens", counted)
                    continue
                counted += 1
                STATS.add_tokens(1)
                if ev["type"] == "reasoning":
                    yield sse("thinking", {})
                    continue
                if first_token_at is None:
                    first_token_at = time.perf_counter()
                answer += ev["text"]
                if safety.output_violates(answer):
                    yield sse("replace", {"text": safety.BLOCKED_REPLY})
                    break
                yield sse("token", {"text": ev["text"]})
            else:  # Do not replace a safety intervention after a blocked response.
                converted = feedback_text(answer, req.lang)
                if converted != answer:
                    yield sse("replace", {"text": converted})
            secs = time.perf_counter() - t0
            gen_secs = time.perf_counter() - (first_token_at or t0)
            yield sse("done", {
                "safety": bool(answer and safety.output_violates(answer)),
                "tokens": counted,
                "seconds": round(secs, 2),
                "ttft": round((first_token_at or t0) - t0, 2),
                "tps": round(counted / gen_secs, 1) if gen_secs > 0.05 else None,
            })
        except Exception as e:  # 推論端掛掉時，前端顯示友善訊息
            yield sse("error", {"message": "The AI tutor is busy right now. Please try again in a moment.", "detail": str(e)[:200]})
        finally:
            STATS.active_tutor -= 1
            tutor_slots.release()

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


class GradeRequest(BaseModel):
    send_to_teacher: bool = False
    session_id: str = Field(default="station", max_length=64)
    image: str  # data URL
    lang: str = "en"


_DATA_URL = re.compile(r"^data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=]+)$")


def _parse_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1])


@app.post("/api/grade")
async def grade(req: GradeRequest):
    """照片只在記憶體中轉送給模型，不落地、不記錄。"""
    m = _DATA_URL.match(req.image)
    if not m:
        raise HTTPException(400, "image must be a JPEG/PNG/WebP data URL")
    try:
        size = len(base64.b64decode(m.group(2), validate=True))
    except ValueError:
        raise HTTPException(400, "Invalid image data. Please take another photo.")
    if size > config.MAX_IMAGE_BYTES:
        raise HTTPException(413, "image too large")

    if not req.session_id.startswith("station-"):
        STATS.touch(req.session_id)
    generation = room.generation
    messages = [
        {"role": "system", "content": prompts.grader_system(req.lang)},
        {"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": req.image}},
            {"type": "text", "text": prompts.grader_request(req.lang)},
        ]},
    ]

    queued_flag = grader_slots.locked()
    if queued_flag:
        STATS.queued += 1
    try:
        await grader_slots.acquire()
    finally:
        if queued_flag:
            STATS.queued -= 1

    STATS.active_grader += 1
    t0 = time.perf_counter()
    try:
        text, usage = await llm.chat(
            config.GRADER_BASE_URL, config.GRADER_MODEL, messages,
            max_tokens=1500, temperature=0.1,
            response_format={"type": "json_schema",
                             "json_schema": {"name": "grading", "schema": prompts.GRADER_SCHEMA}},
        )
        STATS.add_tokens(usage.get("completion_tokens", 0))
        try:
            result = _parse_json(text)
        except (ValueError, json.JSONDecodeError):
            result = {"readable": False, "problem": "", "steps": [], "final_answer_correct": False,
                      "first_error_step": None, "hint": "I couldn't read that clearly. Try a closer, brighter photo.",
                      "encouragement": ""}
        if (not isinstance(result, dict) or not isinstance(result.get("steps"), list)
                or not all(isinstance(step, dict) for step in result["steps"])):
            result = {"readable": False, "steps": [], "hint": "Please try a clearer photo."}
        maths.verify(result, req.lang)
        if req.lang in ("zh-TW", "zh-CN"):
            for field in ("hint", "encouragement"):
                if field in result:
                    result[field] = feedback_text(result[field], req.lang)
            for step in result.get("steps") or []:
                if isinstance(step, dict) and "comment" in step:
                    step["comment"] = feedback_text(step["comment"], req.lang)
        if req.send_to_teacher and generation != room.generation:
            raise HTTPException(409,"The class was reset. Please submit again.")
        if req.send_to_teacher and result.get("readable"):
            room.submit(req.session_id, result, photo=True)
            return {"pending":True}
        STATS.graded += 1
        return {
            "result": result,
            "seconds": round(time.perf_counter() - t0, 2),
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
        }
    except (RuntimeError, httpx.HTTPError) as e:
        raise HTTPException(503, f"grader unavailable: {str(e)[:200]}")
    finally:
        STATS.active_grader -= 1
        grader_slots.release()
