"""所有可調參數集中於此，皆可用環境變數覆寫(見 .env.example)。"""
import os
from pathlib import Path


def _load_dotenv() -> None:
    """讀 classroom/.env(若存在)。已設定的環境變數優先，不覆寫。"""
    path = Path(__file__).resolve().parent.parent / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


_load_dotenv()


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


# 推論端點(vLLM OpenAI 相容 API)。開發時指向 mock_llm.py。
TUTOR_BASE_URL = _env("TUTOR_BASE_URL", "http://127.0.0.1:8001/v1")
TUTOR_MODEL = _env("TUTOR_MODEL", "openai/gpt-oss-20b")
GRADER_BASE_URL = _env("GRADER_BASE_URL", "http://127.0.0.1:8001/v1")
GRADER_MODEL = _env("GRADER_MODEL", "Qwen/Qwen3-VL-30B-A3B-Instruct-FP8")
API_KEY = _env("LLM_API_KEY", "EMPTY")

# 並發控制：超過就排隊(依 capacity/concurrency_calc.py 估算，實機壓測後調整)
MAX_TUTOR_GENERATIONS = int(_env("MAX_TUTOR_GENERATIONS", "24"))
MAX_GRADER_JOBS = int(_env("MAX_GRADER_JOBS", "4"))

# 對話限制
MAX_HISTORY_MESSAGES = int(_env("MAX_HISTORY_MESSAGES", "12"))
MAX_INPUT_CHARS = int(_env("MAX_INPUT_CHARS", "600"))
MAX_TUTOR_TOKENS = int(_env("MAX_TUTOR_TOKENS", "600"))
MAX_IMAGE_BYTES = int(_env("MAX_IMAGE_BYTES", str(3 * 1024 * 1024)))

# 給觀眾掃的網址(展場本地網路上 EdgeXpert 的 IP)
PUBLIC_URL = _env("PUBLIC_URL", "http://192.168.50.10:8000")
BOOTH_WIFI_SSID = _env("BOOTH_WIFI_SSID", "EdgeXpert-Classroom")
BOOTH_WIFI_PASSWORD = _env("BOOTH_WIFI_PASSWORD", "")
BOOTH_WIFI_URL = _env("BOOTH_WIFI_URL", "")

# 大螢幕顯示用
DEVICE_NAME = _env("DEVICE_NAME", "MSI EdgeXpert")
SESSION_TTL_SECONDS = int(_env("SESSION_TTL_SECONDS", "90"))
