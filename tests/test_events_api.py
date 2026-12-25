import time
from datetime import date

import pytest

from hostprice import service
from hostprice.providers import nager

EVENT_KEYS = {
    "id", "cat", "start", "end", "nights", "surge", "name", "name_ko",
    "venue", "venue_ko", "why", "why_ko", "source", "provider", "url",
}


def test_events_endpoint_requires_city(client, sources):
    res = client.get("/api/events")
    assert res.status_code == 400
    assert res.get_json()["error"] == "city_required"


def test_events_endpoint_unknown_city_returns_404_with_supported_list(client, sources):
    res = client.get("/api/events?city=Atlantis")
    assert res.status_code == 404
    body = res.get_json()
    assert body["error"] == "unknown_city"
    assert "miami" in body["supported"] and "busan" in body["supported"]


def test_miami_events_combine_live_and_curated_sources(client, sources):
    res = client.get("/api/events?city=Miami")  # case-insensitive alias
    assert res.status_code == 200
    data = res.get_json()

    assert data["city"]["id"] == "miami"
    assert data["city"]["name"] == "Miami" and data["city"]["name_ko"] == "마이애미"
    assert data["window"] == {"from": "2026-12-25", "to": "2027-03-25", "days": 90}
    assert data["data_status"] == "live"

    events = data["events"]
    assert events, "expected at least one event"
    for ev in events:
        assert set(ev) == EVENT_KEYS
        assert ev["source"] in ("live", "curated")
        assert isinstance(ev["surge"], int) and 5 <= ev["surge"] <= 150
        assert 1 <= ev["nights"] <= 7
        assert data["window"]["from"] <= ev["start"] <= ev["end"] <= data["window"]["to"]
        assert ev["name"] and ev["name_ko"] and ev["why"] and ev["why_ko"]

    # sorted by start date, then demand
    starts = [e["start"] for e in events]
    assert starts == sorted(starts)

    # live sports from ESPN fixture + live holidays from Nager
    espn_events = [e for e in events if e["provider"] == "espn"]
    assert [e["name"] for e in espn_events] == ["Charlotte Hornets at Miami Heat"]
    assert espn_events[0]["source"] == "live"

    holiday_names = {e["name"] for e in events if e["provider"] == "nager"}
    assert {"Christmas Day", "New Year's Day", "Martin Luther King, Jr. Day", "Presidents Day"} <= holiday_names

    # curated anchors
    curated_names = [e["name"] for e in events if e["source"] == "curated"]
    assert "Discover Boating Miami International Boat Show 2027" in curated_names
    assert "Life Time Miami Marathon & Half 2027" in curated_names
    assert all(e["provider"] == "curated" for e in events if e["source"] == "curated")

    # summary matches payload
    summary = data["summary"]
    assert summary["total"] == len(events)
    assert summary["live"] == sum(1 for e in events if e["source"] == "live")
    assert summary["curated"] == sum(1 for e in events if e["source"] == "curated")
    assert sum(summary["by_cat"].values()) == len(events)
    assert summary["top_event_id"] in {e["id"] for e in events}

    # provider statuses
    statuses = {s["id"]: s for s in data["sources"]}
    assert statuses["nager"]["status"] == "ok" and statuses["nager"]["count"] == 4
    assert statuses["espn"]["status"] == "ok" and statuses["espn"]["count"] == 1
    assert statuses["comealone"]["status"] == "empty"
    assert statuses["curated"]["status"] == "ok" and statuses["curated"]["count"] == 6
    assert "suumer" not in statuses  # opt-in source, off by default


def test_london_events_include_soccer_and_comealone_live_listings(client, sources):
    res = client.get("/api/events?city=london")
    assert res.status_code == 200
    data = res.get_json()
    events = data["events"]
    providers = {e["provider"] for e in events}
    assert {"nager", "espn", "comealone", "curated"} <= providers

    soccer = [e for e in events if e["provider"] == "espn"]
    assert [e["name"] for e in soccer] == ["Sunderland at Chelsea"]
    assert soccer[0]["venue"] == "Stamford Bridge"

    live_listings = [e for e in events if e["provider"] == "comealone"]
    assert any("Ballet Nights" in e["name"] for e in live_listings)
    assert not any("Angel Comedy RAW" in e["name"] for e in live_listings)
    assert all(e["url"] for e in live_listings)

    curated_names = {e["name"] for e in events if e["source"] == "curated"}
    assert "Bett UK 2027 · ExCeL London" in curated_names
    assert "Six Nations · England v France · Allianz Stadium" in curated_names


def test_city_payload_is_cached_for_one_hour(client, sources):
    first = client.get("/api/events?city=miami").get_json()
    assert first["cache"]["hit"] is False
    assert first["cache"]["ttl"] == 3600

    started = time.perf_counter()
    second = client.get("/api/events?city=miami").get_json()
    elapsed = time.perf_counter() - started
    assert second["cache"]["hit"] is True
    assert elapsed < 0.5, f"cached response took {elapsed:.3f}s"
    assert second["events"] == first["events"]
    assert second["cache"]["age_seconds"] >= 0


def test_cache_expires_after_ttl(client, sources, monkeypatch):
    monkeypatch.setattr(service, "CACHE_TTL", 0.05)
    assert service.get_city_payload("miami")["cache"]["hit"] is False
    assert service.get_city_payload("miami")["cache"]["hit"] is True
    time.sleep(0.08)
    assert service.get_city_payload("miami")["cache"]["hit"] is False


def test_provider_failure_degrades_gracefully(client, sources, monkeypatch):
    def boom(*_args, **_kwargs):
        raise RuntimeError("upstream down")

    monkeypatch.setattr(nager, "fetch_raw", boom)
    service.clear_caches()
    res = client.get("/api/events?city=miami")
    assert res.status_code == 200
    data = res.get_json()
    statuses = {s["id"]: s for s in data["sources"]}
    assert statuses["nager"]["status"] == "error"
    assert "upstream down" in statuses["nager"]["detail"]
    assert data["events"], "other providers must still populate the feed"
    assert data["data_status"] == "live"


def test_all_providers_down_falls_back_to_curated_only(client, sources, monkeypatch):
    for module, attr in ((nager, "fetch_raw"),):
        monkeypatch.setattr(module, attr, lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))
    from hostprice.providers import comealone, espn

    monkeypatch.setattr(espn, "fetch_city_games", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))
    monkeypatch.setattr(comealone, "fetch_raw", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))
    service.clear_caches()
    data = client.get("/api/events?city=miami").get_json()
    assert data["events"]
    assert all(e["source"] == "curated" for e in data["events"])
    assert data["data_status"] == "curated"


def test_stacking_adds_bonus_when_events_share_a_date():
    events = [
        {"id": "a", "start": "2027-01-15", "end": "2027-01-15", "surge": 50, "why": "x", "why_ko": "가"},
        {"id": "b", "start": "2027-01-15", "end": "2027-01-15", "surge": 40, "why": "y", "why_ko": "나"},
        {"id": "c", "start": "2027-01-20", "end": "2027-01-20", "surge": 40, "why": "z", "why_ko": "다"},
        {"id": "low", "start": "2027-01-15", "end": "2027-01-15", "surge": 20, "why": "w", "why_ko": "라"},
    ]
    service._apply_stacking(events)
    assert events[0]["surge"] == 55 and events[0]["stacked_with"] == 1
    assert events[1]["surge"] == 45
    assert "Stacks with 1 other event" in events[0]["why"]
    assert "같은 날 다른 행사 1건" in events[0]["why_ko"]
    assert events[2]["surge"] == 40 and "stacked_with" not in events[2]
    assert events[3]["surge"] == 20  # below threshold, not counted or boosted


def test_merge_clean_drops_live_duplicate_of_curated_event():
    events = [
        {"id": "curated-nye-south-beach", "source": "curated", "name": "New Year’s Eve · South Beach",
         "start": "2026-12-31", "end": "2027-01-02", "nights": 3, "surge": 120, "provider": "curated"},
        {"id": "ca-miami-nye", "source": "live", "name": "New Year's Eve South Beach Party",
         "start": "2026-12-31", "end": "2026-12-31", "nights": 1, "surge": 70, "provider": "comealone"},
        {"id": "ca-miami-other", "source": "live", "name": "Ballet Flamenco de Andalucía",
         "start": "2027-02-27", "end": "2027-02-27", "nights": 1, "surge": 52, "provider": "comealone"},
    ]
    merged = service._merge_and_clean(events)
    ids = {e["id"] for e in merged}
    assert "ca-miami-nye" not in ids
    assert {"curated-nye-south-beach", "ca-miami-other"} <= ids


def test_select_drops_low_signal_live_events_and_caps_sports():
    events = []
    for i in range(30):
        events.append({"id": f"espn-{i}", "source": "live", "cat": "sports", "provider": "espn",
                       "start": f"2027-01-{10 + i % 15:02d}", "end": "2027-01-10", "nights": 1,
                       "surge": 40 + (i % 5), "score": 40, "name": f"Game {i}", "why": "x", "why_ko": "x"})
    events.append({"id": "espn-low", "source": "live", "cat": "sports", "provider": "espn",
                   "start": "2027-01-05", "end": "2027-01-05", "nights": 1, "surge": 32, "score": 32,
                   "name": "Low signal", "why": "x", "why_ko": "x"})
    events.append({"id": "curated-x", "source": "curated", "cat": "culture", "provider": "curated",
                   "start": "2027-01-01", "end": "2027-01-03", "nights": 3, "surge": 100, "score": 100,
                   "name": "Big fest", "why": "x", "why_ko": "x"})
    selected = service._select(events)
    ids = {e["id"] for e in selected}
    assert "espn-low" not in ids
    assert "curated-x" in ids
    assert sum(1 for e in selected if e["provider"] == "espn") == service.CAPS["sports"]
    assert len(selected) <= service.MAX_EVENTS


def test_response_includes_no_waitlist_or_personal_data(client, sources):
    res = client.get("/api/events?city=miami")
    body = res.get_data(as_text=True).lower()
    assert "email" not in body
    assert "waitlist" not in body
