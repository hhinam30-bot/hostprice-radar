"""HostPrice Radar — Flask entry point.

Run locally:   python app.py
On Render:     gunicorn app:app --workers 1 --threads 8 --timeout 60
"""

from __future__ import annotations

import os

from flask import Flask, jsonify, render_template, request, send_from_directory

from hostprice import __version__, service, waitlist
from hostprice.cities import CITIES, resolve_city

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
SUPPORTED_IDS = [c["id"] for c in CITIES]


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.update(
        DATA_DIR=os.environ.get("HOSTPRICE_DATA_DIR", os.path.join(BASE_DIR, "data")),
        ADMIN_KEY=os.environ.get("HOSTPRICE_ADMIN_KEY", "").strip(),
        MAX_CONTENT_LENGTH=16 * 1024,
        JSON_SORT_KEYS=False,
    )
    app.json.sort_keys = False
    if config:
        app.config.update(config)

    # ------------------------------------------------------------------ pages

    @app.get("/")
    def index():
        return render_template("index.html", version=__version__)

    @app.get("/robots.txt")
    def robots():
        return app.response_class("User-agent: *\nAllow: /\n", mimetype="text/plain")

    # -------------------------------------------------------------------- pwa

    @app.get("/manifest.webmanifest")
    def manifest():
        response = send_from_directory(
            STATIC_DIR, "manifest.webmanifest", mimetype="application/manifest+json"
        )
        response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/sw.js")
    def service_worker():
        response = send_from_directory(BASE_DIR, "sw.js", mimetype="text/javascript")
        response.headers["Cache-Control"] = "no-cache"
        response.headers["Service-Worker-Allowed"] = "/"
        return response

    @app.get("/icon-192.png")
    def icon_192():
        response = send_from_directory(STATIC_DIR, "icon-192.png", mimetype="image/png")
        response.headers["Cache-Control"] = "public, max-age=86400"
        return response

    @app.get("/icon-512.png")
    def icon_512():
        response = send_from_directory(STATIC_DIR, "icon-512.png", mimetype="image/png")
        response.headers["Cache-Control"] = "public, max-age=86400"
        return response

    # -------------------------------------------------------------------- api

    @app.get("/api/health")
    def api_health():
        return jsonify(status="ok", version=__version__, cities=len(CITIES))

    @app.get("/api/cities")
    def api_cities():
        cities = service.list_cities()
        return jsonify(cities=cities, count=len(cities))

    @app.get("/api/events")
    def api_events():
        raw_city = (request.args.get("city") or "").strip()
        if not raw_city:
            return jsonify(error="city_required", supported=SUPPORTED_IDS), 400
        city = resolve_city(raw_city)
        if not city:
            return jsonify(error="unknown_city", supported=SUPPORTED_IDS), 404
        payload = service.get_city_payload(city["id"])
        response = jsonify(payload)
        response.headers["Cache-Control"] = "public, max-age=300"
        return response

    @app.post("/api/waitlist")
    def api_waitlist_post():
        data = request.get_json(silent=True) or request.form.to_dict() or {}
        email = waitlist.normalize_email(str(data.get("email", "")))
        raw_city = str(data.get("city", "")).strip()
        if not email:
            return jsonify(ok=False, error="invalid_email", message="Please enter your email address."), 400
        if not waitlist.is_valid_email(email):
            return jsonify(ok=False, error="invalid_email", message="That email address doesn't look right."), 400
        city = resolve_city(raw_city)
        if not city:
            return jsonify(ok=False, error="invalid_city", supported=SUPPORTED_IDS), 400
        result = waitlist.add_entry(app.config["DATA_DIR"], email, city["id"])
        message = (
            "You're already on the list for this city — we'll be in touch soon."
            if result["duplicate"]
            else "You're in! We'll email you when your 14-day free trial opens."
        )
        return jsonify(
            ok=True,
            duplicate=result["duplicate"],
            city=city["id"],
            count=result["count"],
            message=message,
        )

    @app.get("/api/waitlist/count")
    def api_waitlist_count():
        info = waitlist.summary(app.config["DATA_DIR"])
        response = jsonify(info)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/admin/waitlist")
    def api_admin_waitlist():
        expected = app.config.get("ADMIN_KEY") or ""
        if not expected:
            return jsonify(error="admin_disabled"), 403
        supplied = request.headers.get("X-Admin-Key") or request.args.get("key") or ""
        if not supplied or supplied != expected:
            return jsonify(error="forbidden"), 403
        entries = waitlist.all_entries(app.config["DATA_DIR"])
        response = jsonify(count=len(entries), entries=entries)
        response.headers["Cache-Control"] = "no-store"
        return response

    # ------------------------------------------------------------- error/json

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        return response

    @app.errorhandler(404)
    def not_found(error):  # noqa: ARG001
        if request.path.startswith("/api/"):
            return jsonify(error="not_found"), 404
        return "Not found", 404

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
