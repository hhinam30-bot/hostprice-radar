"""Shared helpers for community event listing feeds (Come Alone, Suumer)."""

from __future__ import annotations

import re
from datetime import date, timedelta

NOISE_RE = re.compile(
    r"\b("
    r"bingo|trivia|karaoke|open[\s-]?mic|happy[\s-]?hour|brunch|yoga|pilates|zumba|"
    r"story\s?time|support group|speed dating|pub quiz|quiz night|meetup|networking|"
    r"kids'? class|workshop|masterclass|clinic|webinar|info session|book club|"
    r"weekly|every (saturday|sunday|monday|tuesday|wednesday|thursday|friday)|"
    r"farmers'? market|garage sale|yard sale|church service|holy eucharist|mass at|morning walk|"
    r"walking tour|guided walk|walk\b|sketch night|drawing at the|"
    r"tee times|lunch special|dinner special|sale\b"
    r")\b",
    re.I,
)

NOISE_VENUE_RE = re.compile(r"library|branch\b|underground station|community centre? room", re.I)

GENERIC_TITLES = {
    "live music",
    "live band",
    "dj set",
    "dj night",
    "party",
    "happy hour",
    "live music night",
    "live music friday",
    "live music saturday",
    "live music sunday",
}

SIGNALS: list[tuple[re.Pattern, int]] = [
    (re.compile(r"\b(festival|fest|fiesta|feast|mardi gras|oktoberfest)\b", re.I), 15),
    (re.compile(r"\b(marathon|half marathon|10k|5k|triathlon|road race)\b", re.I), 25),
    (re.compile(r"\b(championship|champions|final|finals|playoff|grand prix|derby|super bowl)\b", re.I), 20),
    (re.compile(r"\b(expo|exposition|convention|conference|summit|trade show|world congress)\b", re.I), 15),
    (re.compile(r"\b(new year|new year's|nye|countdown|fireworks)\b", re.I), 30),
    (re.compile(r"\b(parade|carnival|gala|awards|premiere|opening night|ceremony)\b", re.I), 15),
    (re.compile(r"\b(concert|tour|symphony|orchestra|philharmonic|opera|recital)\b", re.I), 10),
    (re.compile(r"\b(fashion week|design week|art week|art fair|biennale|world cup)\b", re.I), 20),
]

VENUE_HINT_RE = re.compile(
    r"("
    r"arena|stadium|centre|center|convention|expo|exhibition|hall|theatre|theater|opera|dome|"
    r"auditorium|pavilion|palais|palace|stade de france|accor|o2|wembley|excel|royal albert|"
    r"big sight|kokugikan|budokan|makuhari|olympia|z[eé]nith|grand palais|philharmon|"
    r"concertgebouw|elbphilharmonie|salle pleyel|suntory hall|bunkamura|orchard hall"
    r")",
    re.I,
)

CAT_BASE = {"music": 30, "sports": 35, "culture": 25, "expo": 30, "business": 20}

CAT_KO = {
    "music": "음악·공연",
    "sports": "스포츠",
    "culture": "문화·축제",
    "holiday": "연휴",
    "expo": "전시·컨퍼런스",
    "business": "비즈니스",
}


def norm_title(title: str) -> str:
    return re.sub(r"\s+", " ", (title or "").strip().lower())


def norm_venue(venue: str) -> str:
    return re.sub(r"[^a-z0-9가-힣]+", " ", (venue or "").strip().lower()).strip()


def is_noise(title: str) -> bool:
    t = (title or "").strip()
    if len(t) < 4:
        return True
    if norm_title(t) in GENERIC_TITLES:
        return True
    return bool(NOISE_RE.search(t))


def is_noise_venue(venue: str) -> bool:
    return bool(NOISE_VENUE_RE.search(venue or ""))


def score_listing(title: str, cat: str, venue: str, is_free: bool = False, free_penalty: int = 5) -> int:
    score = CAT_BASE.get(cat, 25)
    for pattern, boost in SIGNALS:
        if pattern.search(title or ""):
            score += boost
    if venue and VENUE_HINT_RE.search(venue):
        score += 12
    if is_free:
        score -= free_penalty
    return score


def first_sentence(text: str | None, limit: int = 150) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"\s+", " ", str(text)).strip()
    cleaned = re.sub(r"^(source|going alone\?|did you know\?)[:\s]+", "", cleaned, flags=re.I)
    match = re.search(r"(.+?[.!?])(\s|$)", cleaned)
    sentence = match.group(1) if match else cleaned
    if len(sentence) > limit:
        sentence = sentence[: limit - 1].rsplit(" ", 1)[0] + "…"
    return sentence


def group_listings(items: list[dict]) -> list[dict]:
    """Group repeated listings of the same event (title + venue, consecutive dates).

    Each item needs: title, venue, start (date), end (date), cat, url, description,
    is_free, provider_id. Returns grouped dicts with start/end/occurrences.
    """
    ordered = sorted(items, key=lambda x: (x["start"], x["title"]))
    groups: list[dict] = []
    index: dict[tuple[str, str], list[dict]] = {}
    for item in ordered:
        key = (norm_title(item["title"]), norm_venue(item.get("venue") or ""))
        bucket = index.setdefault(key, [])
        target = None
        for group in reversed(bucket[-3:]):
            if (item["start"] - group["end"]).days <= 1:
                target = group
                break
        if target is None:
            target = {
                "title": item["title"],
                "venue": item.get("venue") or "",
                "start": item["start"],
                "end": item["end"],
                "occurrences": 0,
                "cat": item["cat"],
                "url": item.get("url"),
                "description": item.get("description") or "",
                "is_free": bool(item.get("is_free")),
                "provider_id": item.get("provider_id"),
                "raw_ids": [],
            }
            groups.append(target)
            bucket.append(target)
        target["end"] = max(target["end"], item["end"])
        target["occurrences"] += 1
        target["raw_ids"].append(item.get("raw_id"))
        if not target["description"] and item.get("description"):
            target["description"] = item["description"]

    # How many separate runs does each title have? (weekly series → many runs)
    runs_by_title: dict[str, int] = {}
    for group in groups:
        key_title = norm_title(group["title"])
        runs_by_title[key_title] = runs_by_title.get(key_title, 0) + 1
    for group in groups:
        group["title_runs"] = runs_by_title[norm_title(group["title"])]
    return groups


def is_series(group: dict) -> bool:
    """Recurring series (weekly trivia, daily markets) and long runs are not demand spikes."""
    span = (group["end"] - group["start"]).days + 1
    return span > 7 or group["occurrences"] >= 4 or group.get("title_runs", 1) >= 2


def clip_window(start: date, end: date, window_from: date, window_to: date) -> tuple[date, date] | None:
    if end < window_from or start > window_to:
        return None
    return max(start, window_from), min(end, window_to)


def nights_between(start: date, end: date, cap: int = 7) -> int:
    return max(1, min((end - start).days + 1, cap))
