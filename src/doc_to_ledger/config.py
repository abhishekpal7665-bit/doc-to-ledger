from __future__ import annotations

import os
from dataclasses import dataclass


def _flag(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    extractor: str = "ollama"
    ollama_url: str = "http://localhost:11434"
    model: str = "qwen2.5:14b"
    use_vision: bool = False
    max_retries: int = 2
    webhook_secret: str = ""
    db_path: str = "./d2l.sqlite3"
    max_upload_mb: int = 10

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            extractor=os.environ.get("D2L_EXTRACTOR", cls.extractor),
            ollama_url=os.environ.get("D2L_OLLAMA_URL", cls.ollama_url),
            model=os.environ.get("D2L_MODEL", cls.model),
            use_vision=_flag("D2L_USE_VISION"),
            max_retries=int(os.environ.get("D2L_MAX_RETRIES", cls.max_retries)),
            webhook_secret=os.environ.get("D2L_WEBHOOK_SECRET", ""),
            db_path=os.environ.get("D2L_DB_PATH", cls.db_path),
            max_upload_mb=int(os.environ.get("D2L_MAX_UPLOAD_MB", cls.max_upload_mb)),
        )
