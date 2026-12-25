"""US local event listings from Suumer's open API (free, no API key).

API:   https://suumer.com/api/v1/events?town=Austin,+TX&from=YYYY-MM-DD&to=YYYY-MM-DD&category=live_music&radius=15
Docs:  https://suumer.com/api  (please cite each event's Suumer page)
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date

from ..http import get_json
from . import _listing as L

SOURCE_ID = "suumer"
SOURCE_NAME = "Suumer open event feed"
API_URL = "https://suumer.com/api/v1/events"
CATEGORIES = ["live_music", "festivals"]
RADIUS_MILES = 15  # ≤ 15 miles allows a date range longer than 62 days
LIMIT = 50

MIN_SCORE = 42
MAX_EVENTS = 6

CATEGORY_MAP = {
    "live_music": "music",
    "music": "music",
    "dj_set": "music",
    "local_band": "music",
    "singer_songwriter": "music",
    "classical_music": "music",
    "symphony_orchestra": "music",
    "choral_music": "music",
    "chamber_music": "music",
    "concert": "music",
    "festival": "culture",
    "festivals": "culture",
    "arts": "culture",
    "art": "culture",
    "theater": "culture",
    "theatre": "culture",
    "dance_performance": "culture",
    "comedy": "culture",
    "stand_up_comedy": "culture",
    "film_screening": "culture",
    "block_party": "culture",
    "parade": "culture",
    "sports": "sports",
    "sports_fitness": "sports",
    "road_race": "sports",
    "college_football": "sports",
    "basketball_tournament": "sports",
    "airshow": "sports",
    "talks_ideas": "business",
    "public_lecture": "business",
    "lecture_series": "business",
    "conference": "business",
    "expo": "business",
}

SKIP_STATUSES = {"cancelled", "canceled", "postponed"}


def _query(town: str, category: str, window_from: date, window_to: date):
    params = {
        "town": town,
        "from": window_from.isoformat(),
        "to": window_to.isoformat(),
        "category": category,
        "radius": RADIUS_MILES,
        "limit": LIMIT,
    }
    return get_json(API_URL, params=params)


def fetch_raw(town: str, window_from: date, window_to: date) -> dict:
    """Fetch every configured category for a town. Returns {"categories": [...], "errors": [...]}"""
    pages: list[dict] = []
    errors: list[str] = []
    with ThreadPoolExecutor(max_workers=len(CATEGORIES)) as pool:
        futures = {pool.submit(_query, town, cat, window_from, window_to): cat for cat in CATEGORIES}
        for future in as_completed(futures):
            try:
                pages.append(future.result())
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{futures[future]}: {type(exc).__name__}: {exc}")
    return {"pages": pages, "errors": errors}


def _parse_day(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def build_events(raw, city: dict, window_from: date, window_to: date) -> list[dict]:
    pages = raw.get("pages", []) if isinstance(raw, dict) else (raw or [])
    items: list[dict] = []
    for page in pages:
        for ev in (page or {}).get("events", []) or []:
            if (ev.get("status") or "").lower() in SKIP_STATUSES:
                continue
            title = (ev.get("title") or "").strip()
            venue = ev.get("venue") or {}
            if L.is_noise(title) or L.is_noise_venue(venue.get("name") or ""):
                continue
            start_info = ev.get("start") or {}
            end_info = ev.get("end") or {}
            start = _parse_day(start_info.get("date") or start_info.get("dateTime"))
            end = _parse_day(end_info.get("date") or end_info.get("dateTime")) or start
            if start is None:
                continue
            if L.clip_window(start, end, window_from, window_to) is None:
                continue
            cat_key = ((ev.get("category") or {}).get("key") or "").lower()
            cat = CATEGORY_MAP.get(cat_key, "culture")
            links = ev.get("links") or {}
            items.append(
                {
                    "raw_id": ev.get("id"),
                    "title": title,
                    "venue": (venue.get("name") or "").strip(),
                    "start": start,
                    "end": end,
                    "cat": cat,
                    "url": links.get("suumer") or links.get("source"),
                    "description": ev.get("admission") or "",
                    "is_free": False,
                    "provider_id": SOURCE_ID,
                }
            )

    grouped = L.group_listings(items)
    scored: list[tuple[int, dict]] = []
    for group in grouped:
        if L.is_series(group):
            continue
        clipped = L.clip_window(group["start"], group["end"], window_from, window_to)
        if clipped is None:
            continue
        start, end = clipped
        score = L.score_listing(group["title"], group["cat"], group["venue"], group["is_free"])
        if score < MIN_SCORE:
            continue
        scored.append((score, dict(group, start=start, end=end, score=score)))

    scored.sort(key=lambda pair: (-pair[0], pair[1]["start"]))
    chosen = [group for _score, group in scored[:MAX_EVENTS]]

    events: list[dict] = []
    city_ko = city["name_ko"]
    for group in chosen:
        cat = group["cat"]
        why_en = (
            f"Local listing in {city['name']} ({group['venue'] or 'venue TBA'}) — "
            "check the link for doors and tickets; a busy night lifts short-stay demand nearby."
        )
        why_ko = (
            f"{city_ko} 지역 {L.CAT_KO.get(cat, '행사')} 일정이에요. "
            "관객이 몰리는 날은 근처 숙소 수요도 함께 올라요."
        )
        events.append(
            {
                "id": f"suumer-{city['id']}-{group['raw_ids'][0] or group['title'][:24]}",
                "cat": cat,
                "start": group["start"].isoformat(),
                "end": group["end"].isoformat(),
                "nights": L.nights_between(group["start"], group["end"]),
                "surge": min(group["score"] + 5, 90),
                "name": group["title"],
                "name_ko": group["title"],
                "venue": group["venue"] or city["name"],
                "venue_ko": group["venue"] or city_ko,
                "why": why_en,
                "why_ko": why_ko,
                "source": "live",
                "provider": SOURCE_ID,
                "url": group["url"],
                "score": group["score"],
            }
        )
    return events
