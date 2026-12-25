import json
from datetime import date
from pathlib import Path

from hostprice.cities import CITY_BY_ID, resolve_city
from hostprice.providers import _listing as L
from hostprice.providers import comealone, curated, espn, nager, suumer

FIXTURES = Path(__file__).resolve().parent / "fixtures"
WIN_FROM = date(2026, 12, 25)
WIN_TO = date(2027, 3, 25)


def load_fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


# ------------------------------------------------------------------- Nager.Date


def test_nager_groups_korean_seollal_dates_into_one_holiday():
    raw = load_fixture("nager_kr.json")
    events = nager.build_events(raw, "KR", CITY_BY_ID["seoul"], WIN_FROM, WIN_TO)
    seollal = [e for e in events if "Lunar New Year" in e["name"]]
    assert len(seollal) == 1, seollal
    ev = seollal[0]
    assert ev["start"] == "2027-02-06"
    assert ev["end"] == "2027-02-09"  # Feb 6, 8, 9 merged across the missing Feb 7
    assert ev["nights"] == 4
    assert ev["surge"] == 110
    assert ev["name_ko"] == "설날"
    assert ev["cat"] == "holiday"
    assert ev["source"] == "live" and ev["provider"] == "nager"
    assert "Seoul" in ev["why"] or "서울" in ev["why_ko"]


def test_nager_keeps_nationwide_gb_new_year_and_drops_regional_days():
    raw = load_fixture("nager_gb.json")
    events = nager.build_events(raw, "GB", CITY_BY_ID["london"], WIN_FROM, WIN_TO)
    names = {e["name"] for e in events}
    assert "New Year's Day" in names  # Nager flags it non-global, we keep it for GB
    assert "Saint Patrick's Day" not in names  # Northern Ireland only
    assert "Battle of the Boyne" not in names
    assert "2 January" not in names  # Scotland only
    assert all(WIN_FROM.isoformat() <= e["start"] <= WIN_TO.isoformat() for e in events)


def test_nager_window_filter_drops_holidays_outside_window():
    raw = load_fixture("nager_us.json")
    narrow_from, narrow_to = date(2027, 1, 1), date(2027, 2, 28)
    events = nager.build_events(raw, "US", CITY_BY_ID["austin"], narrow_from, narrow_to)
    starts = [e["start"] for e in events]
    assert "2027-01-01" in starts
    assert "2027-01-18" in starts
    assert "2026-12-25" not in starts  # before window
    assert "2027-03-26" not in starts  # after window (Good Friday)


# ------------------------------------------------------------------------- ESPN


def test_espn_team_schedule_keeps_only_home_area_games_and_boosts_weekend():
    raw = load_fixture("espn_team_schedule_nba.json")
    events = espn.parse_team_schedule(raw, "nba", CITY_BY_ID["miami"], WIN_FROM, WIN_TO)
    assert len(events) == 1, events
    ev = events[0]
    assert ev["name"] == "Charlotte Hornets at Miami Heat"
    assert ev["start"] == "2026-12-27"
    assert ev["venue"] == "Kaseya Center"
    assert ev["cat"] == "sports"
    assert ev["source"] == "live" and ev["provider"] == "espn"
    assert ev["surge"] == 55  # NBA base 45 + weekend (Sunday) 10
    assert ev["id"].startswith("espn-nba-")
    assert ev["nights"] == 1


def test_espn_soccer_scoreboard_matches_only_city_venues():
    raw = load_fixture("espn_scoreboard_eng1.json")
    events = espn.parse_scoreboard(raw, "eng.1", CITY_BY_ID["london"], WIN_FROM, WIN_TO)
    assert [e["name"] for e in events] == ["Sunderland at Chelsea"]
    ev = events[0]
    assert ev["venue"] == "Stamford Bridge"
    assert ev["start"] == "2027-01-16"
    assert ev["surge"] == 60  # Premier League base 50 + Saturday 10
    assert "Premier League" in ev["why"]


def test_espn_playoff_game_gets_postseason_bonus():
    raw = load_fixture("espn_team_schedule_nba.json")
    event = raw["events"][1]
    event = json.loads(json.dumps(event))
    event["seasonType"] = {"id": "3", "type": 3, "name": "Postseason"}
    comp = event["competitions"][0]
    venue = comp["venue"]
    local_day = date(2026, 12, 27)  # Sunday
    ev = espn._make_event(event, "nba", comp, venue, local_day)
    assert ev["surge"] == 80  # 45 base + 10 weekend + 25 postseason
    assert "postseason" in ev["why"]


def test_espn_weekend_dates_only_saturdays_and_sundays():
    days = espn.weekend_dates(date(2026, 12, 25), date(2027, 1, 3))
    assert days == ["20261226", "20261227", "20270102", "20270103"]


# -------------------------------------------------------------------- Come Alone


def test_comealone_filters_noise_and_keeps_significant_listings():
    raw = load_fixture("comealone_london.json")
    events = comealone.build_events(raw, CITY_BY_ID["london"], WIN_FROM, WIN_TO)
    names = [e["name"] for e in events]
    assert any("Ballet Nights" in n for n in names)
    assert any("Viennese New Year" in n for n in names)
    assert not any("Christmas Lights Walk" in n for n in names)
    assert not any("Angel Comedy RAW" in n for n in names)
    assert all(e["source"] == "live" and e["provider"] == "comealone" for e in events)
    assert all(e["surge"] >= 45 for e in events)
    assert all(e["why"] for e in events)
    # 9 of the 13 fixture rows are real, city-driving listings
    assert len(events) == 9


def test_comealone_groups_consecutive_listings_into_one_multi_night_event():
    def row(day, title="River Festival"):
        return {
            "id": f"x-{day}",
            "title": title,
            "start": f"{day}T18:00:00+00:00",
            "end": f"{day}T22:00:00+00:00",
            "venue": "Southbank Centre",
            "category": "Festival",
            "description": "Three-day riverside festival with live music and food stalls. Free entry.",
            "is_free": False,
            "source_url": "https://example.org/festival",
        }

    raw = {"events": [row("2027-01-08"), row("2027-01-09"), row("2027-01-10")]}
    events = comealone.build_events(raw, CITY_BY_ID["london"], WIN_FROM, WIN_TO)
    assert len(events) == 1
    ev = events[0]
    assert ev["start"] == "2027-01-08" and ev["end"] == "2027-01-10"
    assert ev["nights"] == 3
    assert ev["why"].startswith("Three-day riverside festival")
    assert ev["url"] == "https://example.org/festival"


def test_listing_helpers_filter_noise_and_score():
    assert L.is_noise("Music Bingo") is True
    assert L.is_noise("Karaoke Night") is True
    assert L.is_noise("New Year Vision Board Workshop") is True
    assert L.is_noise("Live Music") is True
    assert L.is_noise("Ballet Nights: The New Year's Day Concert 2027") is False
    assert L.is_noise_venue("Cepeda Branch Library") is True
    assert L.is_noise_venue("Royal Opera House") is False
    assert L.score_listing("City Marathon 2027", "sports", "City Stadium") > L.score_listing("Piano recital", "music", "Small Cafe")
    assert L.first_sentence("First sentence here. Second sentence.") == "First sentence here."


# ----------------------------------------------------------------------- Suumer


def test_suumer_drops_recurring_series_and_cancelled_and_groups_festival():
    def ev(day, title, category="festivals", status="scheduled", venue="Austin Convention Center"):
        return {
            "id": f"s-{day}-{title[:6]}",
            "title": title,
            "status": status,
            "start": {"date": day},
            "end": {"date": day},
            "category": {"key": category, "label": category},
            "venue": {"name": venue},
            "links": {"suumer": f"https://suumer.com/e/{day}", "source": None},
        }

    raw = {"pages": [{"events": [
        ev("2027-01-08", "Jazz Night", "live_music"),
        ev("2027-01-15", "Jazz Night", "live_music"),
        ev("2027-01-22", "Jazz Night", "live_music"),
        ev("2027-01-29", "Jazz Night", "live_music"),
        ev("2027-02-20", "Austin Marathon 2027", "sports"),
        ev("2027-02-21", "Austin Marathon 2027", "sports"),  # cancelled row below should be skipped
        ev("2027-02-22", "Austin Marathon 2027", "sports", status="cancelled"),
        ev("2027-03-05", "Spring Festival", "festivals"),
        ev("2027-03-06", "Spring Festival", "festivals"),
    ]}]}
    events = suumer.build_events(raw, CITY_BY_ID["austin"], WIN_FROM, WIN_TO)
    names = [e["name"] for e in events]
    assert "Jazz Night" not in names  # recurring series dropped
    marathon = next(e for e in events if e["name"] == "Austin Marathon 2027")
    assert marathon["start"] == "2027-02-20" and marathon["end"] == "2027-02-21"
    assert marathon["nights"] == 2
    festival = next(e for e in events if e["name"] == "Spring Festival")
    assert festival["nights"] == 2
    assert festival["url"].startswith("https://suumer.com/e/")


# ---------------------------------------------------------------------- Curated


def test_curated_events_clip_to_window_and_cap_nights():
    events = curated.build_events(CITY_BY_ID["busan"], WIN_FROM, WIN_TO)
    festival = next(e for e in events if "Haeundae Light Festival" in e["name"])
    assert festival["start"] == "2026-12-25"  # started Nov 28, clipped to window start
    assert festival["end"] == "2027-01-10"
    assert festival["nights"] == 7  # capped
    assert festival["source"] == "curated" and festival["provider"] == "curated"
    assert all(e["start"] >= WIN_FROM.isoformat() and e["end"] <= WIN_TO.isoformat() for e in events)


def test_curated_events_outside_window_are_excluded():
    later_from, later_to = date(2027, 2, 1), date(2027, 2, 28)
    events = curated.build_events(CITY_BY_ID["las-vegas"], later_from, later_to)
    # CES ended Jan 9 → excluded; NYE ended Jan 2 → excluded
    assert events == []


def test_curated_covers_every_supported_city_with_both_languages():
    for city_id in CITY_BY_ID:
        events = curated.build_events(CITY_BY_ID[city_id], WIN_FROM, WIN_TO)
        assert events, city_id
        for ev in events:
            assert ev["name"] and ev["name_ko"] and ev["why"] and ev["why_ko"]
            assert 1 <= ev["nights"] <= 7
            assert 5 <= ev["surge"] <= 200


# ------------------------------------------------------------------------ Misc


def test_resolve_city_handles_ids_and_aliases():
    assert resolve_city("Miami")["id"] == "miami"
    assert resolve_city("nyc")["id"] == "new-york"
    assert resolve_city("las vegas")["id"] == "las-vegas"
    assert resolve_city("Atlantis") is None
    assert resolve_city("") is None
