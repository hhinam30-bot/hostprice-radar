"""Early-access / 14-day trial waitlist, persisted as a JSON file in DATA_DIR.

Only the minimum is stored: normalised email, city id, timestamp. No IPs, no
user agents. The public API exposes counts only; the full list needs the admin key.
"""

from __future__ import annotations

import json
import os
import re
import threading
import uuid
from datetime import datetime, timezone

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+$")
MAX_EMAIL_LEN = 254
MAX_CITY_LEN = 40

_lock = threading.Lock()


def waitlist_path(data_dir: str) -> str:
    return os.path.join(data_dir, "waitlist.json")


def normalize_email(value: str | None) -> str:
    return (value or "").strip().lower()


def is_valid_email(email: str) -> bool:
    if not email or len(email) > MAX_EMAIL_LEN:
        return False
    if ".." in email:
        return False
    return bool(EMAIL_RE.match(email))


def _read(path: str) -> list[dict]:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return []
    if isinstance(data, dict):
        data = data.get("entries", [])
    return data if isinstance(data, list) else []


def _write(path: str, entries: list[dict]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = f"{path}.{uuid.uuid4().hex[:8]}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"entries": entries}, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def add_entry(data_dir: str, email: str, city_id: str, source: str = "web") -> dict:
    path = waitlist_path(data_dir)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _lock:
        entries = _read(path)
        for entry in entries:
            if entry.get("email") == email and entry.get("city") == city_id:
                return {"entry": entry, "duplicate": True, "count": len(entries)}
        entry = {
            "id": uuid.uuid4().hex[:12],
            "email": email,
            "city": city_id,
            "created_at": now,
            "source": source[:20],
        }
        entries.append(entry)
        _write(path, entries)
        return {"entry": entry, "duplicate": False, "count": len(entries)}


def summary(data_dir: str) -> dict:
    entries = _read(waitlist_path(data_dir))
    by_city: dict[str, int] = {}
    for entry in entries:
        city = entry.get("city") or "unknown"
        by_city[city] = by_city.get(city, 0) + 1
    last = max((e.get("created_at") or "" for e in entries), default=None)
    return {"count": len(entries), "by_city": by_city, "last_signup_at": last or None}


def all_entries(data_dir: str) -> list[dict]:
    return _read(waitlist_path(data_dir))
