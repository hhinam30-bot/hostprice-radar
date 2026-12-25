"""PWA checks: manifest, service worker, icons and the HTML/app.js wiring."""

import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def png_size(data: bytes):
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    assert data[12:16] == b"IHDR"
    width, height = struct.unpack(">II", data[16:24])
    return width, height


# ------------------------------------------------------------------ manifest


def test_manifest_is_served_as_webmanifest_json(client):
    res = client.get("/manifest.webmanifest")
    assert res.status_code == 200
    assert res.mimetype == "application/manifest+json"
    assert "no-cache" in res.headers.get("Cache-Control", "")

    body = json.loads(res.get_data(as_text=True))
    assert body["name"] == "HostPrice Radar"
    assert body["short_name"] == "HostPrice"
    assert body["start_url"] == "/"
    assert body["display"] == "standalone"
    assert body["background_color"].startswith("#")
    assert body["theme_color"].startswith("#")
    assert body["scope"] == "/"

    icons = {i["sizes"]: i for i in body["icons"]}
    assert "192x192" in icons and "512x512" in icons
    assert icons["192x192"]["src"] == "/icon-192.png"
    assert icons["512x512"]["src"] == "/icon-512.png"
    for icon in icons.values():
        assert icon["type"] == "image/png"
    # every icon the manifest advertises must actually be reachable
    for icon in body["icons"]:
        assert client.get(icon["src"]).status_code == 200


def test_manifest_file_lives_under_static():
    path = ROOT / "static" / "manifest.webmanifest"
    assert path.is_file()
    assert json.loads(path.read_text(encoding="utf-8"))["name"] == "HostPrice Radar"


# -------------------------------------------------------------- service worker


def test_service_worker_is_served_from_root_with_no_cache(client):
    res = client.get("/sw.js")
    assert res.status_code == 200
    assert "javascript" in res.mimetype
    assert "no-cache" in res.headers.get("Cache-Control", "")
    assert res.headers.get("Service-Worker-Allowed") == "/"

    body = res.get_data(as_text=True)
    assert (ROOT / "sw.js").read_text(encoding="utf-8") == body
    assert "CACHE_VERSION" in body and "hostprice-shell-" in body
    # app shell precache list
    for asset in ("/manifest.webmanifest", "/icon-192.png", "/icon-512.png", "/static/style.css", "/static/app.js"):
        assert asset in body
    # live API must bypass the cache
    assert "startsWith('/api/')" in body
    assert "event.respondWith" in body


# --------------------------------------------------------------------- icons


def test_icon_routes_return_png_of_the_right_size(client):
    for path, size in (("/icon-192.png", 192), ("/icon-512.png", 512)):
        res = client.get(path)
        assert res.status_code == 200
        assert res.mimetype == "image/png"
        data = res.get_data()
        assert png_size(data) == (size, size)
        # the icon files also live under static/ (brief: static/ 아래에 아이콘 생성)
        assert (ROOT / "static" / f"icon-{size}.png").read_bytes() == data
        assert len(data) > 5_000


def test_icons_also_served_from_static(client):
    assert client.get("/static/icon-192.png").status_code == 200
    assert client.get("/static/icon-512.png").status_code == 200


# ------------------------------------------------------------- html / app.js


def test_index_html_wires_up_the_pwa():
    html = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
    assert '<link rel="manifest" href="/manifest.webmanifest">' in html
    assert '<meta name="theme-color" content="#101114">' in html
    assert '<link rel="apple-touch-icon" href="/icon-192.png">' in html
    assert '<meta name="apple-mobile-web-app-capable" content="yes">' in html
    assert '<meta name="mobile-web-app-capable" content="yes">' in html
    assert '<meta name="apple-mobile-web-app-title" content="HostPrice">' in html


def test_index_route_serves_pwa_head_tags(client):
    html = client.get("/").get_data(as_text=True)
    assert 'rel="manifest" href="/manifest.webmanifest"' in html
    assert 'name="theme-color"' in html
    assert 'rel="apple-touch-icon"' in html


def test_app_js_registers_the_service_worker(client):
    js = client.get("/static/app.js").get_data(as_text=True)
    assert "navigator.serviceWorker.register('/sw.js'" in js
    assert "registerServiceWorker();" in js
    # guard must tolerate environments without navigator (QuickJS harness)
    assert "typeof navigator !== 'object'" in js
