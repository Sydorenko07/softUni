"""Configuration for the local homework solver."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def load_dotenv(path: Path = Path(".env")) -> None:
    """Load a small .env file without an additional dependency; environment wins."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


@dataclass(frozen=True)
class Config:
    telegram_token: str
    ai_provider: str
    gemini_api_key: str
    openai_api_key: str
    deepseek_api_key: str
    allowed_user_ids: frozenset[int]
    allowed_chat_ids: frozenset[int]
    screenshot_dir: Path | None
    screenshot_enabled: bool
    write_mode: str
    gemini_model: str
    gemini_fallback_model: str
    openai_model: str
    deepseek_model: str

    @classmethod
    def from_env(cls) -> "Config":
        load_dotenv()
        screenshot = os.getenv("SCREENSHOT_DIR", "").strip()
        mode = os.getenv("WRITE_MODE", "append").strip().lower()
        if mode not in {"append", "overwrite"}:
            mode = "append"
        provider = os.getenv("AI_PROVIDER", "gemini").strip().lower()
        if provider not in {"gemini", "openai", "deepseek"}:
            raise ValueError("AI_PROVIDER має бути gemini, openai або deepseek.")
        return cls(
            telegram_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            ai_provider=provider,
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            deepseek_api_key=os.getenv("DEEPSEEK_API_KEY", "").strip(),
            allowed_user_ids=_ids("ALLOWED_USER_IDS"),
            allowed_chat_ids=_ids("ALLOWED_CHAT_IDS"),
            screenshot_dir=Path(screenshot).expanduser() if screenshot else None,
            screenshot_enabled=os.getenv("SCREENSHOT_WATCH", "false").lower() in {"1", "true", "yes", "on"},
            write_mode=mode,
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip(),
            gemini_fallback_model=os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.6-flash").strip(),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-6.1-terra").strip(),
            deepseek_model=os.getenv("DEEPSEEK_MODEL", "deepseek-flash").strip(),
        )

    def active_api_key(self) -> str:
        return {
            "gemini": self.gemini_api_key,
            "openai": self.openai_api_key,
            "deepseek": self.deepseek_api_key,
        }[self.ai_provider]


def _ids(name: str) -> frozenset[int]:
    result: set[int] = set()
    for value in os.getenv(name, "").split(","):
        value = value.strip()
        if value:
            try:
                result.add(int(value))
            except ValueError:
                print(f"Невірний числовий ID у {name}: {value!r}")
    return frozenset(result)
