"""SQLite store used for webhook idempotency: the same document is never processed twice."""

from __future__ import annotations

import json
import sqlite3
import threading
from typing import Any


class ResultStore:
    def __init__(self, path: str) -> None:
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS processed ("
            "sha256 TEXT PRIMARY KEY, status TEXT NOT NULL, result TEXT NOT NULL, "
            "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        self._db.commit()

    def get(self, sha256: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute(
                "SELECT result FROM processed WHERE sha256 = ?", (sha256,)
            ).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, sha256: str, result: dict[str, Any]) -> None:
        with self._lock:
            self._db.execute(
                "INSERT OR REPLACE INTO processed (sha256, status, result) VALUES (?, ?, ?)",
                (sha256, result["status"], json.dumps(result)),
            )
            self._db.commit()
