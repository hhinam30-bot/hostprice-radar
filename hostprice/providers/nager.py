"""Public holidays from Nager.Date (free, no API key).

Endpoint: https://date.nager.at/api/v3/NextPublicHolidays/{CC}
Docs:     https://date.nager.at/Api
"""

from __future__ import annotations

from datetime import date

from ..http import get_json

SOURCE_ID = "nager"
SOURCE_NAME = "Nager.Date public holidays"
API_URL = "https://date.nager.at/api/v3/NextPublicHolidays/{country_code}"

# Common holiday names → Korean, for the 한국어 toggle.
NAME_KO = {
    "new year's day": "새해 첫날",
    "new year": "새해",
    "new year's eve": "크리스마스 이브",
    "christmas day": "크리스마스",
    "noël": "크리스마스",
    "jour de l'an": "새해 첫날",
    "boxing day": "박싱 데이",
    "martin luther king, jr. day": "마틴 루터 킹 데이",
    "washington's birthday": "대통령의 날",
    "presidents day": "대통령의 날",
    "memorial day": "메모리얼 데이",
    "independence day": "독립기념일",
    "labour day": "노동절",
    "labor day": "노동절",
    "columbus day": "콜럼버스 데이",
    "veterans day": "재향군인의 날",
    "thanksgiving day": "추수감사절",
    "good friday": "성금요일",
    "easter monday": "부활절 월요일",
    "lunar new year": "설날",
    "설날": "설날",
    "새해": "새해 첫날",
    "크리스마스": "크리스마스",
    "3·1절": "3·1절",
    "삼일절": "3·1절",
    "元日": "새해 첫날(일본)",
    "成人の日": "성인의 날",
    "建国記念の日": "건국기념일",
    "天皇誕生日": "천황 탄생일",
    "春分の日": "춘분의 날",
}

SEASON_KEYS = ("christmas", "noël", "new year", "元日", "새해", "jour de l'an")
LUNAR_KEYS = ("lunar new year", "seollal", "설날")


def _keep(holiday: dict, country_code: str) -> bool:
    """Keep nationwide holidays. Nager flags UK regional days as non-global."""
    if holiday.get("global"):
        return True
    name = (holiday.get("name") or "").strip().lower()
    if country_code == "GB" and name == "new year's day":
        return True
    return False


def _surge(name: str, span_days: int) -> int:
    lowered = name.lower()
    if any(k in lowered for k in LUNAR_KEYS):
        return 110
    if any(k in lowered for k in SEASON_KEYS):
        return 95 if span_days >= 2 else 85
    if span_days >= 3:
        return 70
    if span_days >= 2:
        return 58
    return 48


def _why_en(name: str, span_days: int, city_name: str) -> str:
    if span_days >= 2:
        return (
            f"Public holiday ({name}) — a {span_days}-day break, so short trips into {city_name} "
            "and visits from family and friends lift demand for beds."
        )
    return (
        f"Public holiday ({name}) — offices and schools close and long-weekend trips "
        f"raise demand for short stays in {city_name}."
    )


def _why_ko(name_ko: str, span_days: int, city_name_ko: str) -> str:
    if span_days >= 2:
        return f"공휴일({name_ko}) — {span_days}일 연휴라 {city_name_ko}로 오는 짧은 여행과 가족 방문이 늘어요."
    return f"공휴일({name_ko}) — 관공서·학교가 쉬어 {city_name_ko} 숙소 단기 수요가 올라요."


def fetch_raw(country_code: str):
    return get_json(API_URL.format(country_code=country_code))


def build_events(raw, country_code: str, city: dict, window_from: date, window_to: date) -> list[dict]:
    """Turn Nager's holiday list into HostPrice Radar events within the window."""
    entries: list[tuple[date, dict]] = []
    for holiday in raw or []:
        try:
            day = date.fromisoformat(holiday["date"])
        except (KeyError, TypeError, ValueError):
            continue
        if day < window_from or day > window_to:
            continue
        if not _keep(holiday, country_code):
            continue
        entries.append((day, holiday))
    entries.sort(key=lambda x: x[0])

    # Merge same-name holidays that touch (e.g. Korea's Seollal runs Feb 6–9).
    groups: list[dict] = []
    for day, holiday in entries:
        name = (holiday.get("name") or holiday.get("localName") or "Holiday").strip()
        key = name.lower()
        if groups and groups[-1]["key"] == key and (day - groups[-1]["end"]).days <= 2:
            groups[-1]["end"] = day
        else:
            groups.append({"key": key, "start": day, "end": day, "name": name, "local": holiday.get("localName") or name})

    events: list[dict] = []
    city_name = city["name"]
    city_ko = city["name_ko"]
    for group in groups:
        start, end = group["start"], group["end"]
        span = (end - start).days + 1
        nights = min(span, 6)
        name = group["name"]
        name_ko = NAME_KO.get(name.lower(), name)
        surge = _surge(name, span)
        events.append(
            {
                "id": f"nager-{country_code.lower()}-{start.isoformat()}-{group['key'][:24].replace(' ', '-')}",
                "cat": "holiday",
                "start": start.isoformat(),
                "end": end.isoformat(),
                "nights": nights,
                "surge": surge,
                "name": name,
                "name_ko": name_ko,
                "venue": f"{city['country']} · nationwide",
                "venue_ko": f"{city['country_ko']} 전역",
                "why": _why_en(name, span, city_name),
                "why_ko": _why_ko(name_ko, span, city_ko),
                "source": "live",
                "provider": SOURCE_ID,
                "url": None,
                "score": surge,
            }
        )
    return events
