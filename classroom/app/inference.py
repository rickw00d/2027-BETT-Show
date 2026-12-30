"""Shared generation settings for the live grader and the offline benchmark."""


def grading_options(model: str) -> dict:
    family = model.rsplit("/", 1)[-1].split(":", 1)[0].casefold()
    if family in {"gemma4", "qwen3.6"}:
        return {"reasoning_effort": "none"}
    return {}


def thinking_detected(message: dict, usage: dict | None = None) -> bool:
    details = (usage or {}).get("completion_tokens_details") or {}
    return bool(message.get("reasoning") or message.get("reasoning_content")
                or message.get("thinking") or details.get("reasoning_tokens")
                or "<think>" in (message.get("content") or "").casefold())
