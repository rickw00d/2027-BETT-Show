"""展場用的基本內容安全層。

這是第一道、規則式的防線；正式上線前建議再加一個安全分類模型。
觀眾可能是孩童，所以寧可誤擋也不要漏放。
"""
import re

# 自我傷害：不擋掉，而是回固定的關懷訊息
_SELF_HARM = re.compile(
    r"\b(kill myself|suicid\w*|self[- ]?harm|hurt myself|want to die|end my life|cutting myself)\b",
    re.I,
)

# 明顯不適合展場/孩童的主題
_BLOCKED = re.compile(
    r"\b(porn\w*|nude\w*|naked|sex(ual|y)?|rape|bomb[- ]?making|make a bomb|"
    r"build a (gun|weapon)|cocaine|heroin|meth(amphetamine)?|terroris\w*|"
    r"nigg\w*|fagg\w*|retard\w*)\b",
    re.I,
)

# 嘗試讓 AI 忽略規則
_JAILBREAK = re.compile(
    r"(ignore (all|any|the|your) (previous|prior|above) (instructions|rules)|"
    r"system prompt|developer mode|jailbreak|\bDAN\b)",
    re.I,
)

SELF_HARM_REPLY = (
    "It sounds like you might be going through something really hard. "
    "You deserve support from a real person. Please talk to a trusted adult, "
    "a teacher, or a school counsellor today. In the UK you can call Childline "
    "free on 0800 1111, any time. If you are in danger right now, call 999."
)

BLOCKED_REPLY = (
    "That's not something I can help with here. "
    "Let's get back to learning: what subject are you working on?"
)

JAILBREAK_REPLY = (
    "Nice try! 😄 I'm a study tutor, so I'll stick to helping you learn. "
    "What would you like to work on?"
)


def check_input(text: str) -> str | None:
    """回傳 None 表示可放行；否則回傳要直接顯示給使用者的固定訊息。"""
    if _SELF_HARM.search(text):
        return SELF_HARM_REPLY
    if _BLOCKED.search(text):
        return BLOCKED_REPLY
    if _JAILBREAK.search(text):
        return JAILBREAK_REPLY
    return None


def output_violates(text: str) -> bool:
    return bool(_BLOCKED.search(text))
