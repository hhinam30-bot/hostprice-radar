"""Aggregate live + curated event sources into a city payload (with 1-hour caching)."""

from __future__ import annotations

import copy
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import __version__
from .cache import TTLCache
from .cities import CITY_BY_ID, CITIES, public_city, resolve_city
from .providers import comealone, curated, espn, nager, suumer

WINDOW_DAYS = int(os.environ.get("HOSTPRICE_WINDOW_DAYS", "90"))
CACHE_TTL = int(os.environ.get("HOSTPRICE_CACHE_TTL", "3600"))
SOURCE_TTL = int(os.environ.get("HOSTPRICE_SOURCE_TTL", "3600"))

CAPS = {"holiday": 6, "sports": 18, "other_live": 12}
STACK_THRESHOLD = 40
MAX_SURGE = 150
MAX_EVENTS = 48

_source_cache = TTLCache()
_city_cache: dict[str, dict] = {}
_city_lock = threading.RLock()

_TOKEN_STOP = {"the", "at", "vs", "v", "of", "and", "in", "on", "for", "a", "an", "to", "with"}


def today_in_city(city: dict, now: datetime | None = None) -> date:
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now.astimezone(ZoneInfo(city["timezone"])).date()


def _cached(key: str, loader):
    hit = _source_cache.get(key)
    if hit is not None:
        return hit
    value = loader()
    _source_cache.set(key, value, SOURCE_TTL)
    return value


def clear_caches() -> None:
    """Reset every in-memory cache (used by tests and the /api/_refresh dev hook)."""
    _source_cache.clear()
    with _city_lock:
        _city_cache.clear()


# --------------------------------------------------------------------------- providers


def _nager_events(city: dict, win_from: date, win_to: date) -> list[dict]:
    raw = _cached(
        f"nager:{city['country_code']}",
        lambda: nager.fetch_raw(city["country_code"]),
    )
    return nager.build_events(raw, city["country_code"], city, win_from, win_to)


def _espn_events(city: dict, win_from: date, win_to: date) -> list[dict]:
    result = _cached(
        f"espn:{city['id']}:{win_from.isoformat()}:{win_to.isoformat()}",
        lambda: espn.fetch_city_games(city, win_from, win_to),
    )
    if result.get("errors") and not result.get("events"):
        raise RuntimeError(f"ESPN failed: {result['errors'][0]}")
    return result.get("events", [])


def _comealone_events(city: dict, win_from: date, win_to: date) -> list[dict]:
    slug = city.get("comealone_slug")
    if not slug:
        return []
    raw = _cached(f"comealone:{slug}", lambda: comealone.fetch_raw(slug))
    return comealone.build_events(raw, city, win_from, win_to)


def _suumer_events(city: dict, win_from: date, win_to: date) -> list[dict]:
    town = city.get("suumer_town")
    if not town:
        return []
    raw = _cached(
        f"suumer:{town}:{win_from.isoformat()}:{win_to.isoformat()}",
        lambda: suumer.fetch_raw(town, win_from, win_to),
    )
    if raw.get("errors") and not raw.get("pages"):
        raise RuntimeError(f"Suumer failed: {raw['errors'][0]}")
    return suumer.build_events(raw, city, win_from, win_to)


def _curated_events(city: dict, win_from: date, win_to: date) -> list[dict]:
    return curated.build_events(city, win_from, win_to)


PROVIDERS = [
    ("nager", "Nager.Date public holidays", True, _nager_events),
    ("espn", "ESPN public schedules", True, _espn_events),
    ("comealone", "Come Alone open events (CC BY 4.0)", True, _comealone_events),
    ("suumer", "Suumer open events", True, _suumer_events),
    ("curated", "HostPrice Radar verified events", False, _curated_events),
]


def _suumer_enabled() -> bool:
    """Suumer is opt-in: its feed is slow and dominated by small recurring bar listings."""
    return os.environ.get("HOSTPRICE_ENABLE_SUUMER", "").strip().lower() in ("1", "true", "yes")


def active_providers() -> list[tuple]:
    return [spec for spec in PROVIDERS if spec[0] != "suumer" or _suumer_enabled()]


def _run_provider(spec, city: dict, win_from: date, win_to: date) -> dict:
    pid, name, live, func = spec
    started = time.perf_counter()
    status = {"id": pid, "name": name, "live": live, "status": "ok", "count": 0, "ms": 0, "detail": None}
    try:
        events = func(city, win_from, win_to)
        status["count"] = len(events)
        if not events:
            status["status"] = "empty"
        return {"status": status, "events": events}
    except Exception as exc:  # noqa: BLE001 - a provider failure must not break the page
        status["status"] = "error"
        status["detail"] = f"{type(exc).__name__}: {exc}"[:160]
        return {"status": status, "events": []}
    finally:
        status["ms"] = int((time.perf_counter() - started) * 1000)


# --------------------------------------------------------------------------- merging


def _tokens(name: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", (name or "").lower()) if t not in _TOKEN_STOP and len(t) > 2}


def _days_between(a: date, b: date) -> int:
    return abs((a - b).days)


def _is_duplicate_of_curated(live: dict, cur: dict) -> bool:
    ls, le = date.fromisoformat(live["start"]), date.fromisoformat(live["end"])
    cs, ce = date.fromisoformat(cur["start"]), date.fromisoformat(cur["end"])
    if le + timedelta(days=2) < cs or ce + timedelta(days=2) < ls:
        return False
    a, b = _tokens(live["name"]), _tokens(cur["name"])
    if not a or not b:
        return False
    common = a & b
    if len(common) < 2:
        return False
    similarity = len(common) / len(a | b)
    return similarity >= 0.45


def _merge_and_clean(events: list[dict]) -> list[dict]:
    by_id: dict[str, dict] = {}
    for ev in events:
        if not ev.get("id") or not ev.get("start") or not ev.get("end"):
            continue
        ev["nights"] = max(1, min(int(ev.get("nights") or 1), 7))
        ev["surge"] = max(5, min(int(ev.get("surge") or 10), MAX_SURGE))
        ev.setdefault("url", None)
        ev.setdefault("provider", "unknown")
        ev.setdefault("score", ev["surge"])
        by_id.setdefault(ev["id"], ev)
    merged = list(by_id.values())

    curated_events = [e for e in merged if e["source"] == "curated"]
    if curated_events:
        kept: list[dict] = []
        for ev in merged:
            if ev["source"] != "curated" and any(_is_duplicate_of_curated(ev, cur) for cur in curated_events):
                continue
            kept.append(ev)
        merged = kept
    return merged


def _apply_stacking(events: list[dict]) -> None:
    notable = [e for e in events if e["surge"] >= STACK_THRESHOLD]
    by_day: dict[str, list[str]] = {}
    spans: dict[str, tuple[date, date]] = {}
    for ev in notable:
        start, end = date.fromisoformat(ev["start"]), date.fromisoformat(ev["end"])
        spans[ev["id"]] = (start, end)
        day = start
        while day <= end:
            by_day.setdefault(day.isoformat(), []).append(ev["id"])
            day += timedelta(days=1)

    for ev in notable:
        start, end = spans[ev["id"]]
        others: set[str] = set()
        day = start
        while day <= end:
            for other_id in by_day.get(day.isoformat(), []):
                if other_id != ev["id"]:
                    others.add(other_id)
            day += timedelta(days=1)
        n = len(others)
        if n <= 0:
            continue
        bonus = min(15, 5 * n)
        ev["surge"] = min(MAX_SURGE, ev["surge"] + bonus)
        ev["stacked_with"] = n
        if not str(ev.get("why", "")).endswith("stack"):
            suffix_en = f" Stacks with {n} other event{'s' if n > 1 else ''} in town that day."
            suffix_ko = f" 같은 날 다른 행사 {n}건과 겹쳐 수요가 더 커요."
            ev["why"] = (ev.get("why") or "").rstrip() + suffix_en
            ev["why_ko"] = (ev.get("why_ko") or "").rstrip() + suffix_ko


def _select(events: list[dict]) -> list[dict]:
    """Cap each source family and drop low-signal live listings (below STACK_THRESHOLD)."""
    curated_events = [e for e in events if e["source"] == "curated"]
    live = [e for e in events if e["source"] == "live" and e["surge"] >= 35]
    holidays = sorted((e for e in live if e["cat"] == "holiday"),
                      key=lambda e: (-e["surge"], e["start"]))[: CAPS["holiday"]]
    sports = sorted((e for e in live if e["cat"] == "sports" and e["provider"] == "espn"),
                    key=lambda e: (-e["surge"], e["start"]))[: CAPS["sports"]]
    others = sorted((e for e in live if e["cat"] != "holiday" and e["provider"] in ("comealone", "suumer")),
                    key=lambda e: (-e.get("score", e["surge"]), e["start"]))[: CAPS["other_live"]]
    combined = curated_events + holidays + sports + others

    # final safety dedupe by id, sort by date then demand
    seen: set[str] = set()
    unique: list[dict] = []
    for ev in combined:
        if ev["id"] in seen:
            continue
        seen.add(ev["id"])
        unique.append(ev)
    unique.sort(key=lambda e: (e["start"], -e["surge"], e["name"]))
    return unique[:MAX_EVENTS]


def _public_event(ev: dict) -> dict:
    return {
        "id": ev["id"],
        "cat": ev["cat"],
        "start": ev["start"],
        "end": ev["end"],
        "nights": ev["nights"],
        "surge": ev["surge"],
        "name": ev["name"],
        "name_ko": ev.get("name_ko") or ev["name"],
        "venue": ev.get("venue") or "",
        "venue_ko": ev.get("venue_ko") or ev.get("venue") or "",
        "why": ev.get("why") or "",
        "why_ko": ev.get("why_ko") or ev.get("why") or "",
        "source": ev["source"],
        "provider": ev["provider"],
        "url": ev.get("url"),
    }


def _summarize(events: list[dict]) -> dict:
    by_cat: dict[str, int] = {}
    for ev in events:
        by_cat[ev["cat"]] = by_cat.get(ev["cat"], 0) + 1
    top = max(events, key=lambda e: (e["surge"], e["start"])) if events else None
    return {
        "total": len(events),
        "live": sum(1 for e in events if e["source"] == "live"),
        "curated": sum(1 for e in events if e["source"] == "curated"),
        "by_cat": by_cat,
        "top_event_id": top["id"] if top else None,
        "top_surge": top["surge"] if top else 0,
    }


def build_city_payload(city_id: str, now: datetime | None = None) -> dict:
    city = CITY_BY_ID[city_id]
    today = today_in_city(city, now)
    win_from = today
    win_to = today + timedelta(days=WINDOW_DAYS)

    results: list[dict] = []
    specs = active_providers()
    with ThreadPoolExecutor(max_workers=len(specs)) as pool:
        futures = [pool.submit(_run_provider, spec, city, win_from, win_to) for spec in specs]
        for future in futures:
            results.append(future.result())

    raw_events: list[dict] = []
    source_status: list[dict] = []
    for res in results:
        source_status.append(res["status"])
        raw_events.extend(res["events"])

    merged = _merge_and_clean(raw_events)
    _apply_stacking(merged)
    selected = _select(merged)
    events = [_public_event(ev) for ev in selected]

    live_ok = any(s["status"] == "ok" and s["live"] for s in source_status)
    data_status = "live" if live_ok else ("curated" if events else "empty")

    return {
        "city": public_city(city),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "window": {"from": win_from.isoformat(), "to": win_to.isoformat(), "days": WINDOW_DAYS},
        "data_status": data_status,
        "events": events,
        "summary": _summarize(events),
        "sources": source_status,
        "version": __version__,
    }


def get_city_payload(city_id: str, now: datetime | None = None) -> dict:
    """Cached city payload. Cached for CACHE_TTL seconds (default 3600)."""
    city = CITY_BY_ID[city_id]
    today = today_in_city(city, now)
    mono = time.monotonic()

    with _city_lock:
        item = _city_cache.get(city_id)
        if item and item["expires_mono"] > mono and item["payload"]["window"]["from"] == today.isoformat():
            payload = copy.deepcopy(item["payload"])
            payload["cache"] = {
                "hit": True,
                "age_seconds": round(mono - item["built_mono"], 2),
                "ttl": CACHE_TTL,
            }
            return payload

    payload = build_city_payload(city_id, now=now)
    with _city_lock:
        _city_cache[city_id] = {
            "payload": payload,
            "expires_mono": mono + CACHE_TTL,
            "built_mono": mono,
        }
    payload = copy.deepcopy(payload)
    payload["cache"] = {"hit": False, "age_seconds": 0.0, "ttl": CACHE_TTL}
    return payload


def list_cities() -> list[dict]:
    return [public_city(c) for c in CITIES]
