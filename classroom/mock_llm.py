"""開發用的假推論伺服器(OpenAI 相容)，讓沒有 EdgeXpert 時也能跑完整流程。

模擬重點：同時生成的人越多，每人速度越慢(類似記憶體頻寬瓶頸)。
執行：python mock_llm.py   → http://127.0.0.1:8001/v1
"""
import asyncio
import json
import random
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse

app = FastAPI()
ACTIVE = 0
SINGLE_USER_TPS = 45.0   # 約等於 gpt-oss-20b 理論單人速度

REPLIES = [
    "Great question! Let's work it out together.\n\n- What do you think the **first step** should be?\n- Hint: try to get the term with *x* on its own.\n\nHave a go and tell me what you get!",
    "Nice! Here's a way to think about it.\n\nImagine sunlight as a mix of all colours. Tiny air molecules scatter **short blue waves** much more than red ones.\n\nSo what colour would you expect the sky to be at sunset, when light travels further through the air?",
    "Good start. Before I explain, what do you already know about this topic? Tell me one thing, and we'll build from there.",
]

GRADE = {
    "readable": True,
    "problem": "Solve 2(x + 3) = 14",
    "steps": [
        {"text": "2(x + 3) = 14", "ok": True, "comment": "Problem copied correctly."},
        {"text": "2x + 3 = 14", "ok": False, "comment": "The 2 must multiply both terms inside the bracket."},
        {"text": "2x = 11", "ok": True, "comment": "Correct from the previous line."},
        {"text": "x = 5.5", "ok": True, "comment": "Correct from the previous line."},
    ],
    "final_answer_correct": False,
    "first_error_step": 2,
    "hint": "When you expand 2(x + 3), what do you get for 2 × 3?",
    "encouragement": "Your algebra after step 2 is spot on. Fix that one step and you've got it!",
}


def tok_delay() -> float:
    # 每多一人同時生成，每人速度下降(粗略模擬 MoE + 頻寬限制)
    per_user = SINGLE_USER_TPS / (1 + 0.09 * max(0, ACTIVE - 1))
    return 1.0 / per_user


def words(text: str):
    out, cur = [], ""
    for ch in text:
        cur += ch
        if ch in " \n":
            out.append(cur); cur = ""
    if cur:
        out.append(cur)
    return out


@app.get("/v1/models")
async def models():
    return {"object": "list", "data": [{"id": "mock", "object": "model"}]}


@app.get("/metrics")
async def metrics():
    return PlainTextResponse(f'vllm:kv_cache_usage_perc{{model_name="mock"}} {min(1.0, ACTIVE * 0.03):.3f}\n')


@app.post("/v1/chat/completions")
async def chat(req: Request):
    global ACTIVE
    body = await req.json()
    has_image = any(isinstance(m.get("content"), list) for m in body["messages"])

    if not body.get("stream"):
        ACTIVE += 1
        try:
            await asyncio.sleep(2.5 + random.random())
        finally:
            ACTIVE -= 1
        content = json.dumps(GRADE) if has_image else random.choice(REPLIES)
        return JSONResponse({
            "id": "mock", "object": "chat.completion", "model": body["model"],
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 1400 if has_image else 200, "completion_tokens": 260, "total_tokens": 1660},
        })

    async def gen():
        global ACTIVE
        ACTIVE += 1
        n = 0
        try:
            def chunk(delta):
                return "data: " + json.dumps({"id": "mock", "object": "chat.completion.chunk",
                                              "choices": [{"index": 0, "delta": delta}]}) + "\n\n"
            await asyncio.sleep(0.15)  # prefill
            for _ in range(12):        # 模擬 gpt-oss 低強度推理
                n += 1
                yield chunk({"reasoning_content": "…"})
                await asyncio.sleep(tok_delay())
            for w in words(random.choice(REPLIES)):
                n += 1
                yield chunk({"content": w})
                await asyncio.sleep(tok_delay())
            yield "data: " + json.dumps({"choices": [], "usage": {"prompt_tokens": 300, "completion_tokens": n,
                                                                    "total_tokens": 300 + n}}) + "\n\n"
            yield "data: [DONE]\n\n"
        finally:
            ACTIVE -= 1

    return StreamingResponse(gen(), media_type="text/event-stream")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8001, log_level="warning")
