import json
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hostprice import service  # noqa: E402
from hostprice.providers import comealone, espn, nager, suumer  # noqa: E402
import app as app_module  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
FIXED_TODAY = date(2026, 12, 25)


def load_fixture(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    """Pin 'today' so the 90-day window and fixtures stay deterministic."""
    monkeypatch.setattr(service, "today_in_city", lambda city, now=None: FIXED_TODAY)
    service.clear_caches()
    yield
    service.clear_caches()


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail loudly if a test accidentally reaches the real internet."""

    def boom(*_args, **_kwargs):
        raise AssertionError("network call attempted during tests")

    monkeypatch.setattr(nager, "fetch_raw", boom)
    monkeypatch.setattr(comealone, "fetch_raw", boom)
    monkeypatch.setattr(suumer, "fetch_raw", boom)
    monkeypatch.setattr(
        espn,
        "fetch_city_games",
        lambda city, wf, wt, max_workers=8: {"events": [], "requests": 0, "errors": [], "skipped": True},
    )


@pytest.fixture
def sources(monkeypatch):
    """Patch the provider fetch layer with recorded real API responses."""
    monkeypatch.setattr(nager, "fetch_raw", lambda country_code: load_fixture("nager_us.json"))

    def fake_espn(city, wf, wt, max_workers=8):
        if city["id"] == "miami":
            raw = load_fixture("espn_team_schedule_nba.json")
            events = espn.parse_team_schedule(raw, "nba", city, wf, wt)
            return {"events": events, "requests": 1, "errors": [], "skipped": False}
        if city["id"] == "london":
            raw = load_fixture("espn_scoreboard_eng1.json")
            events = espn.parse_scoreboard(raw, "eng.1", city, wf, wt)
            return {"events": events, "requests": 1, "errors": [], "skipped": False}
        return {"events": [], "requests": 0, "errors": [], "skipped": True}

    monkeypatch.setattr(espn, "fetch_city_games", fake_espn)

    def fake_comealone(slug):
        if slug == "london":
            return load_fixture("comealone_london.json")
        return {"events": []}

    monkeypatch.setattr(comealone, "fetch_raw", fake_comealone)
    service.clear_caches()
    return True


@pytest.fixture
def client(tmp_path):
    application = app_module.create_app(
        {"DATA_DIR": str(tmp_path), "ADMIN_KEY": "test-admin-key", "TESTING": True}
    )
    return application.test_client()


@pytest.fixture
def client_no_admin(tmp_path):
    application = app_module.create_app({"DATA_DIR": str(tmp_path), "ADMIN_KEY": "", "TESTING": True})
    return application.test_client()
