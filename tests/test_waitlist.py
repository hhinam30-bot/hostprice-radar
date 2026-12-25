import json
import os


def test_signup_stores_normalised_email_and_reports_count(client):
    res = client.post("/api/waitlist", json={"email": "  Host@Example.COM ", "city": "Miami"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["ok"] is True
    assert body["duplicate"] is False
    assert body["count"] == 1
    assert body["city"] == "miami"
    assert "14-day" in body["message"]


def test_duplicate_signup_for_same_email_and_city_is_idempotent(client):
    client.post("/api/waitlist", json={"email": "host@example.com", "city": "miami"})
    res = client.post("/api/waitlist", json={"email": "HOST@example.com", "city": "Miami"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["duplicate"] is True
    assert body["count"] == 1
    assert "already" in body["message"]


def test_second_city_for_same_email_counts_separately(client):
    client.post("/api/waitlist", json={"email": "host@example.com", "city": "miami"})
    res = client.post("/api/waitlist", json={"email": "host@example.com", "city": "new-york"})
    assert res.get_json()["count"] == 2


def test_invalid_email_is_rejected(client):
    for bad in ("", "not-an-email", "a@b", "a@b..com", "a b@c.com", "@example.com"):
        res = client.post("/api/waitlist", json={"email": bad, "city": "miami"})
        assert res.status_code == 400, bad
        assert res.get_json()["error"] == "invalid_email"


def test_unknown_city_is_rejected(client):
    res = client.post("/api/waitlist", json={"email": "host@example.com", "city": "Atlantis"})
    assert res.status_code == 400
    body = res.get_json()
    assert body["error"] == "invalid_city"
    assert "miami" in body["supported"]


def test_form_encoded_post_also_works(client):
    res = client.post("/api/waitlist", data={"email": "form@example.com", "city": "tokyo"})
    assert res.status_code == 200
    assert res.get_json()["city"] == "tokyo"


def test_count_endpoint_exposes_only_aggregate_numbers(client):
    client.post("/api/waitlist", json={"email": "secret.person@example.com", "city": "miami"})
    client.post("/api/waitlist", json={"email": "other@example.com", "city": "miami"})
    client.post("/api/waitlist", json={"email": "third@example.com", "city": "seoul"})
    res = client.get("/api/waitlist/count")
    assert res.status_code == 200
    body = res.get_json()
    assert body["count"] == 3
    assert body["by_city"] == {"miami": 2, "seoul": 1}
    assert body["last_signup_at"]
    raw = res.get_data(as_text=True)
    assert "secret.person@example.com" not in raw
    assert "other@example.com" not in raw
    assert res.headers["Cache-Control"] == "no-store"


def test_admin_endpoint_requires_key(client):
    client.post("/api/waitlist", json={"email": "host@example.com", "city": "miami"})
    assert client.get("/api/admin/waitlist").status_code == 403
    assert client.get("/api/admin/waitlist", headers={"X-Admin-Key": "wrong"}).status_code == 403
    res = client.get("/api/admin/waitlist", headers={"X-Admin-Key": "test-admin-key"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["count"] == 1
    assert body["entries"][0]["email"] == "host@example.com"
    assert body["entries"][0]["city"] == "miami"
    # key can also be passed as a query parameter for quick checks
    assert client.get("/api/admin/waitlist?key=test-admin-key").status_code == 200


def test_admin_endpoint_disabled_without_configured_key(client_no_admin):
    client_no_admin.post("/api/waitlist", json={"email": "host@example.com", "city": "miami"})
    res = client_no_admin.get("/api/admin/waitlist", headers={"X-Admin-Key": "anything"})
    assert res.status_code == 403
    assert res.get_json()["error"] == "admin_disabled"


def test_signups_persist_in_data_dir_file(tmp_path):
    import app as app_module

    application = app_module.create_app({"DATA_DIR": str(tmp_path), "ADMIN_KEY": "k"})
    c1 = application.test_client()
    c1.post("/api/waitlist", json={"email": "persist@example.com", "city": "busan"})

    path = tmp_path / "waitlist.json"
    assert path.exists()
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["entries"][0]["email"] == "persist@example.com"
    assert stored["entries"][0]["city"] == "busan"
    assert "password" not in json.dumps(stored)

    # A fresh app instance pointing at the same DATA_DIR still sees the signup
    second = app_module.create_app({"DATA_DIR": str(tmp_path), "ADMIN_KEY": "k"})
    assert second.test_client().get("/api/waitlist/count").get_json()["count"] == 1
    assert sorted(os.listdir(tmp_path)) == ["waitlist.json"]
