(function () {
  'use strict';

  var RATE = 1450;
  var SUB_PRICE = 19;
  var BASE_MIN = 40, BASE_MAX = 600, ROOMS_MIN = 1, ROOMS_MAX = 10;
  var MONTHS_EN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var MONTHS_EN_FULL = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  var PROVIDER_LABEL = { nager: 'Nager.Date', espn: 'ESPN', comealone: 'Come Alone', suumer: 'Suumer', curated: 'Verified' };

  var I18N = {
    en: {
      htmlLang: 'en',
      brandName: 'HostPrice Radar',
      brandSub: 'Event-based pricing radar for short-term rental hosts',
      hint: '',
      signupEyebrow: 'Early access · 14-day free trial',
      signupTitle: 'Know which nights your city is worth more.',
      signupSub: 'Live holidays, sports fixtures and events for the next 90 days — turned into a nightly-rate recommendation for your listing.',
      emailLabel: 'Email',
      emailPlaceholder: 'you@example.com',
      cityFieldLabel: 'Your city',
      waitlistSubmit: 'Start 14-day free trial',
      waitlistOk: 'You’re in! We’ll email you when your 14-day free trial opens.',
      waitlistDup: 'You’re already on the list for this city — we’ll be in touch soon.',
      waitlistSubmitting: 'Sending…',
      waitlistErrEmail: 'That email address doesn’t look right — please check it.',
      waitlistErrCity: 'Please pick a supported city.',
      waitlistErrGeneric: 'Something went wrong — please try again in a moment.',
      waitlistCount: function (n) { return n > 0 ? n + (n === 1 ? ' host is' : ' hosts are') + ' already on the early-access list.' : ''; },
      heroLabel: 'Extra revenue locked in',
      heroHint: 'Tick an event card once you’ve raised the price — the total rolls up instantly.',
      stat1: 'Events marked',
      stat2: 'Still on the table',
      stat3: 'vs $19 plan',
      times: function (s) { return s + '×'; },
      cityLabel: 'City',
      citySearch: 'Search cities',
      noCityMatch: 'No city matches that search yet.',
      baseLabel: 'My base nightly rate',
      rangeHint: 'Move the slider — every recommendation updates instantly.',
      roomsLabel: 'Rooms',
      roomsHelp: 'Rooms or units you price the same way',
      roomsVal: function (n) { return String(n); },
      minusAria: 'Decrease rooms',
      plusAria: 'Increase rooms',
      feedTitle: function (city, n) { return city + ': ' + n + (n === 1 ? ' night' : ' nights') + ' worth pricing higher in the next 90 days'; },
      feedSub: 'Surge % is the recommended uplift over your base rate. Live sources refresh hourly; verified events are checked against organiser pages.',
      monthLabel: function (y, m) { return MONTHS_EN_FULL[m - 1] + ' ' + y; },
      cats: { music: 'Music & festival', sports: 'Sports', expo: 'Expo & conference', holiday: 'Holiday', culture: 'Culture & arts', business: 'Business travel' },
      nights: function (n) { return n + (n === 1 ? ' night' : ' nights'); },
      perNight: '/night',
      extraMeta: function (n, r) { return n + (n === 1 ? ' night' : ' nights') + ' · ' + r + (r === 1 ? ' room' : ' rooms') + ' · extra revenue'; },
      checkLabel: 'Price updated on Airbnb',
      ddayToday: 'D-DAY',
      ddayNow: 'Now',
      ddayPast: 'Ended',
      liveBadge: 'LIVE',
      curatedBadge: 'VERIFIED',
      details: 'Official page',
      statusLive: 'Live data',
      statusCurated: 'Verified events',
      statusMixed: 'Live + verified',
      updated: function (s) { return 'updated ' + s; },
      windowLabel: function (a, b) { return 'Next 90 days · ' + a + ' – ' + b; },
      loadingCity: function (c) { return 'Loading live events for ' + c + '…'; },
      loadError: 'Could not load events. Check your connection and try again.',
      retry: 'Try again',
      emptyCity: 'No events found for this city in the next 90 days yet. Try another city.',
      sourceLabel: function (name, count) { return name + ' · ' + count; },
      curatedSource: 'HostPrice Radar verified',
      sourceSkipped: 'not connected',
      sourceEmpty: '0 in window',
      sourceError: 'unavailable this hour',
      planTitle: 'HostPrice Radar · $19/mo',
      demoChip: 'Early access',
      planHeadline: 'One good night pays for the plan.',
      planBody: function (r, base, name, perNight, mult) {
        return 'At your settings (' + r + (r === 1 ? ' room' : ' rooms') + ' · ' + base + '), one night of ' + name + ' adds ' + perNight + ' — ' + mult + ' the $19 monthly plan.';
      },
      planBtn: 'Start 14-day free trial',
      planNote: 'No card needed during the 14-day trial · cancel anytime',
      footNote: 'HostPrice Radar is an independent tool and is not affiliated with Airbnb or Booking.com. Surge recommendations are estimates from public event data — not guarantees of bookings.',
      sourcesNote: 'Live data: Nager.Date public holidays, ESPN public schedules, Come Alone open events (CC BY 4.0). Verified events link to the organiser.',
      waitlistNoEvents: 'Pick a city to see events first.'
    },
    ko: {
      htmlLang: 'ko',
      brandName: 'HostPrice Radar',
      brandSub: '에어비앤비·단기숙소 호스트용 이벤트·요금 레이더',
      hint: '해외 호스트에게는 영어(EN)가 기본으로 보여요. 지금은 한국어로 보고 있어요.',
      signupEyebrow: '얼리 액세스 · 14일 무료 체험',
      signupTitle: '내 동네의 어떤 밤이 더 비싼지 미리 알아보세요.',
      signupSub: '앞으로 90일간의 공휴일·스포츠 경기·행사를 실제 데이터로 모아, 내 숙소 1박 요금 인상안으로 바꿔 드려요.',
      emailLabel: '이메일',
      emailPlaceholder: 'you@example.com',
      cityFieldLabel: '도시',
      waitlistSubmit: '14일 무료 체험 신청',
      waitlistOk: '신청이 완료됐어요! 무료 체험이 열리면 이메일로 알려 드릴게요.',
      waitlistDup: '이 도시는 이미 신청하셨어요 — 곧 안내드릴게요.',
      waitlistSubmitting: '보내는 중…',
      waitlistErrEmail: '이메일 주소가 올바르지 않아요. 다시 확인해 주세요.',
      waitlistErrCity: '지원하는 도시 중에서 선택해 주세요.',
      waitlistErrGeneric: '잠시 문제가 생겼어요. 조금 뒤에 다시 시도해 주세요.',
      waitlistCount: function (n) { return n > 0 ? '이미 ' + n + '명이 얼리 액세스를 신청했어요.' : ''; },
      heroLabel: '확보한 추가 수익',
      heroHint: '요금을 올린 이벤트 카드를 체크하면 이 숫자에 바로 더해져요.',
      stat1: '체크한 이벤트',
      stat2: '남은 기회',
      stat3: '구독료 대비',
      times: function (s) { return s + '배'; },
      cityLabel: '도시',
      citySearch: '도시 검색',
      noCityMatch: '검색과 맞는 도시가 아직 없어요.',
      baseLabel: '내 숙소 기본 1박 요금',
      rangeHint: '슬라이더를 움직이면 추천 요금과 예상 수익이 바로 바뀌어요.',
      roomsLabel: '방 개수',
      roomsHelp: '같은 요금으로 운영하는 방·유닛 수',
      roomsVal: function (n) { return n + '개'; },
      minusAria: '방 개수 줄이기',
      plusAria: '방 개수 늘리기',
      feedTitle: function (city, n) { return city + ', 다음 90일 비싸게 팔 수 있는 밤 ' + n + '개'; },
      feedSub: '인상률(%)은 기본 요금에 얹기를 권하는 비율이에요. 실시간 소스는 매시간 갱신되고, 검증 행사는 주최 측 페이지에서 확인한 일정이에요.',
      monthLabel: function (y, m) { return y + '년 ' + m + '월'; },
      cats: { music: '음악·페스티벌', sports: '스포츠', expo: '전시·컨퍼런스', holiday: '연휴·시즌', culture: '문화·축제', business: '비즈니스 출장' },
      nights: function (n) { return n + '박'; },
      perNight: '/박',
      extraMeta: function (n, r) { return n + '박 · 방 ' + r + '개 기준 추가 수익'; },
      checkLabel: '에어비앤비 요금 반영 완료',
      ddayToday: 'D-DAY',
      ddayNow: '진행 중',
      ddayPast: '종료',
      liveBadge: '실시간',
      curatedBadge: '검증',
      details: '공식 페이지',
      statusLive: '실시간 데이터',
      statusCurated: '검증 행사',
      statusMixed: '실시간 + 검증',
      updated: function (s) { return s + ' 갱신'; },
      windowLabel: function (a, b) { return '다음 90일 · ' + a + ' – ' + b; },
      loadingCity: function (c) { return c + '의 실시간 행사를 불러오는 중…'; },
      loadError: '행사를 불러오지 못했어요. 연결을 확인하고 다시 시도해 주세요.',
      retry: '다시 시도',
      emptyCity: '이 도시는 앞으로 90일 안에 표시할 행사가 아직 없어요. 다른 도시를 골라 보세요.',
      sourceLabel: function (name, count) { return name + ' · ' + count + '건'; },
      curatedSource: '호스트프라이스 검증 행사',
      sourceSkipped: '연결 없음',
      sourceEmpty: '기간 내 0건',
      sourceError: '이번 시간에는 불러오지 못함',
      planTitle: 'HostPrice Radar · 월 $19',
      demoChip: '얼리 액세스',
      planHeadline: '하룻밤만 제대로 올려도 구독료 본전!',
      planBody: function (r, base, name, perNight, mult) {
        return '지금 설정(방 ' + r + '개 · ' + base + ')이면 ‘' + name + '’ 하룻밤만 올려도 +' + perNight + ' — 월 구독료 $19의 ' + mult + '예요.';
      },
      planBtn: '14일 무료 체험 신청',
      planNote: '체험 기간에는 카드 등록이 필요 없어요 · 언제든 해지',
      footNote: 'HostPrice Radar는 에어비앤비·부킹닷컴과 무관한 독립 도구예요. 인상률 추천은 공개 행사 데이터에서 계산한 참고값이지 예약을 보장하지 않아요.',
      sourcesNote: '실시간 데이터: Nager.Date 공휴일, ESPN 공개 일정, Come Alone 공개 행사(CC BY 4.0). 검증 행사는 주최 측 페이지로 연결돼요.',
      waitlistNoEvents: '먼저 도시를 골라 행사를 확인해 보세요.'
    }
  };

  var state = {
    lang: 'en',
    city: 'miami',
    base: 140,
    rooms: 1,
    cities: [],
    data: {},
    loadingCity: null,
    error: null,
    waitlistCount: 0,
    search: ''
  };

  var el = {};

  function $(id) { return document.getElementById(id); }
  function safeGet(k) { try { return window.localStorage.getItem(k); } catch (e) { return null; } }
  function safeSet(k, v) { try { window.localStorage.setItem(k, v); } catch (e) {} }
  function safeRemove(k) { try { window.localStorage.removeItem(k); } catch (e) {} }
  function clampNum(v, lo, hi) { return Math.min(hi, Math.max(lo, v)); }
  function parseDate(s) { var p = String(s).split('-'); return new Date(Number(p[0]), Number(p[1]) - 1, Number(p[2])); }
  function comma(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function fmtUSD(n) { return '$' + comma(n); }
  function fmtKRW(usd) {
    var krw = usd * RATE;
    if (krw < 10000) return '≈ ₩' + comma(krw);
    return '≈ ' + comma(krw / 10000) + '만 원';
  }
  function multStr(x) {
    if (x >= 10) return String(Math.round(x));
    var r = Math.round(x * 10) / 10;
    return (r % 1 === 0) ? String(r) : r.toFixed(1);
  }
  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function checkKey(cityId, evId) { return 'hpr.check.' + cityId + '.' + evId; }

  function t() { return I18N[state.lang]; }
  function cityById(id) {
    for (var i = 0; i < state.cities.length; i++) if (state.cities[i].id === id) return state.cities[i];
    return null;
  }
  function cityName(c) { return state.lang === 'ko' ? (c.name_ko || c.name) : c.name; }
  function currentPayload() { return state.data[state.city] || null; }
  function currentEvents() { var p = currentPayload(); return p ? p.events : []; }

  function computeEvent(ev, base, rooms) {
    var rate = Math.round(base * (1 + ev.surge / 100));
    var perNight = rate - base;
    var total = perNight * ev.nights * rooms;
    return { rate: rate, perNight: perNight, total: total };
  }
  function topEvent() {
    var evs = currentEvents();
    if (!evs.length) return null;
    var best = evs[0];
    for (var i = 1; i < evs.length; i++) if (evs[i].surge > best.surge) best = evs[i];
    return best;
  }
  function evName(ev) { return state.lang === 'ko' ? (ev.name_ko || ev.name) : ev.name; }
  function evVenue(ev) { return state.lang === 'ko' ? (ev.venue_ko || ev.venue) : ev.venue; }
  function evWhy(ev) { return state.lang === 'ko' ? (ev.why_ko || ev.why) : ev.why; }

  function dateLabel(ev, lang) {
    var s = parseDate(ev.start), e = parseDate(ev.end);
    var sm = s.getMonth() + 1, sd = s.getDate(), em = e.getMonth() + 1, ed = e.getDate();
    if (lang === 'ko') {
      if (sm === em && sd === ed) return sm + '월 ' + sd + '일';
      if (sm === em) return sm + '월 ' + sd + '–' + ed + '일';
      return sm + '월 ' + sd + '일–' + em + '월 ' + ed + '일';
    }
    var smn = MONTHS_EN[s.getMonth()], emn = MONTHS_EN[e.getMonth()];
    if (smn === emn && sd === ed) return smn + ' ' + sd;
    if (smn === emn) return smn + ' ' + sd + '–' + ed;
    return smn + ' ' + sd + ' – ' + emn + ' ' + ed;
  }

  function todayFor(cityId) {
    var p = state.data[cityId];
    if (p && p.window && p.window.from) return parseDate(p.window.from);
    var d = new Date(); d.setHours(0, 0, 0, 0); return d;
  }

  function countdown(ev, today) {
    var tt = t();
    var s = parseDate(ev.start), e = parseDate(ev.end);
    var diffStart = Math.round((s - today) / 86400000);
    var diffEnd = Math.round((today - e) / 86400000);
    if (diffEnd > 0) return { label: tt.ddayPast, cls: 'past' };
    if (diffStart < 0) return { label: tt.ddayNow, cls: 'now' };
    if (diffStart === 0) return { label: tt.ddayToday, cls: 'now' };
    return { label: 'D-' + diffStart, cls: diffStart <= 7 ? 'soon' : '' };
  }

  function formatUpdated(iso) {
    try {
      var d = new Date(iso);
      var lang = state.lang === 'ko' ? 'ko-KR' : 'en-US';
      return d.toLocaleString(lang, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
    } catch (e) { return iso || ''; }
  }

  function api(path, options) {
    return fetch(path, options).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        if (!res.ok) {
          var err = new Error((data && (data.message || data.error)) || ('HTTP ' + res.status));
          err.data = data;
          throw err;
        }
        return data;
      });
    });
  }

  /* ------------------------------------------------------------- rendering */

  function renderStatic() {
    var tt = t();
    document.documentElement.lang = tt.htmlLang;
    el['brand-sub'].textContent = tt.brandSub;
    el.hint.textContent = tt.hint;
    el.hint.classList.toggle('hidden', !tt.hint);
    langBtns.forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.lang === state.lang)); });

    el['signup-eyebrow'].textContent = tt.signupEyebrow;
    el['signup-title'].textContent = tt.signupTitle;
    el['signup-sub'].textContent = tt.signupSub;
    el['waitlist-email-label'].textContent = tt.emailLabel;
    el['waitlist-email'].placeholder = tt.emailPlaceholder;
    el['waitlist-city-label'].textContent = tt.cityFieldLabel;
    el['waitlist-submit'].textContent = tt.waitlistSubmit;

    el['hero-label'].textContent = tt.heroLabel;
    el['hero-hint'].textContent = tt.heroHint;
    el['stat1-label'].textContent = tt.stat1;
    el['stat2-label'].textContent = tt.stat2;
    el['stat3-label'].textContent = tt.stat3;

    el['city-label'].textContent = tt.cityLabel;
    el['city-search'].placeholder = tt.citySearch;
    el['city-search'].setAttribute('aria-label', tt.citySearch);
    el['base-label'].textContent = tt.baseLabel;
    el['range-hint'].textContent = tt.rangeHint;
    el['rooms-label'].textContent = tt.roomsLabel;
    el['rooms-help'].textContent = tt.roomsHelp;
    el['rooms-minus'].setAttribute('aria-label', tt.minusAria);
    el['rooms-plus'].setAttribute('aria-label', tt.plusAria);
    el['range-min'].textContent = fmtUSD(BASE_MIN);
    el['range-max'].textContent = fmtUSD(BASE_MAX);
    el['base-range'].setAttribute('aria-label', tt.baseLabel);
    el['foot-note'].textContent = tt.footNote;
    el['foot-links'].innerHTML = '<span>' + esc(tt.sourcesNote) + '</span>';
    el['source-row'].setAttribute('aria-label', tt.sourcesNote);
    el['waitlist-count'].textContent = tt.waitlistCount(state.waitlistCount);
  }

  function renderCitySelect() {
    var tt = t();
    el['waitlist-city'].innerHTML = state.cities.map(function (c) {
      return '<option value="' + esc(c.id) + '">' + esc(cityName(c) + ' · ' + (state.lang === 'ko' ? c.region_ko : c.region)) + '</option>';
    }).join('');
    if (cityById(state.city)) el['waitlist-city'].value = state.city;
  }

  function renderCities() {
    var tt = t();
    var q = state.search.trim().toLowerCase();
    var list = state.cities.filter(function (c) {
      if (!q) return true;
      return (c.name + ' ' + c.name_ko + ' ' + c.region + ' ' + c.region_ko + ' ' + c.id).toLowerCase().indexOf(q) !== -1;
    });
    if (!list.length) {
      el['city-grid'].innerHTML = '<p class="city-empty">' + esc(tt.noCityMatch) + '</p>';
      return;
    }
    el['city-grid'].innerHTML = list.map(function (c) {
      var on = c.id === state.city;
      return '<button type="button" class="city" data-city="' + esc(c.id) + '" aria-pressed="' + on + '">' +
        '<span class="city-name">' + esc(cityName(c)) + '</span>' +
        '<span class="city-sub">' + esc(state.lang === 'ko' ? c.region_ko : c.region) + '</span>' +
        '</button>';
    }).join('');
  }

  function renderCityMeta() {
    var p = currentPayload();
    var tt = t();
    if (!p) { el['city-meta'].textContent = ''; return; }
    var from = dateLabel({ start: p.window.from, end: p.window.from }, state.lang);
    var to = dateLabel({ start: p.window.to, end: p.window.to }, state.lang);
    el['city-meta'].textContent = tt.windowLabel(from, to) + ' · ' + tt.updated(formatUpdated(p.generated_at));
  }

  function renderSources() {
    var p = currentPayload();
    if (!p) { el['source-row'].innerHTML = ''; return; }
    var tt = t();
    el['source-row'].innerHTML = (p.sources || []).map(function (s) {
      var cls = s.status === 'ok' ? 'ok' : (s.status === 'error' ? 'error' : 'empty');
      if (s.id === 'curated') cls += ' curated';
      var name = s.id === 'curated' ? tt.curatedSource : s.name;
      var detail = s.status === 'ok' ? tt.sourceLabel(name, s.count) :
        (s.status === 'error' ? name + ' · ' + tt.sourceError :
          (s.status === 'empty' ? name + ' · ' + tt.sourceEmpty : name + ' · ' + tt.sourceSkipped));
      return '<span class="source-chip ' + cls + '" title="' + esc(s.detail || '') + '"><span class="source-dot" aria-hidden="true"></span>' + esc(detail) + '</span>';
    }).join('');
  }

  function renderFeedStatus() {
    var p = currentPayload();
    var tt = t();
    if (!p) { el['feed-status'].textContent = ''; el['feed-sub'].textContent = ''; return; }
    var badge = p.data_status === 'live' ? tt.statusLive : (p.data_status === 'curated' ? tt.statusCurated : tt.statusMixed);
    el['feed-status'].innerHTML = '<strong>' + esc(badge) + '</strong> · ' + esc(tt.updated(formatUpdated(p.generated_at)));
    el['feed-sub'].textContent = tt.feedSub;
  }

  function sourceBadge(ev) {
    var tt = t();
    if (ev.source === 'live') {
      var label = tt.liveBadge + ' · ' + (PROVIDER_LABEL[ev.provider] || ev.provider);
      return '<span class="ev-src src-live" title="' + esc(tt.liveBadge + ' · ' + (PROVIDER_LABEL[ev.provider] || ev.provider)) + '">' + esc(label) + '</span>';
    }
    return '<span class="ev-src src-curated">' + esc(tt.curatedBadge) + '</span>';
  }

  function eventCardHTML(ev) {
    var tt = t();
    var c = computeEvent(ev, state.base, state.rooms);
    var checked = !!state.checks[checkKey(state.city, ev.id)];
    var dd = countdown(ev, todayFor(state.city));
    var name = evName(ev), venue = evVenue(ev), why = evWhy(ev);
    var link = ev.url ? '<a class="ev-link" href="' + esc(ev.url) + '" target="_blank" rel="noopener noreferrer nofollow"><svg class="glyph g14" aria-hidden="true"><use href="#glyph-external"></use></svg>' + esc(tt.details) + '</a>' : '';
    return '<label class="event' + (checked ? ' is-checked' : '') + '" data-id="' + esc(ev.id) + '">' +
      '<input class="ev-input" type="checkbox"' + (checked ? ' checked' : '') + '>' +
      '<span class="ev-top">' +
        '<span class="ev-cat cat-' + esc(ev.cat) + '"><span class="dot" aria-hidden="true"></span>' + esc(tt.cats[ev.cat] || ev.cat) + '</span>' +
        '<span class="ev-top-right">' + sourceBadge(ev) + '<span class="ev-dday ' + dd.cls + '">' + esc(dd.label) + '</span></span>' +
      '</span>' +
      '<span class="ev-name">' + esc(name) + '</span>' +
      '<span class="ev-meta"><svg class="glyph g14" aria-hidden="true"><use href="#glyph-calendar"></use></svg><span>' + esc(dateLabel(ev, state.lang)) + ' · ' + esc(tt.nights(ev.nights)) + '</span></span>' +
      (venue ? '<span class="ev-venue">' + esc(venue) + '</span>' : '') +
      '<span class="ev-why">' + esc(why) + '</span>' +
      '<span class="ev-price">' +
        '<span class="ev-from">' + fmtUSD(state.base) + '</span>' +
        '<span class="ev-arrow" aria-hidden="true">→</span>' +
        '<span class="ev-to">' + fmtUSD(c.rate) + '</span>' +
        '<span class="ev-per">' + esc(tt.perNight) + '</span>' +
        '<span class="ev-uplift">+' + ev.surge + '%</span>' +
      '</span>' +
      '<span class="ev-extra">' +
        '<span class="ev-extra-label">' + esc(tt.extraMeta(ev.nights, state.rooms)) + '</span>' +
        '<span class="ev-extra-val">+' + fmtUSD(c.total) + '</span>' +
      '</span>' +
      '<span class="ev-check">' +
        '<span class="ev-box" aria-hidden="true"><svg class="glyph" aria-hidden="true"><use href="#glyph-check"></use></svg></span>' +
        '<span class="ev-check-text">' + esc(tt.checkLabel) + '</span>' +
      '</span>' +
      link +
    '</label>';
  }

  function renderFeed() {
    var tt = t();
    var city = cityById(state.city);
    var cname = city ? cityName(city) : state.city;
    if (state.loadingCity === state.city && !state.data[state.city]) {
      el['feed-title'].textContent = tt.loadingCity(cname);
      el['feed-status'].textContent = '';
      el['feed-sub'].textContent = '';
      el['source-row'].innerHTML = '';
      el['event-list'].innerHTML = '<div class="loading" aria-hidden="true"><div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div></div>';
      return;
    }
    if (state.error && !state.data[state.city]) {
      el['feed-title'].textContent = cname;
      el['feed-status'].textContent = '';
      el['feed-sub'].textContent = '';
      el['source-row'].innerHTML = '';
      el['event-list'].innerHTML = '<div class="error-box" role="alert">' + esc(tt.loadError) +
        ' <button type="button" class="btn-key" id="retry-btn" style="padding:8px 14px;font-size:13px">' + esc(tt.retry) + '</button></div>';
      return;
    }
    var evs = currentEvents();
    el['feed-title'].textContent = tt.feedTitle(cname, evs.length);
    el.feed.setAttribute('aria-label', tt.feedTitle(cname, evs.length));
    renderFeedStatus();
    renderSources();
    if (!evs.length) {
      el['event-list'].innerHTML = '<div class="empty-state">' + esc(tt.emptyCity) + '</div>';
      return;
    }
    var html = '', lastMonth = -1;
    evs.forEach(function (ev) {
      var s = parseDate(ev.start);
      var mk = s.getFullYear() * 12 + s.getMonth();
      if (mk !== lastMonth) {
        html += '<p class="month-label">' + esc(tt.monthLabel(s.getFullYear(), s.getMonth() + 1)) + '</p>';
        lastMonth = mk;
      }
      html += eventCardHTML(ev);
    });
    el['event-list'].innerHTML = html;
  }

  var heroValue = 0, heroRaf = 0;
  function setHeroNumber(to, animate) {
    if (!animate) {
      cancelAnimationFrame(heroRaf);
      heroValue = to;
      el['hero-amount'].textContent = fmtUSD(to);
      return;
    }
    cancelAnimationFrame(heroRaf);
    var from = heroValue, start = 0, dur = 420;
    function tick(now) {
      if (!start) start = now;
      var p = Math.min(1, (now - start) / dur);
      var e = 1 - Math.pow(1 - p, 3);
      heroValue = from + (to - from) * e;
      el['hero-amount'].textContent = fmtUSD(heroValue);
      if (p < 1) { heroRaf = requestAnimationFrame(tick); }
      else { heroValue = to; el['hero-amount'].textContent = fmtUSD(to); }
    }
    heroRaf = requestAnimationFrame(tick);
  }

  function renderHero(animate) {
    var tt = t();
    var evs = currentEvents();
    var sum = 0, remain = 0, cnt = 0;
    evs.forEach(function (ev) {
      var c = computeEvent(ev, state.base, state.rooms);
      if (state.checks[checkKey(state.city, ev.id)]) { sum += c.total; cnt++; }
      else remain += c.total;
    });
    var city = cityById(state.city);
    el['hero-city'].textContent = city ? cityName(city) : '';
    setHeroNumber(sum, animate);
    if (state.lang === 'ko' && sum > 0) {
      el['hero-krw'].hidden = false;
      el['hero-krw'].textContent = fmtKRW(sum);
    } else {
      el['hero-krw'].hidden = true;
      el['hero-krw'].textContent = '';
    }
    el['stat1-value'].textContent = cnt + ' / ' + evs.length;
    el['stat2-value'].textContent = fmtUSD(remain);
    el['stat3-value'].textContent = sum > 0 ? tt.times(multStr(sum / SUB_PRICE)) : '—';
  }

  function renderPlan() {
    var tt = t();
    var top = topEvent();
    if (!top) {
      el.plan.innerHTML = '<div class="plan-head"><p class="plan-title">' + esc(tt.planTitle) + '</p><span class="demo-chip">' + esc(tt.demoChip) + '</span></div>' +
        '<p class="plan-headline">' + esc(tt.planHeadline) + '</p>' +
        '<p class="plan-body">' + esc(tt.waitlistNoEvents) + '</p>';
      return;
    }
    var c = computeEvent(top, state.base, state.rooms);
    var mult = tt.times(multStr(c.perNight / SUB_PRICE));
    el.plan.innerHTML =
      '<div class="plan-head">' +
        '<p class="plan-title">' + esc(tt.planTitle) + '</p>' +
        '<span class="demo-chip">' + esc(tt.demoChip) + '</span>' +
      '</div>' +
      '<p class="plan-headline">' + esc(tt.planHeadline) + '</p>' +
      '<p class="plan-body">' + esc(tt.planBody(state.rooms, fmtUSD(state.base), evName(top), fmtUSD(c.perNight), mult)) + '</p>' +
      '<div class="plan-btn-row"><button type="button" class="btn-key" id="open-plan-btn">' + esc(tt.planBtn) + '</button>' +
      '<p class="plan-note">' + esc(tt.planNote) + '</p></div>';
  }

  function syncBaseUI(fieldValue) {
    el['base-range'].value = state.base;
    if (fieldValue !== false) el['base-input'].value = state.base;
    var pct = ((state.base - BASE_MIN) / (BASE_MAX - BASE_MIN) * 100).toFixed(1);
    el['base-range'].style.setProperty('--p', pct + '%');
  }

  function syncRoomsUI() {
    el['rooms-val'].textContent = t().roomsVal(state.rooms);
    el['rooms-minus'].disabled = state.rooms <= ROOMS_MIN;
    el['rooms-plus'].disabled = state.rooms >= ROOMS_MAX;
  }

  function renderAll(animate) {
    renderStatic();
    renderCitySelect();
    renderCities();
    renderCityMeta();
    renderFeed();
    syncBaseUI();
    syncRoomsUI();
    renderHero(animate || false);
    renderPlan();
  }

  function afterBaseChange(fromRange) {
    if (fromRange) el['base-input'].value = state.base;
    el['base-range'].value = state.base;
    var pct = ((state.base - BASE_MIN) / (BASE_MAX - BASE_MIN) * 100).toFixed(1);
    el['base-range'].style.setProperty('--p', pct + '%');
    renderFeed();
    renderHero(false);
    renderPlan();
    safeSet('hpr.base', String(state.base));
  }

  function afterRoomsChange() {
    syncRoomsUI();
    renderFeed();
    renderHero(true);
    renderPlan();
    safeSet('hpr.rooms', String(state.rooms));
  }

  /* --------------------------------------------------------------- data io */

  var langBtns = [];

  function setCity(id) {
    if (!id || id === state.city) return;
    state.city = id;
    safeSet('hpr.city', id);
    state.error = null;
    el['waitlist-city'].value = id;
    renderAll(false);
    if (!state.data[id]) loadCity(id);
  }

  function loadCities() {
    return api('/api/cities').then(function (data) {
      state.cities = data.cities || [];
    }).catch(function () {
      state.cities = [];
    });
  }

  function loadCity(cityId) {
    state.loadingCity = cityId;
    state.error = null;
    if (state.city === cityId) renderFeed();
    return api('/api/events?city=' + encodeURIComponent(cityId)).then(function (data) {
      state.data[cityId] = data;
      if (state.loadingCity === cityId) state.loadingCity = null;
      if (state.city === cityId) renderAll(false);
    }).catch(function (err) {
      if (state.loadingCity === cityId) state.loadingCity = null;
      if (state.city === cityId) { state.error = err ? err.message : 'error'; renderAll(false); }
    });
  }

  function loadWaitlistCount() {
    return api('/api/waitlist/count').then(function (data) {
      state.waitlistCount = data.count || 0;
      el['waitlist-count'].textContent = t().waitlistCount(state.waitlistCount);
    }).catch(function () {});
  }

  function setNote(message, cls) {
    el['waitlist-note'].textContent = message;
    el['waitlist-note'].className = 'signup-note' + (cls ? ' ' + cls : '');
  }

  function scrollToSignup() {
    var target = el.signup;
    if (!target) return;
    if (target.scrollIntoView) target.scrollIntoView({ behavior: 'smooth', block: 'center' });
    setTimeout(function () { try { el['waitlist-email'].focus({ preventScroll: true }); } catch (e) {} }, 350);
  }

  /* ------------------------------------------------------------------ init */

  function registerServiceWorker() {
    // Installs the app shell cache so the home-screen app opens instantly.
    // Guarded: the QuickJS test harness has no navigator.
    if (typeof navigator !== 'object' || !navigator.serviceWorker) return;
    try {
      navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(function () {});
    } catch (e) {}
  }

  function cacheEls() {
    ['brand-name', 'brand-sub', 'hint', 'signup', 'signup-eyebrow', 'signup-title', 'signup-sub',
     'waitlist-form', 'waitlist-email', 'waitlist-email-label', 'waitlist-city', 'waitlist-city-label', 'waitlist-submit', 'waitlist-note', 'waitlist-count',
     'hero', 'hero-label', 'hero-city', 'hero-amount', 'hero-krw', 'hero-hint',
     'stat1-label', 'stat2-label', 'stat3-label', 'stat1-value', 'stat2-value', 'stat3-value',
     'city-label', 'city-search', 'city-grid', 'city-meta', 'base-label', 'base-input', 'base-range', 'range-min', 'range-max', 'range-hint',
     'rooms-label', 'rooms-help', 'rooms-minus', 'rooms-plus', 'rooms-val', 'plan', 'feed', 'feed-title', 'feed-status', 'feed-sub',
     'source-row', 'event-list', 'foot-note', 'foot-links'
    ].forEach(function (id) { el[id] = $(id); });
  }

  function loadState() {
    var l = safeGet('hpr.lang');
    if (l === 'ko' || l === 'en') state.lang = l; // English is the default for overseas visitors
    var c = safeGet('hpr.city');
    if (c) state.city = c;
    var b = Number(safeGet('hpr.base'));
    if (isFinite(b) && b >= BASE_MIN && b <= BASE_MAX) state.base = Math.round(b);
    var r = Number(safeGet('hpr.rooms'));
    if (isFinite(r) && r >= ROOMS_MIN && r <= ROOMS_MAX && Math.floor(r) === r) state.rooms = r;
    try {
      for (var i = 0; i < window.localStorage.length; i++) {
        var k = window.localStorage.key(i);
        if (k && k.indexOf('hpr.check.') === 0 && window.localStorage.getItem(k) === '1') state.checks[k] = true;
      }
    } catch (e) {}
  }

  function init() {
    cacheEls();
    registerServiceWorker();
    state.checks = state.checks || {};
    loadState();
    langBtns = Array.prototype.slice.call(document.querySelectorAll('.lang-btn'));

    langBtns.forEach(function (b) {
      b.addEventListener('click', function () {
        var l = b.dataset.lang;
        if (l === state.lang) return;
        state.lang = l;
        safeSet('hpr.lang', l);
        renderAll(false);
      });
    });

    el['city-search'].addEventListener('input', function () {
      state.search = el['city-search'].value || '';
      renderCities();
    });

    el['city-grid'].addEventListener('click', function (e) {
      var b = e.target.closest('.city');
      if (!b) return;
      setCity(b.dataset.city);
    });

    el['event-list'].addEventListener('change', function (e) {
      var input = e.target;
      if (!input || !input.classList || !input.classList.contains('ev-input')) return;
      var card = input.closest('.event');
      if (!card) return;
      var key = checkKey(state.city, card.dataset.id);
      if (input.checked) { state.checks[key] = true; safeSet(key, '1'); }
      else { delete state.checks[key]; safeRemove(key); }
      card.classList.toggle('is-checked', input.checked);
      renderHero(true);
    });

    el['event-list'].addEventListener('click', function (e) {
      if (e.target.closest('#retry-btn')) loadCity(state.city);
    });

    el['base-range'].addEventListener('input', function () {
      state.base = clampNum(Number(el['base-range'].value), BASE_MIN, BASE_MAX);
      afterBaseChange(true);
    });

    el['base-input'].addEventListener('input', function () {
      var raw = el['base-input'].value.trim();
      if (raw === '') return;
      var v = Number(raw);
      if (!isFinite(v)) return;
      if (v < BASE_MIN || v > BASE_MAX) return;
      state.base = Math.round(v);
      afterBaseChange(false);
    });
    el['base-input'].addEventListener('blur', function () {
      var raw = el['base-input'].value.trim();
      var v = raw === '' ? state.base : Number(raw);
      if (!isFinite(v)) v = state.base;
      state.base = Math.round(clampNum(v, BASE_MIN, BASE_MAX));
      el['base-input'].value = state.base;
      afterBaseChange(true);
    });
    el['base-input'].addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); el['base-input'].blur(); }
    });

    el['rooms-minus'].addEventListener('click', function () {
      if (state.rooms > ROOMS_MIN) { state.rooms -= 1; afterRoomsChange(); }
    });
    el['rooms-plus'].addEventListener('click', function () {
      if (state.rooms < ROOMS_MAX) { state.rooms += 1; afterRoomsChange(); }
    });

    el.plan.addEventListener('click', function (e) {
      if (e.target.closest('#open-plan-btn')) scrollToSignup();
    });

    el['waitlist-form'].addEventListener('submit', function (e) {
      e.preventDefault();
      var tt = t();
      var email = el['waitlist-email'].value.trim();
      var city = el['waitlist-city'].value;
      if (!email) { setNote(tt.waitlistErrEmail, 'err'); el['waitlist-email'].focus(); return; }
      var btn = el['waitlist-submit'];
      btn.disabled = true;
      setNote(tt.waitlistSubmitting, '');
      api('/api/waitlist', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email, city: city })
      }).then(function (res) {
        setNote(res.duplicate ? tt.waitlistDup : tt.waitlistOk, 'ok');
        el['waitlist-email'].value = '';
        loadWaitlistCount();
      }).catch(function (err) {
        var code = err && err.data && err.data.error;
        var msg = code === 'invalid_email' ? tt.waitlistErrEmail : (code === 'invalid_city' ? tt.waitlistErrCity : tt.waitlistErrGeneric);
        setNote(msg, 'err');
      }).then(function () { btn.disabled = false; });
    });

    // First paint with whatever we have, then load cities + the selected city.
    renderAll(false);
    loadCities().then(function () {
      if (!cityById(state.city) && state.cities.length) state.city = state.cities[0].id;
      renderAll(false);
      loadCity(state.city);
    });
    loadWaitlistCount();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
