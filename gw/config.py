"""Settings, read from environment variables (or a .env file next to the project)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


_load_dotenv()

DATABASE_URL = os.environ.get("GW_DATABASE_URL", f"sqlite:///{ROOT / 'data' / 'golfwatch.db'}")
YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY", "")
# Local model for extraction (free, runs on your own GPU through Ollama)
OLLAMA_URL = os.environ.get("GW_OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("GW_OLLAMA_MODEL", "qwen2.5:7b-instruct")
# Minutes of transcript read from the start and the end of each video
TRANSCRIPT_HEAD_MIN = int(os.environ.get("GW_TRANSCRIPT_HEAD_MIN", "6"))
TRANSCRIPT_TAIL_MIN = int(os.environ.get("GW_TRANSCRIPT_TAIL_MIN", "5"))
# Extraction answers below this confidence go to the review queue
REVIEW_THRESHOLD = float(os.environ.get("GW_REVIEW_THRESHOLD", "0.75"))
