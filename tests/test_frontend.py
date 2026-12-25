"""Frontend checks: JS syntax, DOM ids, and an end-to-end render run under QuickJS.

There is no browser in CI, so app.js is executed against a tiny DOM shim with
recorded API payloads (built by the real service layer from fixtures).
"""

import json
import re
from pathlib import Path

import quickjs

from hostprice import service

ROOT = Path(__file__).resolve().parent.parent
APP_JS = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
INDEX_HTML = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")

HARNESS_HEAD = r"""
var __store = {};
var localStorage = {
  getItem: function (k) { return Object.prototype.hasOwnProperty.call(__store, k) ? __store[k] : null; },
  setItem: function (k, v) { __store[k] = String(v); },
  removeItem: function (k) { delete __store[k]; },
  key: function (i) { var ks = Object.keys(__store); return i < ks.length ? ks[i] : null; },
  get length() { return Object.keys(__store).length; }
};
function ClassList() { this.set = {}; }
ClassList.prototype.add = function (c) { this.set[c] = true; };
ClassList.prototype.remove = function (c) { delete this.set[c]; };
ClassList.prototype.contains = function (c) { return !!this.set[c]; };
ClassList.prototype.toggle = function (c, force) {
  var has = !!this.set[c];
  if (force === undefined) { if (has) { delete this.set[c]; return false; } this.set[c] = true; return true; }
  if (force) { this.set[c] = true; return true; }
  delete this.set[c]; return false;
};
function Elem(id) {
  this.id = id; this._text = ''; this._html = ''; this.attrs = {}; this.dataset = {};
  this.classList = new ClassList();
  this.style = { props: {}, setProperty: function (k, v) { this.props[k] = v; } };
  this.handlers = {}; this.hidden = false; this.disabled = false; this.value = ''; this.placeholder = '';
}
Object.defineProperty(Elem.prototype, 'textContent', { get: function () { return this._text; }, set: function (v) { this._text = String(v); } });
Object.defineProperty(Elem.prototype, 'innerHTML', { get: function () { return this._html; }, set: function (v) { this._html = String(v); } });
Elem.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
Elem.prototype.getAttribute = function (k) { return this.attrs[k]; };
Elem.prototype.addEventListener = function (ev, fn) { (this.handlers[ev] = this.handlers[ev] || []).push(fn); };
Elem.prototype.dispatch = function (ev, evt) { (this.handlers[ev] || []).forEach(function (fn) { fn(evt || {}); }); };
Elem.prototype.focus = function () {};
Elem.prototype.closest = function () { return null; };
Elem.prototype.scrollIntoView = function () {};

var __els = {};
var __langBtns = [new Elem('lang-en'), new Elem('lang-ko')];
__langBtns[0].dataset.lang = 'en';
__langBtns[1].dataset.lang = 'ko';

var __requests = [];
function Response(data, ok) { this.ok = ok !== false; this.status = ok === false ? 400 : 200; this._data = data; }
Response.prototype.json = function () { return Promise.resolve(this._data); };
function fetch(path, options) {
  __requests.push({ path: path, method: (options && options.method) || 'GET', body: options && options.body ? options.body : null });
  if (path.indexOf('/api/cities') === 0) return Promise.resolve(new Response(__PAYLOADS__.cities));
  if (path.indexOf('/api/events') === 0) {
    var m = /city=([^&]+)/.exec(path); var cid = decodeURIComponent(m ? m[1] : '');
    return Promise.resolve(new Response(__PAYLOADS__.events[cid] || {}));
  }
  if (path === '/api/waitlist') return Promise.resolve(new Response(__PAYLOADS__.waitlist_response));
  if (path === '/api/waitlist/count') return Promise.resolve(new Response(__PAYLOADS__.waitlist_count));
  return Promise.resolve(new Response({}));
}
var document = {
  readyState: 'complete',
  documentElement: { lang: 'en' },
  body: new Elem('body'),
  getElementById: function (id) { if (!__els[id]) __els[id] = new Elem(id); return __els[id]; },
  querySelectorAll: function (sel) { if (sel === '.lang-btn') return __langBtns; return []; },
  addEventListener: function () {}
};
var window = { localStorage: localStorage };
var __rafNow = 0;
function requestAnimationFrame(cb) { __rafNow += 600; cb(__rafNow); return 1; }
function cancelAnimationFrame() {}
function setTimeout(fn) { fn(); return 1; }
function clearTimeout() {}
"""


def drain(ctx, rounds=40):
    for _ in range(rounds):
        try:
            ran = ctx.execute_pending_job()
        except Exception:
            break
        if not ran:
            break


def build_payloads(sources):
    miami = service.build_city_payload("miami")
    london = service.build_city_payload("london")
    cities = {"cities": service.list_cities(), "count": len(service.list_cities())}
    return {
        "cities": cities,
        "events": {"miami": miami, "london": london},
        "waitlist_response": {"ok": True, "duplicate": False, "city": "miami", "count": 7,
                              "message": "You're in! We'll email you when your 14-day free trial opens."},
        "waitlist_count": {"count": 7, "by_city": {"miami": 7}, "last_signup_at": "2026-12-25T12:00:00+00:00"},
    }


def make_context(sources):
    ctx = quickjs.Context()
    payloads = build_payloads(sources)
    script = (
        HARNESS_HEAD
        + "\nvar __PAYLOADS__ = " + json.dumps(payloads, ensure_ascii=False) + ";\n"
        + APP_JS
        + "\n"
    )
    ctx.eval("new Function(" + json.dumps(script) + ");")  # syntax check only
    ctx.eval(script)
    drain(ctx)
    return ctx


# --------------------------------------------------------------------- syntax


def test_app_js_compiles_and_has_no_leftover_placeholder():
    ctx = quickjs.Context()
    ctx.eval("new Function(" + json.dumps(APP_JS) + ")")
    assert "undefined" not in APP_JS
    assert "'use strict'" in APP_JS


def test_every_element_id_used_by_js_exists_in_html():
    ids_in_html = set(re.findall(r'id="([^"]+)"', INDEX_HTML))
    m = re.search(r"\['brand-name'.*?\]\s*\.forEach", APP_JS, re.S)
    assert m, "cacheEls id list not found in app.js"
    listed = re.findall(r"'([\w-]+)'", m.group(0))
    assert len(listed) >= 45, len(listed)
    missing = [i for i in listed if i not in ids_in_html]
    assert not missing, f"app.js references ids that do not exist in index.html: {missing}"
    assert 'data-lang="en" aria-pressed="true"' in INDEX_HTML
    assert 'data-lang="ko" aria-pressed="false"' in INDEX_HTML
    assert 'id="waitlist-form"' in INDEX_HTML and 'id="event-list"' in INDEX_HTML


# ------------------------------------------------------------------ rendering


def test_initial_render_is_english_and_shows_miami_events(sources):
    ctx = make_context(sources)
    assert ctx.eval("document.documentElement.lang") == "en"
    assert ctx.eval("__langBtns[0].getAttribute('aria-pressed')") == "true"
    assert ctx.eval("__langBtns[1].getAttribute('aria-pressed')") == "false"
    assert ctx.eval("localStorage.getItem('hpr.lang')") is None  # English default, nothing saved yet

    title = ctx.eval("__els['feed-title'].textContent")
    assert title.startswith("Miami:") and "worth pricing higher" in title
    html = ctx.eval("__els['event-list'].innerHTML")
    assert "Charlotte Hornets at Miami Heat" in html
    assert "LIVE · ESPN" in html
    assert "VERIFIED" in html
    assert "Discover Boating Miami International Boat Show 2027" in html
    assert "undefined" not in html and "NaN" not in html
    assert "New Year" in html

    assert ctx.eval("__els['hero-amount'].textContent") == "$0"
    miami_events = json.loads(ctx.eval("JSON.stringify(__PAYLOADS__.events.miami.events)"))
    assert ctx.eval("__els['stat1-value'].textContent") == "0 / " + str(len(miami_events))
    assert ctx.eval("__els['stat2-value'].textContent").startswith("$")
    assert ctx.eval("__els['city-grid'].innerHTML").count('class="city"') == 10
    assert ctx.eval("__els['waitlist-count'].textContent").startswith("7 ")

    # after the cities response, the waitlist city select is populated and synced
    assert ctx.eval("__els['waitlist-city'].value") == "miami"
    assert ctx.eval("(__els['waitlist-city'].innerHTML.match(/<option/g) || []).length") == 10
    # source chips show each provider
    chips = ctx.eval("__els['source-row'].innerHTML")
    assert "Nager.Date public holidays" in chips and "ESPN public schedules" in chips
    assert "HostPrice Radar verified" in chips


def test_language_toggle_switches_to_korean(sources):
    ctx = make_context(sources)
    ctx.eval("__langBtns[1].handlers.click[0]()")
    drain(ctx)
    assert ctx.eval("document.documentElement.lang") == "ko"
    assert ctx.eval("localStorage.getItem('hpr.lang')") == "ko"
    title = ctx.eval("__els['feed-title'].textContent")
    assert title.startswith("마이애미") and "비싸게 팔 수 있는 밤" in title
    html = ctx.eval("__els['event-list'].innerHTML")
    assert "마이애미 국제 보트쇼 2027" in html
    assert "실시간" in html and "검증" in html
    assert ctx.eval("__els['hero-label'].textContent") == "확보한 추가 수익"
    assert ctx.eval("__els['base-label'].textContent") == "내 숙소 기본 1박 요금"
    # toggle back
    ctx.eval("__langBtns[0].handlers.click[0]()")
    drain(ctx)
    assert ctx.eval("document.documentElement.lang") == "en"


def test_checking_an_event_updates_hero_and_persists(sources):
    ctx = make_context(sources)
    payload = json.loads(ctx.eval("JSON.stringify(__PAYLOADS__.events.miami)"))
    boat = next(e for e in payload["events"] if "Boat Show" in e["name"])
    rate = round(140 * (1 + boat["surge"] / 100))
    expected_total = (rate - 140) * boat["nights"] * 1

    ctx.eval(
        "(function(){"
        " var input = { classList: new ClassList(), checked: true }; input.classList.add('ev-input');"
        " var card = { dataset: { id: " + json.dumps(boat["id"]) + " }, classList: new ClassList() };"
        " input.closest = function(){ return card; };"
        " __els['event-list'].handlers.change[0]({ target: input });"
        "})()"
    )
    drain(ctx)
    assert ctx.eval("__els['hero-amount'].textContent") == "$" + format(expected_total, ",")
    assert ctx.eval("localStorage.getItem('hpr.check.miami." + boat["id"] + "')") == "1"
    assert ctx.eval("__els['stat1-value'].textContent").startswith("1 / ")


def test_switching_city_loads_london_events(sources):
    ctx = make_context(sources)
    ctx.eval("__els['city-grid'].handlers.click[0]({ target: { closest: function(){ return { dataset: { city: 'london' } }; } } })")
    drain(ctx)
    title = ctx.eval("__els['feed-title'].textContent")
    assert title.startswith("London:")
    html = ctx.eval("__els['event-list'].innerHTML")
    assert "Sunderland at Chelsea" in html
    assert "Ballet Nights" in html
    assert "Bett UK 2027" in html
    reqs = json.loads(ctx.eval("JSON.stringify(__requests.map(function(r){ return r.path; }))"))
    assert "/api/events?city=london" in reqs


def test_city_search_filters_the_grid(sources):
    ctx = make_context(sources)
    ctx.eval("__els['city-search'].value = 'tok'; __els['city-search'].handlers.input[0]();")
    html = ctx.eval("__els['city-grid'].innerHTML")
    assert "Tokyo" in html and "Miami" not in html and "London" not in html
    ctx.eval("__els['city-search'].value = 'zzzz'; __els['city-search'].handlers.input[0]();")
    assert "No city matches" in ctx.eval("__els['city-grid'].innerHTML")


def test_waitlist_form_posts_and_shows_confirmation(sources):
    ctx = make_context(sources)
    ctx.eval("__els['waitlist-email'].value = 'host@example.com'; __els['waitlist-city'].value = 'miami';")
    ctx.eval("__els['waitlist-form'].handlers.submit[0]({ preventDefault: function(){} })")
    drain(ctx)
    assert ctx.eval("__els['waitlist-note'].textContent").startswith("You’re in!")
    assert "ok" in ctx.eval("__els['waitlist-note'].className")
    assert ctx.eval("__els['waitlist-email'].value") == ""
    body = json.loads(json.loads(ctx.eval("JSON.stringify(__requests.filter(function(r){ return r.path === '/api/waitlist'; })[0].body)")))
    assert body == {"email": "host@example.com", "city": "miami"}
    # count refreshed after signup
    assert ctx.eval("__els['waitlist-count'].textContent").startswith("7 ")


def test_base_rate_and_rooms_recompute_the_feed(sources):
    ctx = make_context(sources)
    ctx.eval("__els['base-range'].value = '200'; __els['base-range'].handlers.input[0]()")
    drain(ctx)
    assert ctx.eval("localStorage.getItem('hpr.base')") == "200"
    assert str(ctx.eval("__els['base-input'].value")) == "200"
    assert "$200" in ctx.eval("__els['event-list'].innerHTML")
    rooms_before = ctx.eval("__els['rooms-val'].textContent")
    ctx.eval("__els['rooms-plus'].handlers.click[0]()")
    drain(ctx)
    assert rooms_before == "1" and ctx.eval("__els['rooms-val'].textContent") == "2"
    assert ctx.eval("localStorage.getItem('hpr.rooms')") == "2"
