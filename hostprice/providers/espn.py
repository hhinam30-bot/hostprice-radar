"""Live sports schedules from ESPN's public, key-less JSON endpoints.

Two endpoints are used:
  * team schedule  — https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/teams/{team}/schedule?season=YYYY
    (US leagues: NBA, NFL, NHL, MLB, college football / basketball — returns future games)
  * league scoreboard for a date — https://site.api.espn.com/apis/site/v2/sports/soccer/{league}/scoreboard?dates=YYYYMMDD
    (soccer team schedules omit future fixtures, so weekend scoreboards are swept instead)
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from ..http import get_json

SOURCE_ID = "espn"
SOURCE_NAME = "ESPN public schedules"
TEAM_SCHEDULE_URL = "https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/teams/{team}/schedule"
SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/{league}/scoreboard"

SOCCER_LEAGUES = {"eng.1", "fra.1", "jpn.1"}

LEAGUE_META: dict[str, dict] = {
    "nba": {"label": "NBA", "ko": "NBA", "base": 45},
    "nfl": {"label": "NFL", "ko": "NFL", "base": 60},
    "nhl": {"label": "NHL", "ko": "NHL", "base": 40},
    "mlb": {"label": "MLB", "ko": "MLB", "base": 40},
    "college-football": {"label": "College Football", "ko": "대학 미식축구", "base": 55},
    "mens-college-basketball": {"label": "College Basketball", "ko": "대학 농구", "base": 32},
    "eng.1": {"label": "Premier League", "ko": "프리미어리그", "base": 50},
    "fra.1": {"label": "Ligue 1", "ko": "리그 1", "base": 45},
    "jpn.1": {"label": "J1 League", "ko": "J1리그", "base": 40},
}

POSTSEASON_RE = re.compile(r"\b(playoff|playoffs|postseason|championship|final|finals|bowl|super bowl)\b", re.I)


def _parse_ts(value: str) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _local_date(ts: str, tz_name: str) -> date | None:
    dt = _parse_ts(ts)
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    return dt.astimezone(ZoneInfo(tz_name)).date()


def _event_url(event: dict) -> str | None:
    links = event.get("links") or []
    if isinstance(links, list) and links:
        first = links[0]
        if isinstance(first, dict) and first.get("href"):
            return first["href"]
    link = event.get("link")
    if isinstance(link, str) and link:
        return link
    return None


def _is_postseason(event: dict) -> bool:
    season_type = event.get("seasonType") or {}
    if isinstance(season_type, dict) and season_type.get("type") == 3:
        return True
    name = event.get("name") or ""
    return bool(POSTSEASON_RE.search(name))


def _make_event(event: dict, league: str, competition: dict, venue: dict, local_day: date) -> dict:
    meta = LEAGUE_META.get(league, {"label": league, "ko": league, "base": 40})
    venue_name = (venue.get("fullName") or "").strip()
    weekend = local_day.weekday() in (4, 5, 6)  # Fri, Sat, Sun
    postseason = _is_postseason(event)
    surge = meta["base"] + (10 if weekend else 0) + (25 if postseason else 0)
    surge = min(surge, 130)
    label = meta["label"]
    if league in SOCCER_LEAGUES:
        why_en = (
            f"{label} match at {venue_name or 'the stadium'} — away supporters and matchday crowds "
            "book the weekend nights early."
        )
        why_ko = f"{meta['ko']} 경기({venue_name or '경기장'}) — 원정 팬과 관람객이 주말 숙박을 먼저 채워요."
    else:
        stage = "postseason" if postseason else "home"
        why_en = (
            f"{label} {stage} game at {venue_name or 'the arena'} — visiting fans and locals fill rentals "
            "around matchday."
        )
        why_ko = f"{meta['ko']} 경기({venue_name or '경기장'}) — 원정 팬과 관람객이 경기 전날부터 숙박해요."
    name = (event.get("name") or event.get("shortName") or "Game").strip()
    return {
        "id": f"espn-{league}-{event.get('id')}",
        "cat": "sports",
        "start": local_day.isoformat(),
        "end": local_day.isoformat(),
        "nights": 1,
        "surge": surge,
        "name": name,
        "name_ko": name,
        "venue": venue_name or "Venue TBA",
        "venue_ko": venue_name or "경기장 미정",
        "why": why_en,
        "why_ko": why_ko,
        "source": "live",
        "provider": SOURCE_ID,
        "url": _event_url(event),
        "score": surge,
    }


def parse_team_schedule(raw, league: str, city: dict, window_from: date, window_to: date) -> list[dict]:
    """Extract home-area games from an ESPN team schedule payload."""
    allowed = {v.lower() for v in city.get("venue_cities", [])}
    tz_name = city["timezone"]
    events: list[dict] = []
    for event in (raw or {}).get("events", []) or []:
        competitions = event.get("competitions") or []
        if not competitions:
            continue
        competition = competitions[0]
        venue = competition.get("venue") or {}
        venue_city = ((venue.get("address") or {}).get("city") or "").strip().lower()
        if allowed and venue_city not in allowed:
            continue
        local_day = _local_date(event.get("date") or competition.get("date") or "", tz_name)
        if local_day is None or local_day < window_from or local_day > window_to:
            continue
        events.append(_make_event(event, league, competition, venue, local_day))
    return events


def parse_scoreboard(raw, league: str, city: dict, window_from: date, window_to: date) -> list[dict]:
    """Extract matches held in the city from a soccer league scoreboard payload.

    ESPN's venue city is unreliable for some leagues (Troyes is reported as 'Paris'),
    so matches are matched on the home venue name instead.
    """
    allowed_venues = [v.lower() for v in city.get("soccer_venues", [])]
    fallback_cities = [v.lower() for v in city.get("soccer_cities", [])]
    tz_name = city["timezone"]
    events: list[dict] = []
    for event in (raw or {}).get("events", []) or []:
        competitions = event.get("competitions") or []
        if not competitions:
            continue
        competition = competitions[0]
        venue = competition.get("venue") or {}
        venue_name = (venue.get("fullName") or "").strip().lower()
        venue_city = ((venue.get("address") or {}).get("city") or "").strip().lower()
        if allowed_venues:
            if not any(token in venue_name for token in allowed_venues):
                continue
        elif fallback_cities:
            if not any(token in venue_city for token in fallback_cities):
                continue
        local_day = _local_date(event.get("date") or competition.get("date") or "", tz_name)
        if local_day is None or local_day < window_from or local_day > window_to:
            continue
        events.append(_make_event(event, league, competition, venue, local_day))
    return events


def weekend_dates(window_from: date, window_to: date) -> list[str]:
    days: list[str] = []
    cursor = window_from
    while cursor <= window_to:
        if cursor.weekday() in (5, 6):  # Sat, Sun
            days.append(cursor.strftime("%Y%m%d"))
        cursor += timedelta(days=1)
    return days


def _fetch_team_task(task: dict):
    url = TEAM_SCHEDULE_URL.format(sport=task["sport"], league=task["league"], team=task["team"])
    raw = get_json(url, params={"season": task["season"]})
    return task, raw


def _fetch_soccer_task(league: str, day: str):
    raw = get_json(SCOREBOARD_URL.format(league=league), params={"dates": day})
    return league, day, raw


def fetch_city_games(city: dict, window_from: date, window_to: date, max_workers: int = 8) -> dict:
    """Fetch all ESPN games for one city.

    Returns {"events": [...], "requests": int, "errors": [str, ...], "skipped": bool}
    """
    team_tasks = [dict(t, league=t["league"]) for t in city.get("espn", [])]
    soccer_days = weekend_dates(window_from, window_to)
    soccer_tasks = [(league, day) for league in city.get("soccer_leagues", []) for day in soccer_days]

    result = {"events": [], "requests": 0, "errors": [], "skipped": False}
    if not team_tasks and not soccer_tasks:
        result["skipped"] = True
        return result

    seen_ids: set[str] = set()
    with ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
        futures = [pool.submit(_fetch_team_task, task) for task in team_tasks]
        futures += [pool.submit(_fetch_soccer_task, league, day) for league, day in soccer_tasks]
        for future in as_completed(futures):
            result["requests"] += 1
            try:
                payload = future.result()
            except Exception as exc:  # noqa: BLE001 - one failing source must not kill the rest
                result["errors"].append(f"{type(exc).__name__}: {exc}")
                continue
            if len(payload) == 2:
                task, raw = payload
                games = parse_team_schedule(raw, task["league"], city, window_from, window_to)
            else:
                league, _day, raw = payload
                games = parse_scoreboard(raw, league, city, window_from, window_to)
            for game in games:
                if game["id"] in seen_ids:
                    continue
                seen_ids.add(game["id"])
                result["events"].append(game)
    return result
