def test_index_serves_english_first_with_korean_toggle(client):
    res = client.get("/")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert '<html lang="en"' in html
    assert 'data-lang="en" aria-pressed="true"' in html
    assert 'data-lang="ko" aria-pressed="false"' in html
    assert "HostPrice Radar" in html
    assert "app.js" in html and "style.css" in html
    assert 'id="waitlist-form"' in html
    assert 'id="city-search"' in html
    assert 'id="event-list"' in html


def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.get_json()
    assert body["status"] == "ok"
    assert body["cities"] == 10


def test_cities_endpoint_lists_all_supported_cities(client):
    res = client.get("/api/cities")
    assert res.status_code == 200
    body = res.get_json()
    assert body["count"] == 10
    ids = [c["id"] for c in body["cities"]]
    assert ids == [
        "austin", "miami", "new-york", "los-angeles", "las-vegas",
        "london", "paris", "tokyo", "seoul", "busan",
    ]
    miami = next(c for c in body["cities"] if c["id"] == "miami")
    assert miami["name_ko"] == "마이애미"
    assert miami["timezone"] == "America/New_York"
    assert "espn" not in miami  # internal wiring must not leak


def test_security_headers_are_set(client):
    res = client.get("/")
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert res.headers["X-Frame-Options"] == "SAMEORIGIN"


def test_api_404_is_json(client):
    res = client.get("/api/does-not-exist")
    assert res.status_code == 404
    assert res.get_json()["error"] == "not_found"


def test_robots_txt(client):
    res = client.get("/robots.txt")
    assert res.status_code == 200
    assert "Allow: /" in res.get_data(as_text=True)


def test_static_assets_are_served(client):
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/style.css").status_code == 200
    assert client.get("/static/favicon.svg").status_code == 200
