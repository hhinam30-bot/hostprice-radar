# HostPrice Radar

**Event-based pricing radar for short-term rental hosts.**

HostPrice Radar looks at the next 90 days of real holidays, sports fixtures and
public events in a city and tells a host which nights are worth pricing higher —
how much to raise the nightly rate, and what that adds up to in extra revenue.

This repository is the public web MVP (Flask + vanilla JS) built to test demand
with overseas hosts: an English-first page with a 한국어 toggle, a revenue
calculator with a saved checklist, live event data, and an early-access waitlist.

> HostPrice Radar is an independent tool. It is not affiliated with Airbnb or
> Booking.com. Surge recommendations are estimates from public event data — not
> a guarantee of bookings.

## What's live right now

| Source | What it adds | Key needed | Cache |
| --- | --- | --- | --- |
| [Nager.Date](https://date.nager.at/Api) `NextPublicHolidays/{CC}` | Real public holidays & long weekends (US, GB, FR, JP, KR) | No | 1 h |
| [ESPN public JSON](https://site.api.espn.com) | Real fixtures: NBA, NFL, NHL, MLB, college football/basketball (team schedules); Premier League, Ligue 1, J1 League (weekend scoreboards) | No | 1 h |
| [Come Alone open events feed](https://comealone.app/developers/) | Music, culture and festival listings from public open data (CC BY 4.0 — *Come Alone / Meet & Mint*) | No | 1 h |
| [Suumer open events API](https://suumer.com/api) | Optional US local listings (`HOSTPRICE_ENABLE_SUUMER=1`, off by default: slow + noisy) | No | 1 h |
| HostPrice Radar verified events | Editorially checked major events (CES 2027, SXSW 2027, Super Bowl LXI, Six Nations 2027, Tokyo Marathon 2027, …) — every row links to the organiser's page | — | in code |

Every event carries `"source": "live"` or `"source": "curated"` plus a
`provider` field, and the UI labels each card accordingly.

Each city payload is cached in memory for **1 hour** (`HOSTPRICE_CACHE_TTL=3600`).
Cached responses come back in ~1 ms; a cold London/Paris/Tokyo build takes ~2–3 s
because it sweeps ESPN weekend scoreboards in parallel.

### Supported cities

Austin · Miami · New York · Los Angeles · Las Vegas · London · Paris · Tokyo · Seoul · Busan

## API

| Method & path | Description |
| --- | --- |
| `GET /` | The web app (English default, EN \| 한국어 toggle) |
| `GET /api/cities` | Supported cities |
| `GET /api/events?city=miami` | 90-day event radar for a city (aliases like `nyc`, `Miami` work) |
| `POST /api/waitlist` | `{"email": "...", "city": "miami"}` → saves the early-access signup |
| `GET /api/waitlist/count` | Aggregate counts only (`count`, `by_city`) — no emails |
| `GET /api/admin/waitlist` | Full list; requires `X-Admin-Key` header (or `?key=`) matching `HOSTPRICE_ADMIN_KEY` |
| `GET /api/health` | `{"status": "ok", "version": ...}` |

`/api/events` returns:

```jsonc
{
  "city": {"id": "miami", "name": "Miami", "name_ko": "마이애미", "timezone": "America/New_York", ...},
  "window": {"from": "2026-12-25", "to": "2027-03-25", "days": 90},
  "data_status": "live",                        // live | curated
  "events": [
    {
      "id": "curated-miami-boat-show-2027",
      "cat": "expo",                            // music | sports | expo | holiday | culture | business
      "start": "2027-02-10", "end": "2027-02-14", "nights": 5, "surge": 140,
      "name": "Discover Boating Miami International Boat Show 2027", "name_ko": "…",
      "venue": "…", "venue_ko": "…", "why": "…", "why_ko": "…",
      "source": "curated", "provider": "curated", "url": "https://www.miamiboatshow.com/"
    }
  ],
  "summary": {"total": 30, "live": 24, "curated": 6, "by_cat": {"…": 1}, "top_event_id": "…"},
  "sources": [{"id": "nager", "status": "ok", "count": 4, "ms": 57, "live": true}, …],
  "cache": {"hit": true, "age_seconds": 12.3, "ttl": 3600}
}
```

`surge` is the recommended % uplift over the host's base nightly rate. Events on
the same night stack (+5 per other notable event, capped at +15). Live listings
below 35% or flagged as recurring/noise (bingo, karaoke, weekly series, …) are dropped.

## Local development

```bash
cd hostprice-radar
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q           # 53 tests, no network needed
python app.py                 # http://127.0.0.1:5000
```

Tests cover the API, waitlist, caching, provider parsers (with recorded real API
responses in `tests/fixtures/`), stacking/dedupe logic, and the frontend JS
(compiled and executed against a small DOM shim with QuickJS — no browser needed).

## Deploy on Render (free tier)

The repo ships a [`render.yaml`](render.yaml), so the quickest route is:

1. Sign in at <https://dashboard.render.com> with GitHub.
2. **New → Blueprint** → pick `hhinam30-bot/hostprice-radar` → Apply (uses `render.yaml`).
   Or **New → Web Service** → pick the repo, then:
   - Runtime: Python 3.12
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn app:app --workers 1 --threads 8 --timeout 60`
   - Instance type: **Free**
3. Wait for the first deploy (~2 min) and open `https://hostprice-radar.onrender.com`.

Notes for the free tier:

- The service sleeps after 15 minutes idle; the first request afterwards takes
  ~30–50 s to wake, then the event cache warms on first use.
- The filesystem is ephemeral: `data/waitlist.json` survives restarts/requests but
  not a redeploy. Export the waitlist before redeploying:
  `curl -H "X-Admin-Key: $HOSTPRICE_ADMIN_KEY" https://<app>.onrender.com/api/admin/waitlist`.
  Set `HOSTPRICE_ADMIN_KEY` in Render → Environment to enable that endpoint.
- Keep **1 worker** (threads are fine) so the in-memory 1-hour cache is shared.

## Install as an app (PWA)

HostPrice Radar ships as a Progressive Web App so it can live on a phone's home
screen like a native app:

- `GET /manifest.webmanifest` — name, standalone display, theme `#101114`, 192/512 icons
- `GET /sw.js` — service worker (`Cache-Control: no-cache`) that precaches the app shell
  (`/`, manifest, icons, `style.css`, `app.js`) for instant opens while Render wakes up
- `GET /icon-192.png`, `GET /icon-512.png` — generated by `work/hostprice_icon_gen.py` (Pillow)
- **Live data is never cached**: every `/api/*` request bypasses the service worker,
  so events and recommendations are always fresh.

On Android Chrome: open the site → menu → **Install app** (or **Add to Home screen**).
On iPhone Safari: Share → **Add to Home Screen**.

When you change `static/app.js`, `static/style.css` or `templates/index.html`, bump
`CACHE_VERSION` in `sw.js` (e.g. `hostprice-shell-v2`) so installed apps pick up the
new shell on the next open.

## Project layout

```
app.py                       Flask routes (pages, events API, waitlist, admin)
hostprice/
  cities.py                  Supported cities + source wiring per city
  service.py                 Provider orchestration, dedupe, stacking, caps, 1h cache
  providers/
    nager.py                 Public holidays
    espn.py                  Team schedules + soccer weekend scoreboards
    comealone.py             Open listings feed (music / culture)
    suumer.py                Optional US local listings
    curated.py               Verified major events (each with an organiser link)
    _listing.py              Shared noise filter, grouping, demand scoring
  waitlist.py                JSON-file waitlist storage (no IPs, no user agents)
templates/index.html         Single-page app shell
static/app.js, style.css     Frontend (EN default + 한국어 toggle)
static/manifest.webmanifest  PWA manifest; static/icon-192.png, icon-512.png app icons
sw.js                        Service worker (app shell cache, /api/* always network)
tests/                       pytest suite (fixtures = recorded real API responses)
render.yaml, Procfile        Render free-tier deploy config
```

## Attribution & data notes

- Public holidays: [Nager.Date](https://date.nager.at) (free public API).
- Sports: ESPN public JSON endpoints (schedules/scoreboards shown for informational use).
- Community events: [Come Alone](https://comealone.app) open feed — summaries CC BY 4.0
  “Come Alone / Meet & Mint”; each event keeps its own attribution/licence fields in the feed.
- Suumer listings: please cite each event's Suumer page (the UI links to it).
- Verified events: dates checked against the organiser or an official listing; links in `url`.

Surge percentages are heuristics (league/category base + weekend, postseason,
long-weekend and stacking bonuses). Tune them in `providers/espn.py`,
`providers/_listing.py` and `curated.py`.
