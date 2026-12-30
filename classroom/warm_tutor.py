"""Prime only shared teaching instructions, never student questions or answers."""
import asyncio
import os
from pathlib import Path

import httpx

from app import prompts


async def warm():
    port = int(os.getenv("BETT_TUTOR_PORT", "18181"))
    slots = int(os.getenv("BETT_TUTOR_SLOTS", "50"))
    if not (1 <= port <= 65535 and 1 <= slots <= 50):
        raise ValueError("Invalid tutor port or slot count")
    key = Path(os.environ["BETT_TUTOR_KEY_FILE"]).read_text().strip()
    async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}",
                                 headers={"Authorization": f"Bearer {key}"},
                                 trust_env=False, timeout=180) as client:
        for _ in range(150):
            try:
                if (await client.get("/health")).is_success:
                    break
            except httpx.ConnectError:
                pass
            await asyncio.sleep(1)
        else:
            raise RuntimeError("Tutor did not become ready")

        async def prime(slot):
            response = await client.post("/v1/chat/completions", json={
                "model": "qwen2.5vl:7b", "id_slot": slot, "cache_prompt": True,
                "messages": [{"role": "system", "content": prompts.tutor_system("secondary")},
                             {"role": "user", "content": "Hello"}],
                "max_tokens": 3})
            response.raise_for_status()
            if not response.json()["choices"][0]["message"]["content"].strip():
                raise RuntimeError("Empty warm-up")
        await asyncio.gather(*(prime(i) for i in range(slots)))
        print(f"{slots} tutor slots ready")


if __name__ == "__main__":
    asyncio.run(warm())
