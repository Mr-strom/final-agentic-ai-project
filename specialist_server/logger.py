"""JSONL logger capturing real A2A HTTP request/response exchanges as assignment evidence."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import get_settings


def log_a2a_exchange(direction: str, endpoint: str, payload: Any, ticket_id: str = "") -> None:
    log_path = Path(get_settings().a2a_log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ticket_id": ticket_id,
        "direction": direction,
        "endpoint": endpoint,
        "payload": payload,
    }
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
