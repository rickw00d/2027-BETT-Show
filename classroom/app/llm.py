"""OpenAI 相容 Chat Completions 用戶端(vLLM / SGLang / mock 皆可)。"""
import json
import os
from pathlib import Path
from typing import AsyncIterator

import httpx

from . import config

_client: httpx.AsyncClient | None = None


def tutor_headers(base_url: str) -> dict:
    key_file = os.environ.get("BETT_TUTOR_KEY_FILE")
    if key_file and base_url.rstrip("/") == "http://127.0.0.1:18181/v1":
        return {"Authorization": "Bearer " + Path(key_file).read_text().strip()}
    return {}


def client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(
            timeout=httpx.Timeout(120.0, connect=5.0),
            headers={"Authorization": f"Bearer {config.API_KEY}"},
            limits=httpx.Limits(max_connections=200, max_keepalive_connections=50),
        )
    return _client


async def close() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def stream_chat(base_url: str, model: str, messages: list[dict], **params) -> AsyncIterator[dict]:
    """逐段產出 {"type": "content"|"reasoning", "text": str} 或 {"type": "usage", ...}。"""
    body = {
        "model": model,
        "messages": messages,
        "stream": True,
        "stream_options": {"include_usage": True},
        **params,
    }
    async with client().stream("POST", f"{base_url}/chat/completions", headers=tutor_headers(base_url), json=body) as resp:
        if resp.status_code != 200:
            detail = (await resp.aread()).decode(errors="replace")[:300]
            raise RuntimeError(f"LLM HTTP {resp.status_code}: {detail}")
        async for line in resp.aiter_lines():
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            chunk = json.loads(data)
            if chunk.get("usage"):
                yield {"type": "usage", **chunk["usage"]}
            for choice in chunk.get("choices", []):
                delta = choice.get("delta") or {}
                # gpt-oss 經 vLLM 會把思考過程放在 reasoning_content / reasoning
                reasoning = delta.get("reasoning_content") or delta.get("reasoning")
                if reasoning:
                    yield {"type": "reasoning", "text": reasoning}
                if delta.get("content"):
                    yield {"type": "content", "text": delta["content"]}


async def chat(base_url: str, model: str, messages: list[dict], **params) -> tuple[str, dict]:
    """非串流呼叫，回傳 (內容, usage)。"""
    body = {"model": model, "messages": messages, "stream": False, **params}
    resp = await client().post(f"{base_url}/chat/completions", headers=tutor_headers(base_url), json=body)
    if resp.status_code != 200:
        raise RuntimeError(f"LLM HTTP {resp.status_code}: {resp.text[:300]}")
    data = resp.json()
    return data["choices"][0]["message"].get("content") or "", data.get("usage") or {}
