"""Community event listings from Come Alone's open feed (free, no API key).

Feed:   https://comealone.app/feed/v1/city/{slug}.json
Docs:   https://comealone.app/developers/
Licence: summaries CC BY 4.0 ('Come Alone / Meet & Mint'); event facts carry
         their own attribution/licence fields from public open sources.
"""

from __future__ import annotations

from datetime import date

from ..http import get_json
from . import _listing as L

SOURCE_ID = "comealone"
SOURCE_NAME = "Come Alone open events feed (CC BY 4.0)"
FEED_URL = "https://comealone.app/feed/v1/city/{slug}.json"

MIN_SCORE = 40
MAX_EVENTS = 10

CATEGORY_MAP = {
    "music": "music",
    "nightlife": "music",
    "culture": "culture",
    "arts": "culture",
    "art": "culture",
    "festival": "culture",
    "festivals": "culture",
    "food": "culture",
    "food & drink": "culture",
    "outdoors": "culture",
    "outdoor": "culture",
    "social": "culture",
    "community": "culture",
    "family": "culture",
    "film": "culture",
    "theatre": "culture",
    "theater": "culture",
    "market": "culture",
    "sports": "sports",
    "sport": "sports",
    "learning": "business",
    "business": "business",
}


def fetch_raw(slug: str):
    return get_json(FEED_URL.format(slug=slug))


def _parse_day(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def build_events(raw, city: dict, window_from: date, window_to: date) -> list[dict]:
    items: list[dict] = []
    for ev in (raw or {}).get("events", []) or []:
        title = (ev.get("title") or "").strip()
        venue_name = (ev.get("venue") or "").strip()
        if L.is_noise(title) or L.is_noise_venue(venue_name):
            continue
        start = _parse_day(ev.get("start"))
        end = _parse_day(ev.get("end")) or start
        if start is None:
            continue
        clipped = L.clip_window(start, end, window_from, window_to)
        if clipped is None:
            continue
        cat = CATEGORY_MAP.get((ev.get("category") or "").strip().lower(), "culture")
        items.append(
            {
                "raw_id": ev.get("id"),
                "title": title,
                "venue": venue_name,
                "start": start,
                "end": end,
                "cat": cat,
                "url": ev.get("source_url") or ev.get("url"),
                "description": ev.get("description") or "",
                "is_free": bool(ev.get("is_free")),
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
        sentence = L.first_sentence(group["description"])
        why_en = sentence or (
            f"Public event listing in {city['name']} — out-of-town visitors in for the night "
            "lift short-stay demand."
        )
        why_ko = (
            f"{city_ko}에서 열리는 {L.CAT_KO.get(cat, '행사')} 행사예요. "
            "외부 관람객이 오는 날은 숙박 수요도 함께 올라요."
        )
        events.append(
            {
                "id": f"ca-{city['id']}-{group['raw_ids'][0] or group['title'][:24]}",
                "cat": cat,
                "start": group["start"].isoformat(),
                "end": group["end"].isoformat(),
                "nights": L.nights_between(group["start"], group["end"]),
                "surge": min(group["score"] + 5, 90),
                "name": group["title"],
                "name_ko": group["title"],
                "venue": group["venue"] or city["name"],
                "venue_ko": group["venue"] or city["name_ko"],
                "why": why_en,
                "why_ko": why_ko,
                "source": "live",
                "provider": SOURCE_ID,
                "url": group["url"],
                "score": group["score"],
            }
        )
    return events
