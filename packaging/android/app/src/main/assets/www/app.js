/* Mobile visit-mode frontend.
 *
 * Plain HTML/CSS/JS on purpose: the Android shell is a tiny WebView and the
 * backend is the existing FastAPI API. The server URL is configurable at build
 * time (BuildConfig.API_BASE_URL -> ?defaultApiBase=...) and at runtime.
 */
(function () {
  "use strict";

  var API_KEY = "kmr.apiBase";
  var TOKEN_KEY = "kmr.token";
  var params = new URLSearchParams(window.location.search);
  var defaultApiBase = normalizeBase(params.get("defaultApiBase") || "http://192.168.240.1:8000");
  var initialOverride = params.get("apiOverride") === "1" ? normalizeBase(params.get("apiBase")) : "";

  if (initialOverride) {
    localStorage.setItem(API_KEY, initialOverride);
  }

  var state = {
    apiBase: normalizeBase(localStorage.getItem(API_KEY) || initialOverride || defaultApiBase),
    token: localStorage.getItem(TOKEN_KEY) || null,
    user: null,
    screen: "login",
    // login
    busy: false,
    authError: null,
    // rooms
    query: "",
    patients: [],
    roomsLoading: false,
    roomsLoaded: false,
    roomsError: null,
    searching: false,
    searchSeq: 0,
    // patient
    patient: null,
    patientId: null,
    patientSeq: 0,
    loadingPatient: false,
    patientError: null,
    encounters: [],
    timeline: null,
    currentEncounter: null,
    dayCache: {},
    dayLoading: {},
    plan: null,
    planDay: null,
    room: null,
    ward: null,
    roomNumber: null,
    complications: null,
    complicationsLoading: false,
    complicationsFor: null,
    // visit mode ("Dnešek")
    visit: {
      loading: false,
      noteText: "",
      status: "idle", // idle | loading | dirty | saving | saved | error
      savedAt: null,
      error: null,
      timer: null,
      seq: 0,
      date: "",
    },
  };

  var searchTimer = null;
  var toastTimer = null;

  // ---------------------------------------------------------------- helpers

  function $(id) {
    return document.getElementById(id);
  }

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
  }

  function normalizeBase(value) {
    var base = String(value == null ? "" : value).trim();
    if (!base) return "";
    if (!/^https?:\/\//i.test(base)) base = "http://" + base;
    return base.replace(/\/+$/, "");
  }

  function fold(value) {
    return String(value == null ? "" : value)
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "");
  }

  function formatDate(iso) {
    if (!iso) return "—";
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
    if (!m) return String(iso);
    return Number(m[3]) + ". " + Number(m[2]) + ". " + m[1];
  }

  function parseDateOnly(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ""));
    return m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : null;
  }

  function ageAt(birth, at) {
    var b = parseDateOnly(birth);
    var d = at ? parseDateOnly(at) : new Date();
    if (!b || !d) return null;
    var age = d.getFullYear() - b.getFullYear();
    if (d.getMonth() < b.getMonth() || (d.getMonth() === b.getMonth() && d.getDate() < b.getDate())) age -= 1;
    return age;
  }

  function relDayLabel(day) {
    if (day == null) return "";
    if (day === 0) return "D0";
    return day > 0 ? "D+" + day : "D" + day;
  }

  // Calendar date of D+0 (operation day) of the shown hospitalization – from the timeline API
  // (op_date). Days are shown as real dates; D±N only when the server does not send it.
  function opDate() {
    return state.timeline && state.timeline.op_date ? state.timeline.op_date : null;
  }

  function dayLabel(day) {
    if (day == null) return "";
    var op = opDate();
    var m = op ? /^(\d{4})-(\d{2})-(\d{2})/.exec(op) : null;
    if (!m) return relDayLabel(day);
    var d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]) + day));
    return d.getUTCDate() + ". " + (d.getUTCMonth() + 1) + ". " + d.getUTCFullYear();
  }

  // "D+3 08:00:00" -> "15. 3. 2025 08:00"
  function relText(rel) {
    if (!rel) return "";
    var m = /^\s*D\s*([+-]?\d+)(?:[ T-]+(\d{1,2}):(\d{2})(?::\d{2})?)?\s*$/i.exec(rel);
    if (!m) return rel;
    var base = dayLabel(Number(m[1]));
    return m[2] ? base + " " + (m[2].length < 2 ? "0" + m[2] : m[2]) + ":" + m[3] : base;
  }

  function pluralPatients(n) {
    if (n === 1) return "1 pacient";
    if (n >= 2 && n <= 4) return n + " pacienti";
    return n + " pacientů";
  }

  function pluralDocs(n) {
    if (n === 1) return "1 dokument";
    if (n >= 2 && n <= 4) return n + " dokumenty";
    return n + " dokumentů";
  }

  function pluralFindings(n) {
    if (n === 1) return "1 nález";
    if (n >= 2 && n <= 4) return n + " nálezy";
    return n + " nálezů";
  }

  function pluralEncounters(n) {
    if (n === 1) return "1 hospitalizace";
    if (n >= 2 && n <= 4) return n + " hospitalizace";
    return n + " hospitalizací";
  }

  function pluralRooms(n) {
    if (n === 1) return "1 pokoj";
    if (n >= 2 && n <= 4) return n + " pokoje";
    return n + " pokojů";
  }

  function initials(name) {
    var parts = String(name || "?").trim().split(/\s+/);
    return ((parts[0] || "?")[0] + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
  }

  function pad2(n) {
    return n < 10 ? "0" + n : String(n);
  }

  function todayISO() {
    var d = new Date();
    return d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate());
  }

  function nowTime() {
    var d = new Date();
    return pad2(d.getHours()) + ":" + pad2(d.getMinutes());
  }

  function localWard(p) {
    if (p && p.ward) return p.ward;
    var raw = fold(p && p.room ? p.room : "");
    if (raw.indexOf("jip") !== -1) return "JIP";
    if (raw.indexOf("aro") !== -1) return "ARO";
    if (raw.indexOf("orim") !== -1) return "ORIM";
    if (raw.indexOf("standard") !== -1) return "standardní oddělení";
    return p && p.room ? p.room : "Neuvedeno";
  }

  function localRoomNumber(p) {
    if (p && p.room_number) return p.room_number;
    var raw = p && p.room ? String(p.room) : "";
    var m = /(?:pokoj|lůžko|ložko|room)\s*([0-9]+[A-Za-z]?)/i.exec(raw);
    if (m) return m[1];
    m = /\b(\d{1,4}[A-Za-z]?)\b/.exec(raw);
    return m ? m[1] : null;
  }

  function locationLabel(p) {
    var ward = localWard(p);
    var room = localRoomNumber(p);
    return ward + (room ? " · pokoj " + room : "");
  }

  function wardRank(ward) {
    var w = fold(ward);
    if (w.indexOf("jip") !== -1) return 0;
    if (w.indexOf("aro") !== -1) return 1;
    if (w.indexOf("orim") !== -1) return 2;
    if (w.indexOf("standard") !== -1) return 3;
    if (w.indexOf("neuvedeno") !== -1) return 99;
    return 10;
  }

  function overallGradeLabel(o) {
    if (!o) return "Analýza nedostupná";
    if (o.tone === "certain") return "Clavien–Dindo: " + o.grade;
    if (o.tone === "suspected") {
      return o.grade
        ? "Clavien–Dindo: " + o.grade + ", suspektně " + o.suspected_grade
        : "Clavien–Dindo: suspektně " + o.suspected_grade;
    }
    if (o.tone === "none") return "Bez komplikací";
    if (o.tone === "running") return "Analýza probíhá";
    if (o.tone === "pending_review") return "Čeká na kontrolu lékařem";
    return "Analýza nedostupná";
  }

  function gradeToneClass(tone) {
    if (tone === "certain") return "grade-certain";
    if (tone === "suspected") return "grade-suspected";
    if (tone === "none") return "grade-safe";
    return "grade-muted";
  }

  function icon(name, size) {
    var s = size || 16;
    var paths = {
      search: '<path fill="currentColor" d="M10 4a6 6 0 1 0 3.5 10.9l4.3 4.3 1.4-1.4-4.3-4.3A6 6 0 0 0 10 4Zm0 2a4 4 0 1 1 0 8 4 4 0 0 1 0-8Z"/>',
      bed: '<path fill="currentColor" d="M3 5v14h2v-3h14v3h2v-8a3 3 0 0 0-3-3h-7v4H5V5H3Zm12 6a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z"/>',
      back: '<path fill="currentColor" d="M15.4 5.6 13.9 4.1 6 12l7.9 7.9 1.5-1.5L9 12l6.4-6.4Z"/>',
      chevron: '<path fill="currentColor" d="m9 5 7 7-7 7-1.4-1.4L13.2 12 7.6 6.4 9 5Z"/>',
      refresh: '<path fill="currentColor" d="M12 5V2L7 6l5 4V7a5 5 0 1 1-4.6 7h-2A7 7 0 1 0 12 5Z"/>',
      calendar: '<path fill="currentColor" d="M7 2v2H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2h-2V2h-2v2H9V2H7Zm12 8v9H5v-9h14Z"/>',
      room: '<path fill="currentColor" d="M4 21V4a1 1 0 0 1 1-1h9a1 1 0 0 1 1 1v3h4a1 1 0 0 1 1 1v13h-6v-3h-4v3H4Zm3-4h2v-2H7v2Zm0-4h2v-2H7v2Zm0-4h2V7H7v2Zm4 8h2v-2h-2v2Zm0-4h2v-2h-2v2Zm0-4h2V7h-2v2Zm4 8h2v-2h-2v2Zm0-4h2v-2h-2v2Z"/>',
      warning: '<path fill="currentColor" d="M12 2 1 21h22L12 2Zm0 5 7.5 12h-15L12 7Zm-1 3v5h2v-5h-2Zm0 6v2h2v-2h-2Z"/>',
      doc: '<path fill="currentColor" d="M6 2h8l4 4v16H6V2Zm7 2v4h4l-4-4ZM8 11h8v2H8v-2Zm0 4h8v2H8v-2Z"/>',
      check: '<path fill="currentColor" d="m9.2 16.2-3.4-3.4L4.4 14.2 9.2 19l10-10-1.4-1.4-8.6 8.6Z"/>',
      star: '<path fill="currentColor" d="m12 2.6 2.9 5.9 6.5.9-4.7 4.6 1.1 6.5-5.8-3.1-5.8 3.1 1.1-6.5L2.6 9.4l6.5-.9L12 2.6Z"/>',
      scissors: '<path fill="currentColor" d="M9.6 7.4a3 3 0 1 0-1.2 2.3l2.3 2.3-2.3 2.3A3 3 0 1 0 8.4 19a3 3 0 0 0 2.3-5.1l2.3-2.3 5.3 5.2 1.4-1.4-9.3-9.1a3 3 0 0 0 .2-1.2 3 3 0 0 0-1-2.1ZM6 4.5A1.5 1.5 0 1 1 6 7.5 1.5 1.5 0 0 1 6 4.5Zm0 12A1.5 1.5 0 1 1 6 19.5 1.5 1.5 0 0 1 6 16.5Zm5.5-4.5a1 1 0 1 1 0-2 1 1 0 0 1 0 2Z"/>',
      door: '<path fill="currentColor" d="M5 3h14a1 1 0 0 1 1 1v17h-2v-2H6v2H4V4a1 1 0 0 1 1-1Zm7 9a1 1 0 1 0 0 2 1 1 0 0 0 0-2Z"/>',
      clipboard: '<path fill="currentColor" d="M9 2h6v2h3a2 2 0 0 1 2 2v15a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h3V2Zm-1 4H6v15h12V6h-2v2H8V6Zm2 5h6v2H10v-2Zm0 4h6v2H10v-2Z"/>',
      lab: '<path fill="currentColor" d="M9 2h6v2h-1v5.2l4.2 7.3A3 3 0 0 1 15.6 21H8.4a3 3 0 0 1-2.6-4.5L10 9.2V4H9V2Zm3 2v5.8l-4.1 7.1a1 1 0 0 0 .9 1.5h6.4a1 1 0 0 0 .9-1.5L12 9.8V4h-1Z"/>',
      user: '<path fill="currentColor" d="M12 12a4.5 4.5 0 1 0 0-9 4.5 4.5 0 0 0 0 9Zm0 2c-4.4 0-8 2.2-8 5v2h16v-2c0-2.8-3.6-5-8-5Z"/>',
      note: '<path fill="currentColor" d="M4 3h16v14l-4 4H4V3Zm2 2v14h9v-3h3V5H6Zm2 4h8v2H8V9Zm0 4h5v2H8v-2Z"/>',
      save: '<path fill="currentColor" d="M5 3h12l2 2v16H5V3Zm2 2v5h9V5H7Zm5 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z"/>',
    };
    return '<svg viewBox="0 0 24 24" width="' + s + '" height="' + s + '" aria-hidden="true">' + (paths[name] || "") + "</svg>";
  }

  function loadingHtml(text) {
    return '<div class="loading"><span class="spinner"></span><span>' + esc(text) + "</span></div>";
  }

  function errorHtml(message, action, label) {
    return (
      '<div class="stack-tight">' +
      '<div class="error">' + esc(message || "Data se nepodařilo načíst.") + "</div>" +
      (action
        ? '<button class="btn btn-secondary" type="button" data-action="' + action + '">' + esc(label || "Zkusit znovu") + "</button>"
        : "") +
      "</div>"
    );
  }

  function showToast(text) {
    var el = $("toast");
    if (!el) return;
    el.textContent = text;
    el.hidden = false;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      el.hidden = true;
    }, 2800);
  }

  // ---------------------------------------------------------------- API

  function ApiError(status, message) {
    this.status = status;
    this.message = message;
  }
  ApiError.prototype = Object.create(Error.prototype);

  async function api(path, options) {
    var opts = options || {};
    var url = state.apiBase + "/api/v1" + path;
    var headers = Object.assign({ Accept: "application/json" }, opts.headers || {});
    if (state.token && opts.auth !== false) headers.Authorization = "Bearer " + state.token;
    var body;
    if (opts.body !== undefined) {
      headers["Content-Type"] = "application/json";
      body = typeof opts.body === "string" ? opts.body : JSON.stringify(opts.body);
    }

    var res;
    try {
      res = await fetch(url, { method: opts.method || "GET", headers: headers, body: body });
    } catch (err) {
      throw new ApiError(0, "Server " + state.apiBase + " není dostupný. Zkontrolujte adresu v nastavení.");
    }

    if (res.status === 401 && opts.auth !== false) {
      clearAuth();
      state.authError = "Přihlášení vypršelo. Přihlaste se znovu.";
      state.screen = "login";
      renderTopbar();
      render();
      throw new ApiError(401, "Přihlášení vypršelo.");
    }

    if (!res.ok) {
      var message = "Chyba " + res.status;
      try {
        var data = await res.json();
        if (data && typeof data.detail === "string") message = data.detail;
        else if (data && Array.isArray(data.detail)) message = "Neplatný požadavek.";
      } catch (ignored) {
        /* not JSON */
      }
      throw new ApiError(res.status, message);
    }

    if (res.status === 204) return null;
    return res.json();
  }

  // ---------------------------------------------------------------- auth

  function clearAuth() {
    state.token = null;
    state.user = null;
    localStorage.removeItem(TOKEN_KEY);
    state.patients = [];
    state.roomsLoaded = false;
    state.roomsError = null;
    state.patient = null;
    state.patientId = null;
    state.patientError = null;
    state.timeline = null;
    state.encounters = [];
    state.currentEncounter = null;
    state.dayCache = {};
    state.dayLoading = {};
    state.plan = null;
    state.planDay = null;
    state.room = null;
    state.ward = null;
    state.roomNumber = null;
    state.complications = null;
    state.complicationsFor = null;
    resetVisitNote();
  }

  // Management accounts see only aggregated statistics, which the mobile app does not offer
  // (documentation/statistiky_vedeni.md). Refuse them with an explanation instead of 403s.
  var MANAGEMENT_MSG = "Účet vedení má přístup jen ke statistikám ve webové a desktopové aplikaci.";

  function refuseManagement(user) {
    if (!user || user.role !== "management") return false;
    clearAuth();
    state.busy = false;
    state.authError = MANAGEMENT_MSG;
    state.screen = "login";
    renderTopbar();
    render();
    return true;
  }

  async function bootstrap() {
    renderTopbar();
    render();
    if (!state.token) return;
    try {
      state.user = await api("/me");
      if (refuseManagement(state.user)) return;
      state.screen = "rooms";
      renderTopbar();
      render();
      await loadRooms();
      await maybeDeepLink();
    } catch (err) {
      if (state.screen !== "login") {
        clearAuth();
        state.authError = err.message;
        state.screen = "login";
        renderTopbar();
        render();
      }
    }
  }

  // kmr://open?...&patientId=pat-01&screen=visit (used by Waydroid tests)
  async function maybeDeepLink() {
    var pid = params.get("patientId");
    if (!pid) return;
    await openPatient(pid);
    if (params.get("screen") === "visit") openVisit();
  }

  async function login(loginName, password) {
    state.busy = true;
    state.authError = null;
    render();
    try {
      var data = await api("/auth/login", {
        method: "POST",
        auth: false,
        body: { login: loginName, password: password },
      });
      state.token = data.access_token;
      localStorage.setItem(TOKEN_KEY, data.access_token);
      state.user = data.user;
      if (refuseManagement(data.user)) return;
      state.busy = false;
      state.query = "";
      state.patients = [];
      state.roomsLoaded = false;
      state.screen = "rooms";
      renderTopbar();
      render();
      await loadRooms();
      await maybeDeepLink();
    } catch (err) {
      state.busy = false;
      state.authError = err.message;
      render();
    }
  }

  function logout() {
    clearAuth();
    state.authError = null;
    state.screen = "login";
    renderTopbar();
    render();
  }

  // ---------------------------------------------------------------- top bar

  function renderTopbar() {
    var initialsEl = $("doctorInitials");
    var nameEl = $("doctorMenuName");
    var wrap = $("doctorWrap");
    if (!initialsEl || !nameEl || !wrap) return;
    initialsEl.textContent = state.user ? initials(state.user.display_name) : "?";
    nameEl.textContent = state.user ? state.user.display_name : "";
    wrap.hidden = !state.user;
    if (!state.user) closeDoctorMenu();
  }

  function closeDoctorMenu() {
    var menu = $("doctorMenu");
    var btn = $("doctorMenuBtn");
    if (menu) menu.hidden = true;
    if (btn) btn.setAttribute("aria-expanded", "false");
  }

  function toggleDoctorMenu() {
    var menu = $("doctorMenu");
    var btn = $("doctorMenuBtn");
    if (!menu || !btn || !state.user) return;
    var open = menu.hidden;
    menu.hidden = !open;
    btn.setAttribute("aria-expanded", open ? "true" : "false");
  }

  // ---------------------------------------------------------------- rooms

  function wardGroups(patients) {
    var wards = {};
    patients.forEach(function (p) {
      var ward = localWard(p);
      var room = localRoomNumber(p) || "";
      if (!wards[ward]) wards[ward] = { rooms: {}, total: 0 };
      if (!wards[ward].rooms[room]) wards[ward].rooms[room] = [];
      wards[ward].rooms[room].push(p);
      wards[ward].total += 1;
    });
    return Object.keys(wards)
      .sort(function (a, b) {
        var d = wardRank(a) - wardRank(b);
        return d !== 0 ? d : a.localeCompare(b, "cs");
      })
      .map(function (ward) {
        var rooms = Object.keys(wards[ward].rooms).sort(function (a, b) {
          if (!a) return 1;
          if (!b) return -1;
          return a.localeCompare(b, "cs", { numeric: true });
        });
        return {
          ward: ward,
          total: wards[ward].total,
          rooms: rooms.map(function (room) {
            return { room: room, patients: wards[ward].rooms[room] };
          }),
        };
      });
  }

  function patientMeta(p) {
    // Row subline: only the birth date (+ age) so it always fits under the name.
    if (p.birth_date) {
      var age = ageAt(p.birth_date);
      return "* " + formatDate(p.birth_date) + (age != null ? " (" + age + " let)" : "");
    }
    return p.rc ? "RČ: " + p.rc : "";
  }

  function patientRowHtml(p) {
    return (
      '<button class="patient-row" type="button" data-action="open-patient" data-id="' + esc(p.id) + '">' +
      '<span class="patient-avatar">' + esc(initials(p.name)) + "</span>" +
      '<span class="patient-main">' +
      '<span class="patient-name">' + esc(p.name) + "</span>" +
      '<span class="patient-meta">' + esc(patientMeta(p)) + "</span>" +
      "</span>" +
      (p.is_favorite ? '<span class="patient-star" title="Můj pacient">' + icon("star", 16) + "</span>" : "") +
      '<span class="chevron">' + icon("chevron", 18) + "</span>" +
      "</button>"
    );
  }

  function roomsHtml() {
    return (
      '<div class="page-head">' +
      '<div><h1 class="page-title">Pokoje a pacienti</h1><p class="page-subtitle" id="roomsCount">Načítám…</p></div>' +
      '<button class="icon-btn" type="button" data-action="refresh-rooms" aria-label="Obnovit seznam" title="Obnovit seznam">' +
      icon("refresh", 19) +
      "</button>" +
      "</div>" +
      '<div class="search-wrap">' +
      icon("search", 18) +
      '<input id="patientSearch" class="input" type="search" inputmode="search" enterkeyhint="search" ' +
      'placeholder="Vyhledat pacienta (jméno, ID nebo rodné číslo)" aria-label="Vyhledat pacienta" autocomplete="off" value="' +
      esc(state.query) +
      '">' +
      "</div>" +
      '<div id="roomList"></div>'
    );
  }

  function renderRoomsList() {
    var list = $("roomList");
    var count = $("roomsCount");
    if (!list) return;

    if (state.roomsLoading) {
      list.innerHTML = loadingHtml("Načítám pacienty…");
      if (count) count.textContent = "Načítám…";
      return;
    }
    if (state.roomsError) {
      list.innerHTML = errorHtml(state.roomsError, "retry-rooms");
      if (count) count.textContent = "Chyba načtení";
      return;
    }
    if (state.searching) {
      list.innerHTML = loadingHtml("Hledám…");
      if (count) count.textContent = "Hledám…";
      return;
    }

    var wards = wardGroups(state.patients);
    if (count) {
      count.textContent = pluralPatients(state.patients.length) + " · " + wards.length + " oddělení";
    }

    if (!wards.length) {
      list.innerHTML = '<div class="card empty">' + (state.query.trim().length >= 2 ? "Nic nenalezeno." : "Žádní pacienti.") + "</div>";
      return;
    }

    list.innerHTML =
      "<div>" +
      wards
        .map(function (w) {
          var hasRooms = w.rooms.some(function (r) {
            return !!r.room;
          });
          var blocks = w.rooms
            .map(function (roomGroup) {
              var rows = roomGroup.patients.map(patientRowHtml).join("");
              var label = roomGroup.room ? "Pokoj " + roomGroup.room : "Bez pokoje";
              return (
                '<div class="room-block">' +
                (roomGroup.room || hasRooms ? '<div class="room-subtitle">' + esc(label) + "</div>" : "") +
                '<section class="room-group"><div class="patient-list">' + rows + "</div></section>" +
                "</div>"
              );
            })
            .join("");
          return (
            '<section class="ward-section">' +
            '<h2 class="ward-title">' + icon("bed", 18) + "<span>" + esc(w.ward) + "</span>" +
            '<span class="ward-count">' + w.total + "</span></h2>" +
            blocks +
            "</section>"
          );
        })
        .join("") +
      "</div>";
  }

  async function loadRooms() {
    state.roomsLoading = true;
    state.roomsError = null;
    renderRoomsList();
    try {
      state.patients = await api("/patients?with_room=true");
      state.roomsLoaded = true;
    } catch (err) {
      state.roomsError = err.message;
    } finally {
      state.roomsLoading = false;
      renderRoomsList();
    }
  }

  function onSearchInput(value) {
    state.query = value;
    state.searchSeq += 1;
    var seq = state.searchSeq;
    if (searchTimer) clearTimeout(searchTimer);
    searchTimer = setTimeout(function () {
      searchPatients(seq);
    }, 240);
  }

  async function searchPatients(seq) {
    var term = state.query.trim();
    state.searching = true;
    state.roomsError = null;
    renderRoomsList();
    try {
      var path =
        term.length >= 2
          ? "/patients?with_room=true&q=" + encodeURIComponent(term)
          : "/patients?with_room=true";
      var data = await api(path);
      if (seq !== state.searchSeq) return;
      state.patients = data;
      state.roomsLoaded = true;
    } catch (err) {
      if (seq !== state.searchSeq) return;
      state.roomsError = err.message;
    } finally {
      if (seq === state.searchSeq) {
        state.searching = false;
        renderRoomsList();
      }
    }
  }

  // ---------------------------------------------------------------- patient

  async function openPatient(patientId) {
    var seq = ++state.patientSeq;
    state.screen = "patient";
    state.patientId = patientId;
    state.loadingPatient = true;
    state.patientError = null;
    state.patient = null;
    state.encounters = [];
    state.timeline = null;
    state.currentEncounter = null;
    state.dayCache = {};
    state.dayLoading = {};
    state.plan = null;
    state.planDay = null;
    state.room = null;
    state.ward = null;
    state.roomNumber = null;
    state.complications = null;
    state.complicationsFor = null;
    resetVisitNote();
    renderTopbar();
    render();
    window.scrollTo(0, 0);

    try {
      var detail = await api("/patients/" + encodeURIComponent(patientId));
      var encounters;
      try {
        encounters = (await api("/patients/" + encodeURIComponent(patientId) + "/encounters")) || [];
      } catch (ignored) {
        encounters = [];
      }
      if (seq !== state.patientSeq) return;

      var current = detail.current_encounter_id || (encounters[0] && encounters[0].id) || null;

      state.patient = detail;
      state.encounters = encounters;
      state.currentEncounter = current;
      state.room = detail.room || null;
      state.ward = localWard(detail);
      state.roomNumber = localRoomNumber(detail);
      state.plan = detail.latest_plan || null;
      state.planDay = detail.latest_epikriza_day != null ? detail.latest_epikriza_day : null;

      if (current) {
        var loaded = await Promise.all([
          api("/encounters/" + encodeURIComponent(current) + "/timeline").catch(function () {
            return null;
          }),
          api("/encounters/" + encodeURIComponent(current) + "/complications").catch(function () {
            return null;
          }),
        ]);
        if (seq !== state.patientSeq) return;
        state.timeline = loaded[0];
        state.complications = loaded[1];
        state.complicationsFor = current;
      }

      if ((!state.plan || !state.room) && current && state.timeline) {
        var info = await resolveEpikrizaInfo(detail, state.timeline, current);
        if (seq !== state.patientSeq) return;
        state.room = info.room;
        state.plan = info.plan;
        state.planDay = info.day;
        state.ward = localWard({ ward: state.ward, room: state.room });
        state.roomNumber = state.roomNumber || localRoomNumber({ room: state.room });
      }

      state.loadingPatient = false;
      renderTopbar();
      render();
    } catch (err) {
      if (seq !== state.patientSeq) return;
      state.loadingPatient = false;
      state.patientError = err.message;
      render();
    }
  }

  function showPatient() {
    state.screen = "patient";
    renderTopbar();
    render();
    window.scrollTo(0, 0);
  }

  function extractLast(regex, text) {
    var out = null;
    String(text || "").replace(regex, function (all, value) {
      out = value;
      return all;
    });
    return out == null ? null : String(out).trim().replace(/[\s.,;]+$/, "");
  }

  function extractRoom(text) {
    return extractLast(/Pobyt:\s*([^.;\n]+)/gi, text);
  }

  function extractPlan(text) {
    return extractLast(/Pl[aá]n:\s*([^\n]+)/gi, text);
  }

  async function resolveEpikrizaInfo(detail, timeline, eid) {
    var room = detail.room || null;
    var plan = detail.latest_plan || null;
    var day = detail.latest_epikriza_day != null ? detail.latest_epikriza_day : null;
    if (room && plan) return { room: room, plan: plan, day: day };
    if (!eid || !timeline || !timeline.days) return { room: room, plan: plan, day: day };

    var candidates = timeline.days
      .slice()
      .sort(function (a, b) {
        return b.day - a.day;
      })
      .filter(function (item) {
        return (item.document_types || []).some(function (t) {
          return fold(t).indexOf("epikr") !== -1;
        });
      });

    for (var i = 0; i < candidates.length; i += 1) {
      var item = candidates[i];
      var detailDay;
      try {
        detailDay = await ensureDay(item.day);
      } catch (ignored) {
        continue;
      }
      var docs = (detailDay.documents || []).filter(function (d) {
        return d.document_type === "INP.Epikriza" || fold(d.document_type_label || "").indexOf("epikr") !== -1;
      });
      docs.sort(function (a, b) {
        return String(a.relative_time || "").localeCompare(String(b.relative_time || ""));
      });
      var doc = docs[docs.length - 1];
      if (doc) {
        if (!plan) plan = extractPlan(doc.text);
        if (!room) room = extractRoom(doc.text);
        if (day == null) day = doc.day != null ? doc.day : item.day;
        break;
      }
    }
    return { room: room, plan: plan, day: day };
  }

  async function ensureDay(day) {
    var key = String(day);
    if (state.dayCache[key]) return state.dayCache[key];
    if (!state.currentEncounter) throw new Error("Pacient nemá hospitalizaci.");
    var data = await api("/encounters/" + encodeURIComponent(state.currentEncounter) + "/days/" + encodeURIComponent(day));
    state.dayCache[key] = data;
    return data;
  }

  function updateDayBody(day) {
    var body = $("tlBody-" + day);
    if (body) body.innerHTML = renderDayBody(day);
  }

  async function ensureTimelineDay(day) {
    if (state.dayCache[String(day)]) {
      updateDayBody(day);
      return;
    }
    if (state.dayLoading[day]) return;
    state.dayLoading[day] = true;
    updateDayBody(day);
    try {
      await ensureDay(day);
    } catch (err) {
      showToast(err.message);
    }
    delete state.dayLoading[day];
    updateDayBody(day);
  }

  function dayDocsHtml(docs) {
    return docs
      .map(function (d) {
        return (
          '<div class="doc">' +
          '<div class="doc-head"><span>' + esc(d.document_type_label || d.document_type) + "</span>" +
          '<span class="doc-time">' + esc(relText(d.relative_time)) + "</span></div>" +
          (d.text
            ? '<pre class="doc-text">' + esc(d.text) + "</pre>"
            : '<p class="doc-note">' + esc(d.note || "Dokument nemá text.") + "</p>") +
          "</div>"
        );
      })
      .join("");
  }

  function compMiniHtml(c) {
    var tone = c.certainty === "certain" || c.status === "confirmed" || c.status === "regraded" ? "certain" : "suspected";
    var grade = c.grade || (c.grade_candidates || []).join(" / ") || "—";
    var gradeClass = tone === "certain" ? "chip-grade-certain" : "chip-grade-suspected";
    var status = c.status === "confirmed" || c.status === "regraded" ? "potvrzeno" : tone === "certain" ? "jistá" : "suspektní";
    var quote = (c.complication_quotes && c.complication_quotes[0] && c.complication_quotes[0].text) || "";
    return (
      '<div class="comp-mini" data-tone="' + tone + '">' +
      '<div class="comp-mini-head"><span class="chip ' + gradeClass + '">' + esc(grade) + "</span>" +
      "<span>" + esc(dayLabel(c.day)) + "</span><span>" + esc(status) + "</span></div>" +
      '<p class="comp-mini-text">' + esc(c.description) + "</p>" +
      (quote ? '<p class="comp-mini-quote">„' + esc(quote) + '“</p>' : "") +
      "</div>"
    );
  }

  function renderDayBody(day) {
    if (state.dayLoading[day] && !state.dayCache[String(day)]) {
      return loadingHtml("Načítám záznamy…");
    }
    var detail = state.dayCache[String(day)];
    if (!detail) return '<p class="muted small">Záznamy nejsou dostupné.</p>';
    var parts = [];
    var comps = (detail.complications || []).map(compMiniHtml);
    if (comps.length) parts.push(comps.join(""));
    var docs = detail.documents || [];
    if (docs.length) parts.push(dayDocsHtml(docs));
    if (!parts.length) return '<p class="muted small">Žádné záznamy.</p>';
    return parts.join("");
  }

  function timelineDayTitle(d) {
    if (d.complication_tone === "certain") return { title: "Komplikace", text: d.complication_quote || null };
    if (d.complication_tone === "suspected") return { title: "Suspektní komplikace", text: d.complication_quote || null };
    if (d.is_operation) return { title: "Den operace", text: d.summary || null };
    if (d.is_admission) return { title: "Den příjmu", text: d.summary || null };
    if (d.is_discharge) return { title: "Den propuštění", text: d.summary || null };
    if (d.summary_source === "ai") return { title: "Souhrn dne", text: d.summary || null };
    return { title: "Záznamy", text: d.summary || null };
  }

  function timelineDayIcon(d) {
    if (d.complication_tone) return icon("warning", 17);
    if (d.is_operation) return icon("scissors", 17);
    if (d.is_admission) return icon("bed", 17);
    if (d.is_discharge) return icon("door", 17);
    var types = (d.document_types || []).join(" ");
    if (fold(types).indexOf("lab") !== -1 || fold(types).indexOf("rad") !== -1 || fold(types).indexOf("ris") !== -1) return icon("lab", 17);
    return icon("clipboard", 17);
  }

  function timelineHtml(days) {
    var sorted = days.slice().sort(function (a, b) {
      return b.day - a.day;
    });
    return sorted
      .map(function (d) {
        var tone = d.complication_tone ? ' data-tone="' + d.complication_tone + '"' : "";
        var info = timelineDayTitle(d);
        var extra = "";
        if (d.is_operation && !d.complication_tone) extra = '<span class="tl-marker">operace</span>';
        if (d.complication_tone) extra = '<span class="tl-marker">' + (d.complication_tone === "certain" ? "komplikace" : "suspektní") + "</span>";
        return (
          '<details class="tl-day"' + tone + ' data-timeline-day="' + esc(d.day) + '">' +
          '<summary class="tl-row">' +
          '<span class="tl-label">' + esc(dayLabel(d.day)) + "</span>" +
          '<span class="tl-icon">' + timelineDayIcon(d) + "</span>" +
          '<span class="tl-main"><strong>' + esc(info.title) + "</strong>" +
          (info.text ? ' <span class="tl-sub">– ' + esc(info.text) + "</span>" : "") + extra + "</span>" +
          '<span class="tl-chev">' + icon("chevron", 16) + "</span>" +
          "</summary>" +
          '<div class="tl-body" id="tlBody-' + esc(d.day) + '">' + renderDayBody(d.day) + "</div>" +
          "</details>"
        );
      })
      .join("");
  }

  function patientFacts(p) {
    var facts = [];
    var deceased = !!p.death_date;
    if (p.birth_date) {
      var age = deceased ? null : p.age != null ? p.age : ageAt(p.birth_date);
      facts.push('<span class="fact">' + icon("calendar", 15) + "<span>* " + esc(formatDate(p.birth_date)) + (age != null ? " (" + esc(age) + " let)" : "") + "</span></span>");
    } else {
      facts.push('<span class="fact">' + icon("calendar", 15) + "<span>Datum narození neuvedeno</span></span>");
    }
    if (deceased) {
      var deathAge = ageAt(p.birth_date, p.death_date);
      facts.push('<span class="fact">' + icon("calendar", 15) + "<span>† " + esc(formatDate(p.death_date)) + (deathAge != null ? " (" + esc(deathAge) + " let)" : "") + "</span></span>");
    }
    facts.push('<span class="fact">' + icon("room", 15) + "<span>" + esc(locationLabel(p)) + "</span></span>");
    return facts.join("");
  }

  function gradeBadgeHtml(grade) {
    return '<span class="grade-badge ' + gradeToneClass(grade.tone) + '">' + esc(overallGradeLabel(grade)) + "</span>";
  }

  function patientBadges(p) {
    var out = [];
    (p.case_ids || []).forEach(function (id) {
      out.push('<span class="chip chip-case">' + esc(id) + "</span>");
    });
    (p.allergies || []).forEach(function (a) {
      out.push('<span class="chip chip-allergy">Alergie: ' + esc(a.text) + "</span>");
    });
    return out.join("");
  }

  function complicationsSummaryHtml() {
    var data = state.complications;
    if (!data) {
      return state.complicationsLoading ? loadingHtml("Načítám komplikace…") : '<p class="muted small">Komplikace nejsou dostupné.</p>';
    }
    var rows = data.complications || [];
    if (!rows.length) {
      var st = data.analysis && data.analysis.state;
      if (st === "none") return '<p class="muted small">Analýza zatím neproběhla.</p>';
      if (st === "queued" || st === "running") return '<p class="muted small">Analýza právě probíhá…</p>';
      if (st === "failed") return '<p class="muted small">Analýza selhala.</p>';
      return '<p class="muted small">Bez nalezených komplikací.</p>';
    }
    return rows.map(compMiniHtml).join("");
  }

  function patientHeaderHtml(p, compact) {
    return (
      '<section class="card patient-head">' +
      (compact ? "" : '<h1 class="patient-title">' + esc(p.name) + "</h1>") +
      '<div class="row-wrap">' + gradeBadgeHtml(p.overall_grade) + "</div>" +
      '<div class="patient-facts">' + patientFacts(p) + "</div>" +
      '<div class="row-wrap" style="margin-top:8px">' + patientBadges(p) + "</div>" +
      "</section>"
    );
  }

  function patientHtml() {
    if (state.loadingPatient) {
      return (
        '<button class="back-btn" type="button" data-action="back-rooms">' + icon("back", 17) + " Pacienti</button>" +
        '<div class="card">' + loadingHtml("Načítám pacienta…") + "</div>"
      );
    }
    if (state.patientError || !state.patient) {
      return (
        '<button class="back-btn" type="button" data-action="back-rooms">' + icon("back", 17) + " Pacienti</button>" +
        '<div class="card card-pad">' + errorHtml(state.patientError || "Pacient nenalezen.", "retry-patient") + "</div>"
      );
    }

    var p = state.patient;
    var days = state.timeline && state.timeline.days ? state.timeline.days : [];

    return (
      '<div class="patient-nav">' +
      '<button class="back-btn" type="button" data-action="back-rooms">' + icon("back", 17) + " Pacienti</button>" +
      '<button class="visit-btn" type="button" data-action="open-visit">' + icon("note", 15) + " Režim vizity</button>" +
      "</div>" +
      '<div class="stack">' +
      patientHeaderHtml(p, false) +
      '<section class="card card-pad"><strong class="primary">Důvod hospitalizace: </strong>' + esc(p.admission_reason || "neuvedeno") + "</section>" +
      '<section class="card card-pad">' +
      '<div class="section-head">' + icon("warning", 17) + " Komplikace</div>" +
      complicationsSummaryHtml() +
      "</section>" +
      '<section class="card card-pad">' +
      '<div class="section-head">' + icon("clipboard", 17) + " Časová osa" + "</div>" +
      (days.length
        ? '<div class="timeline">' + timelineHtml(days) + "</div>"
        : '<p class="muted small">Časová osa není dostupná.</p>') +
      "</section>" +
      "</div>"
    );
  }

  // ---------------------------------------------------------------- visit mode

  function resetVisitNote() {
    state.visit = {
      loading: false,
      noteText: "",
      status: "idle",
      savedAt: null,
      error: null,
      timer: null,
      seq: 0,
      date: todayISO(),
    };
  }

  async function openVisit() {
    if (!state.patient) return;
    var seq = ++state.patientSeq;
    state.screen = "visit";
    resetVisitNote();
    state.visit.loading = true;
    renderTopbar();
    render();
    window.scrollTo(0, 0);

    if (state.currentEncounter) {
      try {
        var note = await api(
          "/encounters/" + encodeURIComponent(state.currentEncounter) + "/visit-note?date=" + encodeURIComponent(state.visit.date)
        );
        if (seq !== state.patientSeq) return;
        // Do not overwrite what the doctor has already typed while the note was loading.
        if (state.visit.status === "idle" || state.visit.status === "loading") {
          state.visit.noteText = note.text || "";
        }
      } catch (ignored) {
        // note load is optional; typing still works and saves later
      }
    }
    if (seq !== state.patientSeq) return;
    state.visit.loading = false;
    if (state.visit.status === "loading") state.visit.status = "idle";
    render();
  }

  function visitNoteStatusHtml() {
    var v = state.visit;
    if (v.loading) return '<p class="note-status">Načítám poznámku…</p>';
    if (v.status === "saving") return '<p class="note-status saving">Ukládám…</p>';
    if (v.status === "saved") return '<p class="note-status saved">Uloženo ' + esc(nowTime()) + "</p>";
    if (v.status === "error") return '<p class="note-status error">Nepodařilo se uložit – text zůstává v poli.</p>';
    if (v.status === "dirty") return '<p class="note-status">Neuloženo</p>';
    return "";
  }

  function scheduleVisitNoteSave() {
    var v = state.visit;
    if (v.timer) clearTimeout(v.timer);
    v.status = "dirty";
    updateNoteStatusEl();
    v.timer = setTimeout(function () {
      v.timer = null;
      saveVisitNote();
    }, 800);
  }

  function updateNoteStatusEl() {
    var el = $("visitNoteStatus");
    if (el) el.innerHTML = visitNoteStatusHtml();
  }

  async function saveVisitNote() {
    var v = state.visit;
    if (!state.currentEncounter || v.loading) return;
    var seq = ++v.seq;
    var text = v.noteText;
    v.status = "saving";
    updateNoteStatusEl();
    try {
      var note = await api("/encounters/" + encodeURIComponent(state.currentEncounter) + "/visit-note", {
        method: "PUT",
        body: { date: v.date, text: text },
      });
      if (seq !== v.seq) return;
      v.status = "saved";
      v.savedAt = nowTime();
      updateNoteStatusEl();
    } catch (err) {
      if (seq !== v.seq) return;
      v.status = "error";
      v.error = err.message;
      updateNoteStatusEl();
    }
  }

  function visitHtml() {
    if (!state.patient) {
      return (
        '<button class="back-btn" type="button" data-action="back-patient">' + icon("back", 17) + " Zpět na pacienta</button>" +
        '<div class="card card-pad">' + errorHtml("Pacient nenalezen.", "back-rooms", "Pacienti") + "</div>"
      );
    }
    var p = state.patient;
    var days = state.timeline && state.timeline.days ? state.timeline.days : [];
    var planDayText = state.planDay != null ? " z předchozí epikrízy (" + dayLabel(state.planDay) + ")" : " z předchozí epikrízy";

    return (
      '<div class="patient-nav">' +
      '<button class="back-btn" type="button" data-action="back-patient">' + icon("back", 17) + " Zpět na pacienta</button>" +
      '<span class="chip chip-room">Režim vizity</span>' +
      "</div>" +
      '<div class="stack">' +
      '<section class="card patient-head">' +
      '<h1 class="patient-title">' + esc(p.name) + "</h1>" +
      '<div class="row-wrap">' + gradeBadgeHtml(p.overall_grade) + "</div>" +
      '<div class="patient-facts">' + patientFacts(p) + "</div>" +
      "</section>" +
      '<section class="card card-pad"><strong class="primary">Důvod hospitalizace: </strong>' + esc(p.admission_reason || "neuvedeno") + "</section>" +
      '<section class="card card-pad">' +
      '<div class="section-head">' + icon("warning", 17) + " Komplikace</div>" +
      complicationsSummaryHtml() +
      "</section>" +
      '<section class="card card-pad note-card">' +
      '<div class="section-head">' + icon("note", 17) + "<span>Dnešek: " + esc(formatDate(state.visit.date)) + "</span></div>" +
      '<div class="note-plan"><strong>Naplánováno' + esc(planDayText) + ":</strong>" +
      (state.plan ? esc(state.plan) : " Předchozí epikríza plán neobsahuje.") +
      "</div>" +
      '<textarea class="note-textarea" id="visitNoteInput" placeholder="Dnešní epikríza / poznámky…">' +
      esc(state.visit.noteText) +
      "</textarea>" +
      '<div id="visitNoteStatus">' + visitNoteStatusHtml() + "</div>" +
      "</section>" +
      '<section class="card card-pad">' +
      '<div class="section-head">' + icon("clipboard", 17) + " Časová osa" + "</div>" +
      (days.length
        ? '<div class="timeline">' + timelineHtml(days) + "</div>"
        : '<p class="muted small">Časová osa není dostupná.</p>') +
      "</section>" +
      "</div>"
    );
  }
  // ---------------------------------------------------------------- login screen

  function authHtml() {
    return (
      '<div class="auth-wrap"><section class="card auth-card">' +
      '<h1 class="auth-title">Komplikace mezi řádky</h1>' +
      '<p class="auth-subtitle">Přihlášení do režimu vizity</p>' +
      '<form id="loginForm" class="stack" autocomplete="on">' +
      '<label class="field"><span>Uživatel</span>' +
      '<input class="input" id="loginName" name="login" autocomplete="username" autocapitalize="none" spellcheck="false" required></label>' +
      '<label class="field"><span>Heslo</span>' +
      '<input class="input" id="loginPassword" name="password" type="password" autocomplete="current-password" required></label>' +
      (state.authError ? '<div class="error" role="alert">' + esc(state.authError) + "</div>" : "") +
      '<button class="btn btn-primary btn-block" type="submit"' + (state.busy ? " disabled" : "") + ">" +
      (state.busy ? "Přihlašuji…" : "Přihlásit") +
      "</button></form>" +
      '<div class="server-line"><span>Server:</span><code>' + esc(state.apiBase) + "</code>" +
      '<button class="link-btn" type="button" data-action="open-settings">změnit</button></div>' +
      "</section></div>"
    );
  }

  // ---------------------------------------------------------------- modal

  function openSettings() {
    closeDoctorMenu();
    // Close the Android soft keyboard before showing the dialog. Auto-focusing
    // the URL field inside the dialog made the fixed overlay resize badly on
    // small Waydroid windows.
    if (document.activeElement && typeof document.activeElement.blur === "function") {
      document.activeElement.blur();
    }
    var root = $("modal-root");
    if (!root) return;
    root.innerHTML =
      '<div class="modal-backdrop" data-action="close-modal-backdrop">' +
      '<div class="modal" role="dialog" aria-modal="true" aria-labelledby="settingsTitle">' +
      '<h2 class="modal-title" id="settingsTitle">Adresa serveru</h2>' +
      '<p class="modal-subtitle">Aplikace volá API přímo na tomto serveru. Změna adresy vás odhlásí.</p>' +
      '<form id="settingsForm" class="stack">' +
      '<label class="field"><span>URL backendu</span>' +
      '<input class="input" id="apiBaseInput" inputmode="url" autocapitalize="none" spellcheck="false" value="' + esc(state.apiBase) + '" placeholder="http://192.168.240.1:8000" required></label>' +
      '<div id="settingsError"></div>' +
      '<p class="hint">Waydroid: <code>http://192.168.240.1:8000</code><br>' +
      "Android emulátor: <code>http://10.0.2.2:8000</code><br>" +
      "Telefon v síti: <code>http://&lt;IP počítače&gt;:8000</code></p>" +
      '<div class="modal-actions">' +
      '<button class="btn btn-secondary" type="button" data-action="reset-settings">Výchozí</button>' +
      '<button class="btn btn-secondary" type="button" data-action="close-modal">Zrušit</button>' +
      '<button class="btn btn-primary" type="submit">Uložit</button>' +
      "</div></form></div></div>";
  }

  function closeModal() {
    var root = $("modal-root");
    if (root) root.innerHTML = "";
  }

  function saveSettings(value) {
    var base = normalizeBase(value);
    var errorEl = $("settingsError");
    if (!/^https?:\/\/[^/\s]+/i.test(base)) {
      if (errorEl) errorEl.innerHTML = '<div class="error">Zadejte adresu ve tvaru http://server:port.</div>';
      return;
    }
    var changed = base !== state.apiBase;
    state.apiBase = base;
    localStorage.setItem(API_KEY, base);
    closeModal();
    if (changed) {
      clearAuth();
      state.authError = "Server změněn. Přihlaste se znovu.";
      state.screen = "login";
      renderTopbar();
      render();
      showToast("Adresa serveru uložena.");
    } else {
      showToast("Adresa serveru je beze změny.");
    }
  }

  // ---------------------------------------------------------------- render

  function render() {
    var view = $("view");
    if (!view) return;
    if (state.screen === "login") view.innerHTML = authHtml();
    else if (state.screen === "rooms") {
      view.innerHTML = roomsHtml();
      renderRoomsList();
    } else if (state.screen === "patient") {
      view.innerHTML = patientHtml();
    } else if (state.screen === "visit") {
      view.innerHTML = visitHtml();
    }
    renderTopbar();
  }

  function showRooms() {
    state.patientSeq += 1;
    state.screen = "rooms";
    state.patient = null;
    state.patientError = null;
    state.loadingPatient = false;
    renderTopbar();
    render();
    if (!state.roomsLoaded && !state.roomsLoading) loadRooms();
  }

  window.appBack = function () {
    if ($("doctorMenu") && !$("doctorMenu").hidden) {
      closeDoctorMenu();
      return true;
    }
    if ($("modal-root") && $("modal-root").innerHTML) {
      closeModal();
      return true;
    }
    if (state.screen === "visit") {
      backFromVisit();
      return true;
    }
    if (state.screen === "patient") {
      showRooms();
      return true;
    }
    return false;
  };

  function backFromVisit() {
    var v = state.visit;
    if (v.timer) {
      clearTimeout(v.timer);
      v.timer = null;
    }
    if (v.status === "dirty" || v.status === "saving" || v.status === "error") {
      saveVisitNote();
    }
    state.screen = "patient";
    renderTopbar();
    render();
    window.scrollTo(0, 0);
  }

  // ---------------------------------------------------------------- events

  document.addEventListener("click", function (event) {
    var menu = $("doctorMenu");
    var wrap = $("doctorWrap");
    if (menu && !menu.hidden && wrap && !wrap.contains(event.target)) closeDoctorMenu();

    var target = event.target.closest("[data-action]");
    if (!target) return;
    var action = target.getAttribute("data-action");
    if (action === "toggle-doctor-menu") {
      toggleDoctorMenu();
    } else if (action === "logout") {
      logout();
    } else if (action === "open-patient") {
      openPatient(target.getAttribute("data-id"));
    } else if (action === "back-rooms") {
      showRooms();
    } else if (action === "open-visit") {
      openVisit();
    } else if (action === "back-patient") {
      backFromVisit();
    } else if (action === "retry-rooms" || action === "refresh-rooms") {
      loadRooms();
    } else if (action === "retry-patient") {
      if (state.patientId) openPatient(state.patientId);
    } else if (action === "open-settings") {
      openSettings();
    } else if (action === "close-modal") {
      closeModal();
    } else if (action === "close-modal-backdrop") {
      if (event.target === target) closeModal();
    } else if (action === "reset-settings") {
      var input = $("apiBaseInput");
      if (input) input.value = defaultApiBase;
    }
  });

  document.addEventListener("input", function (event) {
    if (event.target && event.target.id === "patientSearch") onSearchInput(event.target.value);
    else if (event.target && event.target.id === "visitNoteInput") {
      state.visit.noteText = event.target.value;
      scheduleVisitNoteSave();
    }
  });

  document.addEventListener("blur", function (event) {
    if (event.target && event.target.id === "visitNoteInput" && (state.visit.status === "dirty" || state.visit.status === "error")) {
      if (state.visit.timer) {
        clearTimeout(state.visit.timer);
        state.visit.timer = null;
      }
      saveVisitNote();
    }
  }, true);

  document.addEventListener("submit", function (event) {
    if (event.target && event.target.id === "loginForm") {
      event.preventDefault();
      var loginName = $("loginName").value;
      var password = $("loginPassword").value;
      if (loginName && password) login(loginName, password);
    } else if (event.target && event.target.id === "settingsForm") {
      event.preventDefault();
      saveSettings($("apiBaseInput").value);
    }
  });

  document.addEventListener(
    "toggle",
    function (event) {
      var el = event.target;
      if (!el || el.tagName !== "DETAILS") return;
      var dayAttr = el.getAttribute("data-timeline-day");
      if (dayAttr != null && el.open) {
        ensureTimelineDay(Number(dayAttr));
      }
    },
    true
  );

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      closeDoctorMenu();
      closeModal();
    }
  });

  function init() {
    var logo = $("brandLogo");
    var fallback = $("brandFallback");
    if (logo) {
      var showLogo = function () {
        if (fallback) fallback.hidden = true;
        logo.hidden = false;
      };
      var showFallback = function () {
        logo.hidden = true;
        if (fallback) fallback.hidden = false;
      };
      logo.addEventListener("load", showLogo);
      logo.addEventListener("error", showFallback);
      // The image may already be cached/loaded before these listeners are set.
      if (logo.complete) {
        if (logo.naturalWidth > 0) showLogo();
        else showFallback();
      }
    }

    var brand = $("brandHome");
    if (brand)
      brand.addEventListener("click", function () {
        closeDoctorMenu();
        if (state.user) showRooms();
        else {
          state.screen = "login";
          renderTopbar();
          render();
        }
      });

    bootstrap();
  }

  init();
})();
