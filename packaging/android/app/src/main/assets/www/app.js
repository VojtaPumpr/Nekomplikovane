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
    listTab: "all", // all | favorites ("Moji pacienti")
    patients: [],
    favorites: [],
    favoritesLoading: false,
    favoriteBusy: {},
    removedFavorites: [],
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
    medication: null,
    medicationFor: null,
    consents: null,
    consentsLoading: false,
    // timeline UI state (kept across re-renders)
    openDays: {},
    expandedGroups: {},
    compsOpen: false,
    medicationFrom: "patient",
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
  var confirmPasteAction = null;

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

  function pluralDays(n) {
    if (n === 1) return "1 den";
    if (n >= 2 && n <= 4) return n + " dny";
    return n + " dní";
  }

  function initials(name) {
    var parts = String(name || "?").trim().split(/\s+/).filter(Boolean);
    // Drop leading academic titles ("MUDr.", "Bc.", "Ing.", …) and trailing
    // parentheticals, so the avatar shows the first letters of the actual name.
    while (parts.length > 1 && /^[a-zčřžýáíéěóúůďťňa-z.]+\.$/i.test(parts[0])) parts.shift();
    while (parts.length && parts[0].startsWith("(")) parts.shift();
    while (parts.length && parts[parts.length - 1].startsWith("(")) parts.pop();
    if (!parts.length) return "?";
    var first = parts[0][0];
    var last = parts.length > 1 ? parts[parts.length - 1][0] : "";
    return (first + last).toUpperCase();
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

  function isDoctor() {
    return !!(state.user && state.user.role === "doctor");
  }

  function compTone(c) {
    if (c.status === "confirmed" || c.status === "regraded" || c.status === "ai_certain") return "certain";
    return c.certainty === "certain" ? "certain" : "suspected";
  }

  function isPhysicianConfirmed(c) {
    return c.status === "confirmed" || c.status === "regraded";
  }

  function compGradeText(c) {
    var tone = compTone(c);
    if (tone === "certain" && c.grade) return c.grade;
    var candidates = c.grade_candidates && c.grade_candidates.length ? c.grade_candidates.join("/") : "—";
    return "susp. " + candidates;
  }

  function compStatusText(c) {
    if (c.status === "confirmed") return "Potvrzeno lékařem";
    if (c.status === "regraded") return "Upraveno lékařem";
    if (c.status === "rejected") return "Zamítnuto";
    return c.certainty === "certain" ? "Jistá" : "Suspektní";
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
      clock: '<path fill="currentColor" d="M12 2a10 10 0 1 0 0 20A10 10 0 0 0 12 2Zm0 2a8 8 0 1 1 0 16A8 8 0 0 1 12 4Zm-1 3v6l5 3-1 1.7-6-3.7V7h2Z"/>',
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

  function showToast(text, actionLabel, onAction, onTimeout) {
    var el = $("toast");
    if (!el) return;
    if (toastTimer) clearTimeout(toastTimer);
    el.hidden = false;
    el.innerHTML =
      "<span>" + esc(text) + "</span>" +
      (actionLabel ? '<button class="toast-action" type="button">' + esc(actionLabel) + "</button>" : "");
    if (actionLabel && onAction) {
      var btn = el.querySelector(".toast-action");
      if (btn) {
        btn.addEventListener("click", function () {
          el.hidden = true;
          if (toastTimer) clearTimeout(toastTimer);
          onAction();
        });
      }
    }
    toastTimer = setTimeout(function () {
      el.hidden = true;
      if (onTimeout) onTimeout();
    }, actionLabel ? 5000 : 2800);
  }

  // ---------------------------------------------------------------- demo mode

  var DEMO_BASE = "http://demo.local";

  var DEMO_PATIENTS = [
    { id: "syn-0015", name: "Valentová Simona",  birth_date: "1955-08-16", rc: "555816/8044", case_ids: ["enc-syn-0015"], room: "HPB 215", ward: null,  room_number: "215" },
    { id: "syn-0063", name: "Čermák David",      birth_date: "1940-01-16", rc: "400116/605",  case_ids: ["enc-syn-0063"], room: "HPB 207", ward: null,  room_number: "207" },
    { id: "syn-0073", name: "Křížová Gabriela",  birth_date: "1966-01-04", rc: "665104/9141", case_ids: ["enc-syn-0073"], room: "HPB 203", ward: null,  room_number: "203" },
    { id: "syn-0376", name: "Marešová Jarmila",  birth_date: "1948-12-04", rc: "486204/482",  case_ids: ["enc-syn-0376"], room: "HPB 210", ward: null,  room_number: "210" },
    { id: "syn-0047", name: "Kopecký Rudolf",    birth_date: "1957-06-08", rc: "570608/9675", case_ids: ["enc-syn-0047"], room: "ORIM 1",  ward: "JIP", room_number: "1"   },
  ];

  var DEMO_ENCOUNTERS = {
    "enc-syn-0015": { id: "enc-syn-0015", case_id: "enc-syn-0015", period_start: "2024-03-31", period_end: "2024-04-17", reason: "Chronická pankreatitida",      operation_name: "Pylorus šetřící pankreatoduodenektomie", is_current: false, op_date: "2024-04-02", analysis_state: "done", overall_grade: { grade: "none", status: "preliminary" } },
    "enc-syn-0063": { id: "enc-syn-0063", case_id: "enc-syn-0063", period_start: "2024-10-01", period_end: "2024-10-15", reason: "Karcinom hlavy pankreatu",      operation_name: "Pylorus šetřící pankreatoduodenektomie", is_current: false, op_date: "2024-10-02", analysis_state: "done", overall_grade: { grade: "II",   status: "preliminary" } },
    "enc-syn-0073": { id: "enc-syn-0073", case_id: "enc-syn-0073", period_start: "2024-03-28", period_end: "2024-04-06", reason: "Karcinom těla pankreatu",       operation_name: "Distální pankreatektomie se splenektomií", is_current: false, op_date: "2024-03-29", analysis_state: "done", overall_grade: { grade: "none", status: "preliminary" } },
    "enc-syn-0376": { id: "enc-syn-0376", case_id: "enc-syn-0376", period_start: "2023-12-28", period_end: "2024-01-12", reason: "Karcinom hlavy pankreatu",      operation_name: "Pylorus šetřící pankreatoduodenektomie", is_current: false, op_date: "2024-01-03", analysis_state: "done", overall_grade: { grade: "none", status: "preliminary" } },
    "enc-syn-0047": { id: "enc-syn-0047", case_id: "enc-syn-0047", period_start: "2023-01-09", period_end: null,          reason: "Karcinom hlavy pankreatu",      operation_name: "Pylorus šetřící pankreatoduodenektomie", is_current: true,  op_date: "2023-01-11", analysis_state: "done", overall_grade: { grade: "IVa",  status: "preliminary" } },
  };

  var DEMO_COMPLICATIONS = {
    "enc-syn-0015": { encounter_id: "enc-syn-0015", analysis: { id: "an-syn-0015", model: "gpt-oss-120b-local", created_at: "2026-11-29T00:43:58Z", status: "preliminary" }, overall_grade: { grade: "none", status: "preliminary" }, complications: [], rejected: [] },
    "enc-syn-0063": { encounter_id: "enc-syn-0063", analysis: { id: "an-syn-0063", model: "gpt-oss-120b-local", created_at: "2026-11-29T01:12:34Z", status: "preliminary" }, overall_grade: { grade: "II", status: "preliminary" }, complications: [
      { id: "C1", encounter_id: "enc-syn-0063", description: "postoperační anémie vyžadující transfuzi", grade: "II", ai_grade_candidates: ["II"], grade_candidates: ["II"], status: "ai_certain", certainty: "certain", support: 0.8, day: 2, complication_quotes: [
        { citation_id: "cit-1", text: "Po transfuzi Hb 71 g/l, stabilní, bez známek krvácení.", document_id: "DocumentReference/doc-9373ae5c-764f-5263-a7f2-7b72bf26509b", document_type: "INP.Epikriza", day: 2, relative_time: "D+2 05:29", start: 383, end: 437 }
      ], intervention_quotes: [], removed_quotes: [], history: [], can_undo: false, confirmation_revoked: false },
      { id: "C2", encounter_id: "enc-syn-0063", description: "hypokalémie a hypomagnezémie, substituce elektrolytů", grade: "I", ai_grade_candidates: ["I"], grade_candidates: ["I"], status: "ai_certain", certainty: "certain", support: 1.0, day: 3, complication_quotes: [
        { citation_id: "cit-2", text: "Laboratorně hypokalémie 2,9 mmol/l a hypomagnezémie, zahájena substituce KCl i.v. a Mg.", document_id: "DocumentReference/doc-f14041c5-1c1d-5cf5-8bb9-cc4ee76643fe", document_type: "INP.Epikriza", day: 3, relative_time: "D+3 05:05", start: 459, end: 546 },
        { citation_id: "cit-3", text: "Ionty se upravují, K 2,9 mmol/l, pokračuje substituce p.o.", document_id: "DocumentReference/doc-18efcfa0-1597-55ab-90d3-e36bf66bc920", document_type: "INP.Epikriza", day: 4, relative_time: "D+4 05:23", start: 405, end: 463 }
      ], intervention_quotes: [], removed_quotes: [], history: [], can_undo: false, confirmation_revoked: false }
    ], rejected: [] },
    "enc-syn-0073": { encounter_id: "enc-syn-0073", analysis: { id: "an-syn-0073", model: "gpt-oss-120b-local", created_at: "2026-11-29T01:35:11Z", status: "preliminary" }, overall_grade: { grade: "none", status: "preliminary" }, complications: [], rejected: [] },
    "enc-syn-0376": { encounter_id: "enc-syn-0376", analysis: { id: "an-syn-0376", model: "gpt-oss-120b-local", created_at: "2026-11-29T01:58:42Z", status: "preliminary" }, overall_grade: { grade: "none", status: "preliminary" }, complications: [], rejected: [] },
    "enc-syn-0047": { encounter_id: "enc-syn-0047", analysis: { id: "an-syn-0047", model: "gpt-oss-120b-local", created_at: "2026-11-29T02:21:07Z", status: "preliminary" }, overall_grade: { grade: "IVa", status: "preliminary" }, complications: [
      { id: "C1", encounter_id: "enc-syn-0047", description: "pneumonie a respirační selhání vyžadující intubaci a ventilaci", grade: "IVa", ai_grade_candidates: ["IVa"], grade_candidates: ["IVa"], status: "ai_certain", certainty: "certain", support: 1.0, day: 5, complication_quotes: [
        { citation_id: "cit-1", text: "Příjem na ORIM 16. 1. 2023: Progrese dušnosti, SpO2 90 % i přes HFNO, RTG oboustranné infiltráty. Překlad na ORIM, intubace a UPV, ATB eskalace (Meronem + Vancomycin).", document_id: "DocumentReference/doc-38c989aa-7332-5ec4-9830-840dc3cb5fb5", document_type: "INP.PrijmaciZprava", day: 5, relative_time: "D+5 14:20", start: 0, end: 167 },
        { citation_id: "cit-4", text: "SpO2 90 % i přes HFNO", document_id: "DocumentReference/doc-38c989aa-7332-5ec4-9830-840dc3cb5fb5", document_type: "INP.PrijmaciZprava", day: 5, relative_time: "D+5 14:20", start: 47, end: 68 }
      ], intervention_quotes: [
        { citation_id: "cit-2", text: "intubace a UPV", document_id: "DocumentReference/doc-38c989aa-7332-5ec4-9830-840dc3cb5fb5", document_type: "INP.PrijmaciZprava", day: 5, relative_time: "D+5 14:20", start: 115, end: 129 },
        { citation_id: "cit-3", text: "ATB eskalace (Meronem + Vancomycin)", document_id: "DocumentReference/doc-38c989aa-7332-5ec4-9830-840dc3cb5fb5", document_type: "INP.PrijmaciZprava", day: 5, relative_time: "D+5 14:20", start: 131, end: 166 }
      ], removed_quotes: [], history: [], can_undo: false, confirmation_revoked: false },
      { id: "C2", encounter_id: "enc-syn-0047", description: "infekce rány s hnisavým výtokem", grade: "II", ai_grade_candidates: ["II"], grade_candidates: ["II"], status: "ai_suspected", certainty: "suspected", support: 0.6, day: 8, complication_quotes: [
        { citation_id: "cit-5", text: "Rána v okolí zarudlá, z horního pólu hnisavá sekrece, rozpuštěna kožní sutura, stěr na kultivaci, zahájena ATB (Unasyn 3 g i.v. á 8 h).", document_id: "DocumentReference/doc-f11457fb-4824-5984-8b10-fc2d4202ba12", document_type: "INP.Epikriza", day: 8, relative_time: "D+8 06:09", start: 530, end: 665 },
        { citation_id: "cit-8", text: "Rána otevřená, převazy, spodina se čistí, kultivačně S. aureus, ATB dle citlivosti.", document_id: "DocumentReference/doc-3156bf87-dc2f-5680-b1fb-fd12e9335788", document_type: "INP.Epikriza", day: 9, relative_time: "D+9 05:58", start: 539, end: 622 }
      ], intervention_quotes: [], removed_quotes: [], history: [], can_undo: false, confirmation_revoked: false }
    ], rejected: [] },
  };

  var DEMO_DOCS = {
    'doc-9373ae5c-764f-5263-a7f2-7b72bf26509b': { id: 'DocumentReference/doc-9373ae5c-764f-5263-a7f2-7b72bf26509b', encounter_id: 'enc-syn-0063', document_type: 'INP.Epikriza', document_type_label: 'Epikriza', relative_time: 'D+2 05:29', day: 2, text: 'EPIKRÍZA: D+2\nZákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]\n\nDg. souhrn:\nArteriální hypertenze\nICHS, st.p. PCI\nDepresivní porucha\nSt.p. LCHCE\n\nEpikríza:\nSubj. bez větších změn. Obj.: afebrilní, oběhově stabilní, dýchání čisté bilat., břicho měkké, klidné, peristaltika přítomna, rána klidná.\nBT 2387/1193, diuréza 1299 ml, z drénů 92 a 102 ml serózní sekrece.\nPo transfuzi Hb 71 g/l, stabilní, bez známek krvácení.\n\nEPIKRÍZA: D+0 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: JIP. Plán: mobilizace, RHB, postupná perorální zátěž.', note: null, metadata: {}, highlights: [{ citation_id: 'cit-1', start: 375, end: 429, kind: 'complication', tone: 'certain' }] },
    'doc-f14041c5-1c1d-5cf5-8bb9-cc4ee76643fe': { id: 'DocumentReference/doc-f14041c5-1c1d-5cf5-8bb9-cc4ee76643fe', encounter_id: 'enc-syn-0063', document_type: 'INP.Epikriza', document_type_label: 'Epikriza', relative_time: 'D+3 05:05', day: 3, text: 'EPIKRÍZA: D+3\nZákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]\n\nDg. souhrn:\nArteriální hypertenze\nICHS, st.p. PCI\nDepresivní porucha\nSt.p. LCHCE\n\nEpikríza:\nSubj. udává bolesti břicha. Obj.: febrilní, oběhově stabilní, dýchání čisté bilat., břicho měkké, citlivé v okolí rány, peristaltika přítomna, rána bez sekrece.\nBT 2988/2430, diuréza 1096 ml, z drénů 20 a 11 ml serózní sekrece.\nPo transfuzi Hb 88 g/l, stabilní, bez známek krvácení.\nLaboratorně hypokalémie 2,9 mmol/l a hypomagnezémie, zahájena substituce KCl i.v. a Mg.\nPacient udává nauzeu, bez zvracení, bez nutnosti terapie.\n\nEPIKRÍZA: D+0 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: překlad na standardní oddělení.', note: null, metadata: {}, highlights: [{ citation_id: 'cit-2', start: 451, end: 538, kind: 'complication', tone: 'certain' }] },
    'doc-18efcfa0-1597-55ab-90d3-e36bf66bc920': { id: 'DocumentReference/doc-18efcfa0-1597-55ab-90d3-e36bf66bc920', encounter_id: 'enc-syn-0063', document_type: 'INP.Epikriza', document_type_label: 'Epikriza', relative_time: 'D+4 05:23', day: 4, text: 'EPIKRÍZA: D+4\nZákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]\n\nDg. souhrn:\nArteriální hypertenze\nICHS, st.p. PCI\nDepresivní porucha\nSt.p. LCHCE\n\nEpikríza:\nSubj. cítí se slabší. Obj.: febrilní, oběhově stabilní, dýchání bazálně oslabené, břicho mírně meteoristické, peristaltika přítomna, rána hojí se.\nBT 2789/2509, diuréza 1484 ml, z drénů 141 a 115 ml serózní sekrece.\nHb stabilní.\nIonty se upravují, K 2,9 mmol/l, pokračuje substituce p.o.\n\nEPIKRÍZA: D+0 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: nadále sledování, RHB.', note: null, metadata: {}, highlights: [{ citation_id: 'cit-3', start: 397, end: 455, kind: 'complication', tone: 'certain' }] },
    'doc-38c989aa-7332-5ec4-9830-840dc3cb5fb5': { id: 'DocumentReference/doc-38c989aa-7332-5ec4-9830-840dc3cb5fb5', encounter_id: 'enc-syn-0047', document_type: 'INP.PrijmaciZprava', document_type_label: 'Přijímací zpráva', relative_time: 'D+5 14:20', day: 5, text: 'Příjem na ORIM D+5: Progrese dušnosti, SpO2 90 % i přes HFNO, RTG oboustranné infiltráty. Překlad na ORIM, intubace a UPV, ATB eskalace (Meronem + Vancomycin).', note: null, metadata: {}, highlights: [{ citation_id: 'cit-1', start: 0, end: 159, kind: 'complication', tone: 'certain' }, { citation_id: 'cit-4', start: 39, end: 60, kind: 'complication', tone: 'certain' }, { citation_id: 'cit-2', start: 107, end: 121, kind: 'intervention', tone: 'certain' }, { citation_id: 'cit-3', start: 123, end: 158, kind: 'intervention', tone: 'certain' }] },
    'doc-f11457fb-4824-5984-8b10-fc2d4202ba12': { id: 'DocumentReference/doc-f11457fb-4824-5984-8b10-fc2d4202ba12', encounter_id: 'enc-syn-0047', document_type: 'INP.Epikriza', document_type_label: 'Epikriza', relative_time: 'D+8 06:09', day: 8, text: 'EPIKRÍZA: D+8\nZákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]\n\nDg. souhrn:\nArteriální hypertenze\nDiabetes mellitus 2. typu na PAD\nHyperlipoproteinémie\nBenigní hyperplazie prostaty\nObezita\n\nEpikríza:\nSubj. bez větších změn. Obj.: afebrilní, na monitoraci, dýchání čisté bilat., břicho mírně meteoristické, peristaltika přítomna, rána bez sekrece.\nBT 2292/2567, diuréza 1620 ml, z drénů 23 a 86 ml serózní sekrece.\nORIM: na UPV, FiO2 0,5, oběhově stabilní bez vazopresorů, diuréza zachovaná. ATB dle kultivace.\nRána v okolí zarudlá, z horního pólu hnisavá sekrece, rozpuštěna kožní sutura, stěr na kultivaci, zahájena ATB (Unasyn 3 g i.v. á 8 h).\n\nEPIKRÍZA: D+0 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: ORIM. Plán: terapie beze změn.', note: null, metadata: {}, highlights: [{ citation_id: 'cit-5', start: 522, end: 657, kind: 'complication', tone: 'certain' }] },
    'doc-3156bf87-dc2f-5680-b1fb-fd12e9335788': { id: 'DocumentReference/doc-3156bf87-dc2f-5680-b1fb-fd12e9335788', encounter_id: 'enc-syn-0047', document_type: 'INP.Epikriza', document_type_label: 'Epikriza', relative_time: 'D+9 05:58', day: 9, text: 'EPIKRÍZA: D+9\nZákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]\n\nDg. souhrn:\nArteriální hypertenze\nDiabetes mellitus 2. typu na PAD\nHyperlipoproteinémie\nBenigní hyperplazie prostaty\nObezita\n\nEpikríza:\nSubj. bez větších změn. Obj.: afebrilní, na monitoraci, dýchání čisté bilat., břicho měkké, citlivé v okolí rány, peristaltika přítomna, rána bez sekrece.\nBT 2983/2296, diuréza 2347 ml, z drénů 124 a 90 ml serózní sekrece.\nORIM: na UPV, FiO2 0,4, oběhově stabilní bez vazopresorů, diuréza zachovaná. ATB dle kultivace.\nRána otevřená, převazy, spodina se čistí, kultivačně S. aureus, ATB dle citlivosti.\n\nEPIKRÍZA: D+0 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: ORIM. Plán: terapie beze změn.', note: null, metadata: {}, highlights: [{ citation_id: 'cit-8', start: 531, end: 614, kind: 'complication', tone: 'certain' }] },
  };

  var DEMO_TIMELINES = {
    'enc-syn-0015': { encounter_id: 'enc-syn-0015', admission_day: -2, operation_day: 0, discharge_day: 15, period_start: '2024-03-31', period_end: '2024-04-17', op_date: '2024-04-02', days: [{ day: -2, is_admission: true, is_operation: false, is_discharge: false, complication_tone: null, complication_quote: null, summary: 'Příjem před operací', document_types: ['INP.PrijmaciZprava'] }, { day: 0, is_admission: false, is_operation: true, is_discharge: false, complication_tone: null, complication_quote: null, summary: 'Pylorus šetřící pankreatoduodenektomie', document_types: ['OPE.Protokol'] }, { day: 1, is_admission: false, is_operation: false, is_discharge: false, complication_tone: null, complication_quote: null, summary: null, document_types: ['INP.Epikriza'] }, { day: 15, is_admission: false, is_operation: false, is_discharge: true, complication_tone: null, complication_quote: null, summary: 'Propuštění do domácí péče', document_types: ['INP.Propousteci'] }] },
    'enc-syn-0063': { encounter_id: 'enc-syn-0063', admission_day: -1, operation_day: 0, discharge_day: 13, period_start: '2024-10-01', period_end: '2024-10-15', op_date: '2024-10-02', days: [{ day: -1, is_admission: true, is_operation: false, is_discharge: false, complication_tone: null, complication_quote: null, summary: 'Příjem před operací', document_types: ['INP.PrijmaciZprava'] }, { day: 0, is_admission: false, is_operation: true, is_discharge: false, complication_tone: null, complication_quote: null, summary: 'Pylorus šetřící pankreatoduodenektomie', document_types: ['OPE.Protokol'] }, { day: 1, is_admission: false, is_operation: false, is_discharge: false, complication_tone: null, complication_quote: null, summary: null, document_types: ['INP.Epikriza'] }, { day: 2, is_admission: false, is_operation: false, is_discharge: false, complication_tone: 'certain', complication_quote: 'Po transfuzi Hb 71 g/l, stabilní, bez známek krvácení.', summary: null, document_types: ['INP.Epikriza'] }, { day: 3, is_admission: false, is_operation: false, is_discharge: false, complication_tone: 'certain', complication_quote: 'Laboratorně hypokalémie 2,9 mmol/l, zahájena substituce.', summary: null, document_types: ['INP.Epikriza'] }, { day: 4, is_admission: false, is_operation: false, is_discharge: false, complication_tone: null, complication_quote: null, summary: null, document_types: ['INP.Epikriza'] }, { day: 13, is_admission: false, is_operation: false, is_discharge: true, complication_tone: null, complication_quote: null, summary: 'Propuštění do domácí péče', document_types: ['INP.Propousteci'] }] },
    'enc-syn-0073': { encounter_id: 'enc-syn-0073', admission_day: -1, operation_day: 0, discharge_day: 8, period_start: '2024-03-28', period_end: '2024-04-06', op_date: '2024-03-29', days: [{ day: -1, is_admission: true, is_operation: false, is_discharge: false, complication_tone: null, complication_quote: null, summary: 'Příjem před operací', document_types: ['INP.PrijmaciZprava'] }, { day: 0, is_admission: false, is_operation: true, is_discharge: false, complication_tone: null, complication_quote: null, summary: 'Pylorus šetřící pankreatoduodenektomie', document_types: ['OPE.Protokol'] }, { day: 1, is_admission: false, is_operation: false, is_discharge: false, complication_tone: null, complication_quote: null, summary: null, document_types: ['INP.Epikriza'] }, { day: 8, is_admission: false, is_operation: false, is_discharge: true, complication_tone: null, complication_quote: null, summary: 'Propuštění do domácí péče', document_types: ['INP.Propousteci'] }] },
    'enc-syn-0376': { encounter_id: 'enc-syn-0376', admission_day: -6, operation_day: 0, discharge_day: 9, period_start: '2023-12-28', period_end: '2024-01-12', op_date: '2024-01-03', days: [{ day: -6, is_admission: true, is_operation: false, is_discharge: false, complication_tone: null, complication_quote: null, summary: 'Příjem před operací', document_types: ['INP.PrijmaciZprava'] }, { day: 0, is_admission: false, is_operation: true, is_discharge: false, complication_tone: null, complication_quote: null, summary: 'Pylorus šetřící pankreatoduodenektomie', document_types: ['OPE.Protokol'] }, { day: 1, is_admission: false, is_operation: false, is_discharge: false, complication_tone: null, complication_quote: null, summary: null, document_types: ['INP.Epikriza'] }, { day: 9, is_admission: false, is_operation: false, is_discharge: true, complication_tone: null, complication_quote: null, summary: 'Propuštění do domácí péče', document_types: ['INP.Propousteci'] }] },
    'enc-syn-0047': { encounter_id: 'enc-syn-0047', admission_day: -2, operation_day: 0, discharge_day: null, period_start: '2023-01-09', period_end: null, op_date: '2023-01-11', days: [{ day: -2, is_admission: true, is_operation: false, is_discharge: false, complication_tone: null, complication_quote: null, summary: 'Příjem před operací', document_types: ['INP.PrijmaciZprava'] }, { day: 0, is_admission: false, is_operation: true, is_discharge: false, complication_tone: null, complication_quote: null, summary: 'Pylorus šetřící pankreatoduodenektomie', document_types: ['OPE.Protokol'] }, { day: 5, is_admission: false, is_operation: false, is_discharge: false, complication_tone: 'certain', complication_quote: 'Příjem na ORIM D+5: Progrese dušnosti, SpO2 90 % i přes HFNO, intubace a UPV.', summary: null, document_types: ['INP.PrijmaciZprava'] }, { day: 8, is_admission: false, is_operation: false, is_discharge: false, complication_tone: 'suspected', complication_quote: 'Rána v okolí zarudlá, z horního pólu hnisavá sekrece.', summary: null, document_types: ['INP.Epikriza'] }, { day: 9, is_admission: false, is_operation: false, is_discharge: false, complication_tone: null, complication_quote: null, summary: null, document_types: ['INP.Epikriza'] }] },
  };

  var DEMO_MEDICATION = {
    'enc-syn-0015': { encounter_id: 'enc-syn-0015', analysis_state: 'done', items: [{ id: 'm-1', name: 'cefazolin', dose: '2 g i.v.', phase: 'perioperative', category: 'antibiotic', quote: null }, { id: 'm-2', name: 'LMWH', dose: null, phase: 'preoperative', category: 'anticoagulant', quote: null }, { id: 'm-3', name: 'LMWH', dose: null, phase: 'postoperative', category: 'anticoagulant', quote: null }, { id: 'm-4', name: 'somatostatin', dose: null, phase: 'postoperative', category: 'other', quote: null }, { id: 'm-5', name: 'insulin', dose: null, phase: 'postoperative', category: 'other', quote: null }, { id: 'm-6', name: 'Lozap', dose: '50 mg 1-0-0', phase: 'preoperative', category: 'other', quote: null }, { id: 'm-7', name: 'Rosuvastatin', dose: '10 mg 0-0-1', phase: 'preoperative', category: 'other', quote: null }, { id: 'm-8', name: 'KREON 25000', dose: '1-1-1 k jídlu', phase: 'discharge', category: 'other', quote: null }, { id: 'm-9', name: 'PANCREOLAN', dose: '1-1-1', phase: 'discharge', category: 'other', quote: null }, { id: 'm-10', name: 'PPI', dose: null, phase: 'discharge', category: 'other', quote: null }], allergies: [{ substance: 'jód', reaction: 'kopřivka', quote: null }], adverse_effects: [] },
    'enc-syn-0063': { encounter_id: 'enc-syn-0063', analysis_state: 'done', items: [{ id: 'm-1', name: 'cefazolin', dose: '2 g i.v.', phase: 'perioperative', category: 'antibiotic', quote: null }, { id: 'm-2', name: 'LMWH', dose: null, phase: 'preoperative', category: 'anticoagulant', quote: null }, { id: 'm-3', name: 'LMWH', dose: null, phase: 'postoperative', category: 'anticoagulant', quote: null }, { id: 'm-4', name: 'somatostatin', dose: null, phase: 'postoperative', category: 'other', quote: null }, { id: 'm-5', name: 'KCl', dose: null, phase: 'postoperative', category: 'other', quote: null }, { id: 'm-6', name: 'Mg', dose: null, phase: 'postoperative', category: 'other', quote: null }, { id: 'm-7', name: 'Concor', dose: '5 mg 1-0-0', phase: 'preoperative', category: 'other', quote: null }, { id: 'm-8', name: 'ASA', dose: '100 mg 1-0-0', phase: 'preoperative', category: 'antiplatelet', quote: null }, { id: 'm-9', name: 'Sertralin', dose: '50 mg 1-0-0', phase: 'preoperative', category: 'other', quote: null }, { id: 'm-10', name: 'CLEXANE', dose: '0-0-1 s.c.', phase: 'discharge', category: 'anticoagulant', quote: null }, { id: 'm-11', name: 'CONTROLOC 40MG', dose: '1-0-0', phase: 'discharge', category: 'other', quote: null }, { id: 'm-12', name: 'Kreon', dose: null, phase: 'discharge', category: 'other', quote: null }], allergies: [], adverse_effects: [] },
    'enc-syn-0073': { encounter_id: 'enc-syn-0073', analysis_state: 'done', items: [{ id: 'm-1', name: 'cefazolin', dose: '2 g i.v.', phase: 'perioperative', category: 'antibiotic', quote: null }, { id: 'm-2', name: 'LMWH', dose: null, phase: 'preoperative', category: 'anticoagulant', quote: null }, { id: 'm-3', name: 'LMWH', dose: null, phase: 'postoperative', category: 'anticoagulant', quote: null }, { id: 'm-4', name: 'CONTROLOC 40MG', dose: '1-0-0', phase: 'discharge', category: 'other', quote: null }, { id: 'm-5', name: 'LMWH', dose: null, phase: 'discharge', category: 'anticoagulant', quote: null }, { id: 'm-6', name: 'Kreon', dose: null, phase: 'discharge', category: 'other', quote: null }, { id: 'm-7', name: 'PPI', dose: null, phase: 'discharge', category: 'other', quote: null }], allergies: [], adverse_effects: [] },
    'enc-syn-0376': { encounter_id: 'enc-syn-0376', analysis_state: 'done', items: [{ id: 'm-1', name: 'cefazolin', dose: '2 g i.v.', phase: 'perioperative', category: 'antibiotic', quote: null }, { id: 'm-2', name: 'LMWH', dose: null, phase: 'preoperative', category: 'anticoagulant', quote: null }, { id: 'm-3', name: 'LMWH', dose: null, phase: 'postoperative', category: 'anticoagulant', quote: null }, { id: 'm-4', name: 'analgetika', dose: null, phase: 'postoperative', category: 'analgesic', quote: null }, { id: 'm-5', name: 'somatostatin', dose: null, phase: 'postoperative', category: 'other', quote: null }, { id: 'm-6', name: 'Atorvastatin', dose: '20 mg 0-0-1', phase: 'preoperative', category: 'other', quote: null }, { id: 'm-7', name: 'CONTROLOC 40MG', dose: '1-0-0', phase: 'discharge', category: 'other', quote: null }, { id: 'm-8', name: 'KREON 25000', dose: '1-1-1 k jídlu', phase: 'discharge', category: 'other', quote: null }, { id: 'm-9', name: 'Kreon', dose: null, phase: 'discharge', category: 'other', quote: null }, { id: 'm-10', name: 'PPI', dose: null, phase: 'discharge', category: 'other', quote: null }], allergies: [{ substance: 'PNC', reaction: 'exantém', quote: null }], adverse_effects: [] },
    'enc-syn-0047': { encounter_id: 'enc-syn-0047', analysis_state: 'done', items: [{ id: 'm-1', name: 'cefazolin', dose: '2 g i.v.', phase: 'perioperative', category: 'antibiotic', quote: null }, { id: 'm-2', name: 'LMWH', dose: null, phase: 'preoperative', category: 'anticoagulant', quote: null }, { id: 'm-3', name: 'Meronem', dose: null, phase: 'postoperative', category: 'antibiotic', quote: null }, { id: 'm-4', name: 'Vancomycin', dose: null, phase: 'postoperative', category: 'antibiotic', quote: null }, { id: 'm-5', name: 'Unasyn', dose: '3 g i.v. á 8 h', phase: 'postoperative', category: 'antibiotic', quote: null }, { id: 'm-6', name: 'somatostatin', dose: null, phase: 'postoperative', category: 'other', quote: null }, { id: 'm-7', name: 'Amlodipin', dose: '5 mg 1-0-0', phase: 'preoperative', category: 'other', quote: null }, { id: 'm-8', name: 'Metformin', dose: '850 mg 1-0-1', phase: 'preoperative', category: 'other', quote: null }, { id: 'm-9', name: 'Atorvastatin', dose: '20 mg 0-0-1', phase: 'preoperative', category: 'other', quote: null }, { id: 'm-10', name: 'Tamsulosin', dose: '0,4 mg 0-0-1', phase: 'preoperative', category: 'other', quote: null }, { id: 'm-11', name: 'NOVALGIN', dose: 'dle potřeby max. 4x denně', phase: 'discharge', category: 'analgesic', quote: null }, { id: 'm-12', name: 'Kreon', dose: null, phase: 'discharge', category: 'other', quote: null }], allergies: [{ substance: 'Algifen', reaction: null, quote: null }], adverse_effects: [] },
  };

  // in-memory favorites for the demo session; pre-seed the two interesting cases
  var demoFavorites = { "syn-0047": true, "syn-0063": true };

  function demoPatient(p) {
    return Object.assign({ is_favorite: !!demoFavorites[p.id] }, p);
  }

  function demoApi(path, options) {
    var method = (options && options.method) || "GET";
    // login
    if (method === "POST" && path === "/auth/login") {
      var body = options && options.body;
      if (!body || body.login !== "lekar" || body.password !== "demo")
        return Promise.reject(Object.assign(new Error("Nesprávné jméno nebo heslo."), { status: 401 }));
      return Promise.resolve({ access_token: "demo-token", token_type: "bearer", user: { id: "demo-lekar", login: "lekar", display_name: "MUDr. Demo Lékař", role: "doctor", patient_id: null } });
    }
    if (path === "/me") return Promise.resolve({ id: "demo-lekar", login: "lekar", display_name: "MUDr. Demo Lékař", role: "doctor", patient_id: null });
    // favorites list
    if (/^\/me\/favorites(\?|$)/.test(path)) {
      return Promise.resolve(DEMO_PATIENTS.filter(function (p) { return demoFavorites[p.id]; }).map(demoPatient));
    }
    // add / remove favorite
    var pFav = /^\/me\/favorites\/([^/?]+)/.exec(path);
    if (pFav) {
      var fid = decodeURIComponent(pFav[1]);
      if (method === "PUT") demoFavorites[fid] = true;
      else if (method === "DELETE") delete demoFavorites[fid];
      return Promise.resolve(null);
    }
    // patients list / search (/patients?with_room=true, /patients?with_room=true&q=…, /patients?q=…)
    if (/^\/patients(\?|$)/.test(path)) {
      var qs = path.indexOf("?") !== -1 ? path.slice(path.indexOf("?") + 1) : "";
      var qParam = new URLSearchParams(qs).get("q") || "";
      var q = fold(qParam);
      var hits = DEMO_PATIENTS.filter(function (p) { return !q || fold(p.name).indexOf(q) !== -1; });
      return Promise.resolve(hits.map(demoPatient));
    }
    // patient detail
    var pDetail = /^\/patients\/([^/]+)$/.exec(path);
    if (pDetail) {
      var pid = decodeURIComponent(pDetail[1]);
      var pat = DEMO_PATIENTS.find(function (p) { return p.id === pid; });
      if (!pat) return Promise.reject(Object.assign(new Error("Pacient nenalezen."), { status: 404 }));
      return Promise.resolve(Object.assign({ allergies: [], latest_epikriza_day: null, overall_grade: { grade: "none", status: "preliminary" } }, demoPatient(pat)));
    }
    // encounters
    var pEnc = /^\/patients\/([^/]+)\/encounters$/.exec(path);
    if (pEnc) {
      var epid = decodeURIComponent(pEnc[1]);
      var epat = DEMO_PATIENTS.find(function (p) { return p.id === epid; });
      if (!epat) return Promise.resolve([]);
      return Promise.resolve(epat.case_ids.map(function (eid) { return DEMO_ENCOUNTERS[eid]; }).filter(Boolean));
    }
    // complications
    var pComp = /^\/encounters\/([^/]+)\/complications$/.exec(path);
    if (pComp) {
      var ceid = decodeURIComponent(pComp[1]);
      return Promise.resolve(DEMO_COMPLICATIONS[ceid] || { encounter_id: ceid, analysis: null, overall_grade: { grade: "none", status: "preliminary" }, complications: [], rejected: [] });
    }
    // timeline
    var pTL = /^\/encounters\/([^/]+)\/timeline$/.exec(path);
    if (pTL) {
      var tleid = decodeURIComponent(pTL[1]);
      return Promise.resolve(DEMO_TIMELINES[tleid] || { encounter_id: tleid, admission_day: null, operation_day: 0, discharge_day: null, period_start: null, period_end: null, op_date: null, days: [] });
    }
    // review actions: confirm / reject / regrade / undo — mutate in-memory state
    var pReview = /^\/complications\/([^/]+)\/(confirm|reject|regrade|undo)$/.exec(path);
    if (pReview && method === "POST") {
      var compId = decodeURIComponent(pReview[1]), action = pReview[2];
      var body = (options && options.body) || {};
      Object.keys(DEMO_COMPLICATIONS).forEach(function (eid) {
        var bucket = DEMO_COMPLICATIONS[eid];
        var idx = bucket.complications.findIndex(function (c) { return c.id === compId; });
        if (idx === -1) return;
        var comp = Object.assign({}, bucket.complications[idx]);
        if (action === "confirm") { comp.status = "confirmed"; comp.can_undo = true; }
        else if (action === "reject") {
          bucket.complications = bucket.complications.filter(function (c) { return c.id !== compId; });
          bucket.rejected = bucket.rejected.concat([Object.assign({}, comp, { status: "rejected" })]);
          bucket.overall_grade = bucket.complications.length ? bucket.overall_grade : { grade: "none", status: "confirmed" };
          return;
        }
        else if (action === "regrade" && body.grade) { comp.grade = body.grade; comp.grade_candidates = [body.grade]; comp.status = "regraded"; comp.can_undo = true; }
        else if (action === "undo") { comp.status = "ai_certain"; comp.can_undo = false; }
        comp.history = (comp.history || []).concat([{ at: new Date().toISOString(), actor: "MUDr. Demo Lékař", action: action, grade: comp.grade }]);
        bucket.complications[idx] = comp;
      });
      return Promise.resolve(null);
    }
    // citation remove / restore
    var pCite = /^\/complications\/([^/]+)\/citations\/([^/]+)\/(remove|restore)$/.exec(path);
    if (pCite && method === "POST") return Promise.resolve(null);
    // consents, medication, daily-record, days, documents — return safe empty responses
    if (/\/consents$/.test(path)) return Promise.resolve([]);
    var pMed = /^\/encounters\/([^/]+)\/medication$/.exec(path);
    if (pMed) {
      var medEid = decodeURIComponent(pMed[1]);
      return Promise.resolve(DEMO_MEDICATION[medEid] || { encounter_id: medEid, analysis_state: "done", items: [], allergies: [], adverse_effects: [] });
    }
    if (/\/daily-record/.test(path)) {
      if (method === "PUT") return Promise.resolve({ encounter_id: "", date: "", day: 0, simulated: false, text: (options && options.body && options.body.text) || "", draft_updated_at: null, draft_updated_by: null, saved: null, saved_differs: false, previous: null, analysis_outdated: false });
      return Promise.resolve({ encounter_id: "", date: "", day: 0, simulated: false, text: "", draft_updated_at: null, draft_updated_by: null, saved: null, saved_differs: false, previous: null, analysis_outdated: false });
    }
    var pDayDetail = /^\/encounters\/([^/]+)\/days\/(-?\d+)$/.exec(path);
    if (pDayDetail) {
      var dayEid = decodeURIComponent(pDayDetail[1]), dayNum = Number(pDayDetail[2]);
      var dayComps = ((DEMO_COMPLICATIONS[dayEid] || {}).complications || []).filter(function (c) { return c.day === dayNum; });
      var dayDocs = Object.keys(DEMO_DOCS)
        .filter(function (did) { return DEMO_DOCS[did].encounter_id === dayEid && DEMO_DOCS[did].day === dayNum; })
        .map(function (did) { var d = DEMO_DOCS[did]; return { id: d.id, encounter_id: d.encounter_id, document_type: d.document_type, document_type_label: d.document_type_label, relative_time: d.relative_time, day: d.day }; });
      return Promise.resolve({ encounter_id: dayEid, day: dayNum, documents: dayDocs, complications: dayComps });
    }
    var pDoc = /^\/encounters\/([^/]+)\/documents\/(.+)$/.exec(path);
    if (pDoc) {
      var docRef = decodeURIComponent(pDoc[2]);
      var docShortId = docRef.replace(/^DocumentReference\//, "");
      var demoDoc = DEMO_DOCS[docShortId];
      if (demoDoc) return Promise.resolve(demoDoc);
      return Promise.resolve({ id: docRef, encounter_id: "", document_type: "", document_type_label: "", relative_time: null, day: null, text: null, note: null, metadata: {}, highlights: [] });
    }
    // ignore remaining write operations silently
    if (method !== "GET") return Promise.resolve(null);
    return Promise.reject(Object.assign(new Error("Demo: endpoint nenalezen: " + path), { status: 404 }));
  }

  // ---------------------------------------------------------------- API

  function ApiError(status, message) {
    this.status = status;
    this.message = message;
  }
  ApiError.prototype = Object.create(Error.prototype);

  async function api(path, options) {
    if (state.apiBase === DEMO_BASE) return demoApi(path, options);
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
    state.favorites = [];
    state.removedFavorites = [];
    state.listTab = "all";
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
    state.openDays = {};
    state.expandedGroups = {};
    state.plan = null;
    state.planDay = null;
    state.room = null;
    state.ward = null;
    state.roomNumber = null;
    state.complications = null;
    state.complicationsFor = null;
    state.medication = null;
    state.medicationFor = null;
    state.consents = null;
    state.consentsLoading = false;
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
      state.favorites = [];
      state.listTab = "all";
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
    var favorite = !!p.is_favorite;
    var doctor = isDoctor();
    var star = "";
    if (doctor) {
      star =
        '<button class="star-btn' + (favorite ? " on" : "") + '" type="button" data-action="toggle-favorite" data-id="' +
        esc(p.id) + '" aria-pressed="' + (favorite ? "true" : "false") + '" aria-label="' +
        (favorite ? "Odebrat z Moji pacienti" : "Přidat do Moji pacienti") + '" title="' +
        (favorite ? "Odebrat z Moji pacienti" : "Přidat do Moji pacienti") + '">' + icon("star", 18) + "</button>";
    } else if (favorite) {
      star = '<span class="patient-star" title="Můj pacient">' + icon("star", 16) + "</span>";
    }
    return (
      '<div class="patient-row" data-id="' + esc(p.id) + '">' +
      star +
      '<button class="patient-main-btn" type="button" data-action="open-patient" data-id="' + esc(p.id) + '">' +
      '<span class="patient-main">' +
      '<span class="patient-name">' + esc(p.name) + "</span>" +
      '<span class="patient-meta">' + esc(patientMeta(p)) + "</span>" +
      "</span>" +
      "</button>" +
      "</div>"
    );
  }

  function listTabsHtml() {
    if (!isDoctor()) return "";
    return (
      '<div class="list-tabs" role="tablist">' +
      '<button class="list-tab' + (state.listTab === "all" ? " active" : "") + '" type="button" role="tab" aria-selected="' +
      (state.listTab === "all" ? "true" : "false") + '" data-action="list-all">Všichni pacienti</button>' +
      '<button class="list-tab' + (state.listTab === "favorites" ? " active" : "") + '" type="button" role="tab" aria-selected="' +
      (state.listTab === "favorites" ? "true" : "false") + '" data-action="list-favorites">Moji pacienti' +
      ' <span class="tab-count" id="favCount">' + state.favorites.length + "</span></button>" +
      "</div>"
    );
  }

  function matchesPatient(p, term) {
    var q = fold(term);
    if (!q) return true;
    return (
      fold(p.name).indexOf(q) !== -1 ||
      fold(p.id).indexOf(q) !== -1 ||
      fold(p.rc || "").replace(/\//g, "").indexOf(q.replace(/\//g, "")) !== -1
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
      'placeholder="Vyhledat pacienta…" aria-label="Vyhledat pacienta" autocomplete="off" value="' +
      esc(state.query) +
      '">' +
      "</div>" +
      listTabsHtml() +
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
      var prefix = state.listTab === "favorites" ? "Moji pacienti: " : "";
      count.textContent = prefix + pluralPatients(state.patients.length) + " · " + wards.length + " oddělení";
    }

    if (!wards.length) {
      var empty = state.listTab === "favorites" && !state.query.trim()
        ? "Zatím žádní pacienti v Moji pacienti."
        : state.query.trim().length >= 2 ? "Nic nenalezeno." : "Žádní pacienti.";
      list.innerHTML = '<div class="card empty">' + empty + "</div>";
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
    var seq = state.searchSeq;
    try {
      var term = state.query.trim();
      var data;
      if (state.listTab === "favorites" && isDoctor()) {
        data = (await api("/me/favorites?with_room=true")) || [];
        if (seq !== state.searchSeq) return;
        state.favorites = data.slice();
        state.patients = term ? data.filter(function (p) { return matchesPatient(p, term); }) : data;
      } else {
        var path = "/patients?with_room=true" + (term.length >= 2 ? "&q=" + encodeURIComponent(term) : "");
        data = (await api(path)) || [];
        if (seq !== state.searchSeq) return;
        state.patients = data;
      }
      state.roomsLoaded = true;
      if (isDoctor() && state.listTab === "all") loadFavorites();
    } catch (err) {
      if (seq !== state.searchSeq) return;
      state.roomsError = err.message;
    } finally {
      state.roomsLoading = false;
      if (seq === state.searchSeq) {
        updateFavoritesTab();
        renderRoomsList();
      }
    }
  }

  async function loadFavorites() {
    if (!isDoctor()) return;
    state.favoritesLoading = true;
    try {
      state.favorites = (await api("/me/favorites?with_room=true")) || [];
    } catch (ignored) {
      /* count only; the list itself still works */
    } finally {
      state.favoritesLoading = false;
      updateFavoritesTab();
    }
  }

  function updateFavoritesTab() {
    var el = $("favCount");
    if (el) el.textContent = String(state.favorites.length);
  }

  function setListTab(tab) {
    if (state.listTab === tab) return;
    state.listTab = tab;
    state.query = "";
    state.patients = [];
    state.favorites = [];
    state.removedFavorites = [];
    state.roomsLoaded = false;
    var search = $("patientSearch");
    if (search) search.value = "";
    render();
    loadRooms();
  }

  async function addFavoriteBack(patient) {
    if (!patient) return;
    try {
      await api("/me/favorites/" + encodeURIComponent(patient.id), { method: "PUT" });
    } catch (err) {
      showToast("Nepodařilo se vrátit: " + err.message);
      return;
    }
    state.patients.forEach(function (p) {
      if (p.id === patient.id) p.is_favorite = true;
    });
    if (state.patient && state.patient.id === patient.id) state.patient.is_favorite = true;
    if (!state.favorites.some(function (p) { return p.id === patient.id; })) {
      state.favorites.push(Object.assign({}, patient, { is_favorite: true }));
    }
    if (state.listTab === "favorites" && !state.patients.some(function (p) { return p.id === patient.id; })) {
      state.patients.push(Object.assign({}, patient, { is_favorite: true }));
    }
    updateFavoritesTab();
    renderRoomsList();
  }

  async function undoFavoriteRemovals() {
    var queue = state.removedFavorites.slice();
    state.removedFavorites = [];
    for (var i = 0; i < queue.length; i += 1) {
      await addFavoriteBack(queue[i]);
    }
    if (queue.length === 1) showToast("Vrácen do Moji pacienti");
    else if (queue.length > 1) showToast("Vráceni do Moji pacienti (" + queue.length + ")");
  }

  async function toggleFavorite(patientId) {
    if (!isDoctor() || state.favoriteBusy[patientId]) return;
    var patient =
      state.patients.filter(function (p) { return p.id === patientId; })[0] ||
      state.favorites.filter(function (p) { return p.id === patientId; })[0] ||
      (state.patient && state.patient.id === patientId ? state.patient : null);
    var add = !(patient && patient.is_favorite);
    state.favoriteBusy[patientId] = true;
    try {
      await api("/me/favorites/" + encodeURIComponent(patientId), { method: add ? "PUT" : "DELETE" });
      state.patients.forEach(function (p) {
        if (p.id === patientId) p.is_favorite = add;
      });
      if (state.patient && state.patient.id === patientId) state.patient.is_favorite = add;
      if (add) {
        state.removedFavorites = [];
        if (patient && !state.favorites.some(function (p) { return p.id === patientId; })) {
          state.favorites.push(Object.assign({}, patient, { is_favorite: true }));
        }
        showToast("Přidán do Moji pacienti");
      } else {
        state.favorites = state.favorites.filter(function (p) { return p.id !== patientId; });
        if (state.listTab === "favorites") {
          state.patients = state.patients.filter(function (p) { return p.id !== patientId; });
        }
        var removed = patient ? Object.assign({}, patient, { is_favorite: false }) : null;
        if (state.screen === "rooms") {
          // On the patient list the doctor may have un-starred several patients in
          // a row, so one "Vrátit" offers to restore them all.
          if (removed) state.removedFavorites.push(removed);
          var label = state.removedFavorites.length > 1
            ? "Odebráno " + state.removedFavorites.length + " z Moji pacienti"
            : "Odebrán z Moji pacienti";
          showToast(label, "Vrátit", function () {
            undoFavoriteRemovals();
          }, function () {
            state.removedFavorites = [];
          });
        } else {
          // On the patient detail the star stays right there – a plain message is enough.
          showToast("Odebrán z Moji pacienti");
        }
      }
      updateFavoritesTab();
      renderRoomsList();
      if (state.screen === "patient") render();
    } catch (err) {
      showToast("Nepodařilo se upravit Moji pacienti: " + err.message);
    } finally {
      delete state.favoriteBusy[patientId];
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
      var data;
      if (state.listTab === "favorites" && isDoctor()) {
        if (!state.favorites.length && !state.favoritesLoading) await loadFavorites();
        data = term ? state.favorites.filter(function (p) { return matchesPatient(p, term); }) : state.favorites.slice();
      } else {
        var path =
          term.length >= 2
            ? "/patients?with_room=true&q=" + encodeURIComponent(term)
            : "/patients?with_room=true";
        data = (await api(path)) || [];
      }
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
    state.openDays = {};
    state.expandedGroups = {};
    state.plan = null;
    state.planDay = null;
    state.room = null;
    state.ward = null;
    state.roomNumber = null;
    state.complications = null;
    state.complicationsFor = null;
    state.medication = null;
    state.medicationFor = null;
    state.consents = null;
    state.consentsLoading = false;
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
          api("/encounters/" + encodeURIComponent(current) + "/medication").catch(function () {
            return null;
          }),
        ]);
        if (seq !== state.patientSeq) return;
        state.timeline = loaded[0];
        state.complications = loaded[1];
        state.complicationsFor = current;
        state.medication = loaded[2];
        state.medicationFor = current;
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

  // Split ORIGINAL document text at citation offsets so overlapping highlights can be
  // rendered. Mirrors frontend/src/core/domain/highlight.ts (offsets come from the backend).
  function splitByHighlights(text, highlights) {
    var valid = (highlights || []).filter(function (h) {
      return h.start >= 0 && h.end <= text.length && h.end > h.start;
    });
    var cuts = { 0: true };
    cuts[text.length] = true;
    valid.forEach(function (h) {
      cuts[h.start] = true;
      cuts[h.end] = true;
    });
    var points = Object.keys(cuts).map(Number).sort(function (a, b) { return a - b; });
    var out = [];
    for (var i = 0; i < points.length - 1; i += 1) {
      var start = points[i];
      var end = points[i + 1];
      if (end <= start) continue;
      out.push({
        start: start,
        end: end,
        text: text.slice(start, end),
        highlights: valid.filter(function (h) { return h.start <= start && h.end >= end; }),
      });
    }
    return out;
  }

  function highlightClass(h) {
    return "hl-" + h.kind + "-" + h.tone;
  }

  /** Original document text with citation highlights (complication = background, intervention = underline). */
  function documentTextHtml(doc, focusCitationId, fallbackStart, fallbackEnd) {
    var text = doc.text || "";
    var highlights = (doc.highlights || []).slice();
    var focusId = focusCitationId || null;
    if (
      focusId &&
      !highlights.some(function (h) { return h.citation_id === focusId; }) &&
      fallbackEnd != null &&
      Number(fallbackEnd) > Number(fallbackStart)
    ) {
      var s = Math.max(0, Math.min(Number(fallbackStart) || 0, text.length));
      var e = Math.max(s, Math.min(Number(fallbackEnd), text.length));
      if (e > s) {
        // Prefer an existing highlight over the exact same span (e.g. a medication quote).
        var same = highlights.filter(function (h) { return h.start === s && h.end === e; })[0];
        if (same) focusId = same.citation_id;
        else highlights.push({ start: s, end: e, kind: "complication", tone: "certain", citation_id: focusId });
      }
    }
    return splitByHighlights(text, highlights)
      .map(function (p) {
        if (!p.highlights.length) return esc(p.text);
        var main =
          p.highlights.filter(function (h) { return h.kind === "complication"; })[0] || p.highlights[0];
        var ids = p.highlights.map(function (h) { return h.citation_id; }).join(" ");
        var focused = focusId && p.highlights.some(function (h) { return h.citation_id === focusId; });
        return (
          '<mark data-citation-ids="' + esc(ids) + '" class="' + highlightClass(main) + (focused ? " hl-focus" : "") + '">' +
          esc(p.text) + "</mark>"
        );
      })
      .join("");
  }

  // Compact summary of source metadata for documents without an attachment.
  var DOC_META_KEYS = {
    "INP.HospZprava": [["DTPrijeti", "Přijetí"], ["DTPropusteni", "Propuštění"], ["DTOperace", "Operace"],
      ["DGPrijeti", "Dg. příjmu"], ["DGOperace", "Dg. operace"], ["DGZakladni", "Zákl. dg."]],
    "RIS.Vysetreni": [["NazevVysetreni", "Vyšetření"], ["DatumVysetreni", "Datum"], ["KodVysetreni", "Kód"], ["CisloZadanky", "Žádanka"]],
    "RIS.Zadanka": [["NazevVysetreni", "Vyšetření"], ["CisloZadanky", "Žádanka"]],
    "LAB.Zadanka": [["DTOdberu", "Odběr"], ["DGH", "Dg."]],
    "AMB.Karta": [["DTPrvni", "Od"], ["DTPosledni", "Do"]],
    "RCP.Hlavicka": [["DG", "Dg."], ["Typ", "Typ"]],
    "RCP.Lek": [["LekNazev", "Lék"], ["Davkovani", "Dávkování"], ["ATC", "ATC"], ["PocetBaleni", "Balení"], ["Uhrada", "Úhrada"]],
  };

  function metadataLine(d) {
    var meta = d.metadata || {};
    var keys = DOC_META_KEYS[d.document_type];
    if (!keys) {
      var all = Object.keys(meta).filter(function (k) { return meta[k]; });
      if (!all.length) return "";
      return all.map(function (k) { return "<strong>" + esc(k) + ":</strong> " + esc(meta[k]); }).join(" · ");
    }
    var parts = [];
    keys.forEach(function (pair) {
      if (meta[pair[0]]) parts.push("<strong>" + pair[1] + ":</strong> " + esc(meta[pair[0]]));
    });
    return parts.join(" · ");
  }

  function dayDocsHtml(docs) {
    return docs
      .map(function (d) {
        var meta = d.text ? "" : metadataLine(d);
        return (
          '<div class="doc">' +
          '<div class="doc-head"><span>' + esc(d.document_type_label || d.document_type) + "</span>" +
          '<span class="doc-time">' + esc(relText(d.relative_time)) + "</span></div>" +
          (d.text
            ? '<div class="doc-text">' + documentTextHtml(d, null) + "</div>"
            : meta
              ? '<p class="doc-meta">' + meta + "</p>"
              : '<p class="doc-note">' + esc(d.note || "Dokument nemá text.") + "</p>") +
          "</div>"
        );
      })
      .join("");
  }

  var REASONS = [
    { code: "not_a_complication", label: "Nejde o komplikaci" },
    { code: "planned_care", label: "Plánovaná péče" },
    { code: "wrong_day", label: "Špatný den" },
    { code: "wrong_severity", label: "Špatná závažnost" },
    { code: "missed_information", label: "AI přehlédla informaci" },
    { code: "other", label: "Jiný důvod" },
  ];
  var GRADES = ["I", "II", "IIIa", "IIIb", "IVa", "IVb", "V"];
  var HISTORY_LABELS = {
    ai_proposal: "Návrh AI",
    confirm: "Potvrzeno",
    reject: "Zamítnuto",
    regrade: "Změna stupně",
    undo: "Vráceno",
    remove_citation: "Citace odebrána jako nerelevantní",
    restore_citation: "Citace obnovena",
  };

  function reasonLabel(code) {
    var found = REASONS.filter(function (r) { return r.code === code; })[0];
    return found ? found.label : code;
  }

  function citationButton(q) {
    return (
      '<button class="citation-link" type="button" data-action="open-citation" ' +
      'data-doc="' + esc(q.document_id) + '" data-day="' + esc(q.day == null ? "" : q.day) + '" ' +
      'data-start="' + esc(q.start) + '" data-end="' + esc(q.end) + '" data-citation="' + esc(q.citation_id) + '" ' +
      'data-label="' + esc((q.document_type || "") + (q.relative_time ? " " + relText(q.relative_time) : "")) + '">' +
      "„" + esc(q.text) + "“</button>"
    );
  }

  // Complication evidence and its treatment in one list; a citation used for both is shown once
  // (same rule as frontend/src/core/domain/grades.ts complicationQuotes).
  function compQuotes(c) {
    var seen = {};
    var out = [];
    (c.complication_quotes || []).concat(c.intervention_quotes || []).forEach(function (q, i) {
      var span = q.document_id + ":" + q.start + ":" + q.end;
      if (seen["c" + q.citation_id] || seen["s" + span]) return;
      seen["c" + q.citation_id] = seen["s" + span] = true;
      out.push({ q: q, i: i });
    });
    out.sort(function (a, b) {
      var da = a.q.day == null ? Infinity : a.q.day;
      var db = b.q.day == null ? Infinity : b.q.day;
      if (da !== db) return da - db;
      return a.q.document_id === b.q.document_id ? a.q.start - b.q.start : a.i - b.i;
    });
    return out.map(function (x) { return x.q; });
  }

  // citations of a complication grouped by day (as the web table: one line per day)
  function compQuotesByDay(c) {
    var groups = [];
    compQuotes(c).forEach(function (q) {
      var day = q.day == null ? c.day : q.day;
      var g = groups.filter(function (x) { return x.day === day; })[0];
      if (g) g.quotes.push(q);
      else groups.push({ day: day, quotes: [q] });
    });
    groups.sort(function (a, b) { return a.day - b.day; });
    return groups;
  }

  function quoteDaysHtml(label, c) {
    var groups = compQuotesByDay(c);
    if (!groups.length) return "";
    var body = groups
      .map(function (g) {
        return (
          '<div class="comp-quote-day" data-day="' + esc(g.day) + '"><span class="comp-quote-daylabel">' + esc(dayLabel(g.day)) + "</span>" +
          '<div class="comp-quote-daylines">' + quoteLinesHtml(g.quotes, c) + "</div></div>"
        );
      })
      .join("");
    return '<div class="comp-quote-group"><div class="comp-quote-label">' + esc(label) + "</div>" + body + "</div>";
  }

  function quoteGroupHtml(label, quotes, c) {
    if (!quotes || !quotes.length) return "";
    return '<div class="comp-quote-group"><div class="comp-quote-label">' + esc(label) + "</div>" + quoteLinesHtml(quotes, c) + "</div>";
  }

  function quoteLinesHtml(quotes, c) {
    return quotes
      .map(function (q) {
        var remove =
          isDoctor() && c.status !== "rejected"
            ? ' <button class="cite-remove" type="button" data-action="remove-citation" data-id="' + esc(c.id) +
              '" data-citation="' + esc(q.citation_id) + '" aria-label="Odebrat citaci jako nerelevantní" title="Odebrat citaci jako nerelevantní">×</button>'
            : "";
        return '<div class="comp-quote-line">' + citationButton(q) + remove + "</div>";
      })
      .join("");
  }

  function compCardHtml(c) {
    var tone = compTone(c);
    var gradeClass = tone === "certain" ? "chip-grade-certain" : "chip-grade-suspected";
    var confirmed = isPhysicianConfirmed(c);
    var actions = [];
    var decision = "";
    if (isDoctor() && c.status !== "rejected") {
      if (!confirmed || c.confirmation_revoked) {
        if (c.confirmation_revoked) decision = '<p class="comp-revoked">Citace změněny – potvrďte znovu</p>';
        actions.push('<button class="btn btn-primary btn-sm" type="button" data-action="comp-confirm" data-id="' + esc(c.id) + '">Potvrdit</button>');
        actions.push('<button class="btn btn-danger btn-sm" type="button" data-action="comp-reject" data-id="' + esc(c.id) + '">Zamítnout</button>');
        actions.push('<button class="btn btn-ghost btn-sm" type="button" data-action="comp-regrade" data-id="' + esc(c.id) + '">Upravit stupeň</button>');
      } else if (c.can_undo) {
        actions.push('<button class="btn btn-ghost btn-sm" type="button" data-action="comp-undo" data-id="' + esc(c.id) + '">Odvolat</button>');
      }
    }
    if (isDoctor() && c.history && c.history.length) {
      actions.push('<button class="btn btn-ghost btn-sm" type="button" data-action="comp-history" data-id="' + esc(c.id) + '" aria-label="Historie">' + icon("clock", 14) + '</button>');
    }

    var removed = "";
    if (isDoctor() && c.removed_quotes && c.removed_quotes.length) {
      removed =
        '<details class="removed-quotes"><summary>Odebrané citace (' + c.removed_quotes.length + ")</summary><ul>" +
        c.removed_quotes
          .map(function (q) {
            return (
              "<li><s>" + esc(q.text) + "</s> " +
              '<button class="link-btn" type="button" data-action="restore-citation" data-id="' + esc(c.id) +
              '" data-citation="' + esc(q.citation_id) + '">Obnovit</button></li>'
            );
          })
          .join("") +
        "</ul></details>";
    }

    return (
      '<div class="comp-mini" data-tone="' + tone + '" data-status="' + esc(c.status) + '" data-comp-id="' + esc(c.id) + '">' +
      '<div class="comp-mini-head"><span class="chip ' + gradeClass + '">' + esc(compGradeText(c)) + "</span>" +
      "<span>" + esc(dayLabel(c.day)) + "</span><span>" + esc(compStatusText(c)) + "</span></div>" +
      '<p class="comp-mini-text">' + esc(c.description) + "</p>" +
      quoteDaysHtml("Komplikace a jejich intervence", c) +
      removed +
      (confirmed ? '<p class="comp-confirmed">' + icon("check", 14) + " Potvrzeno lékařem</p>" : "") +
      decision +
      (actions.length ? '<div class="comp-actions">' + actions.join("") + "</div>" : "") +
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
    var comps = (detail.complications || []).map(compCardHtml);
    if (comps.length) parts.push(comps.join(""));
    var docs = detail.documents || [];
    if (docs.length) parts.push(dayDocsHtml(docs));
    if (!parts.length) return '<p class="muted small">Žádné záznamy.</p>';
    return parts.join("");
  }

  function timelineDayTitle(d) {
    if (d.complication_course) return { title: "Průběh komplikace", text: d.complication_quote || null };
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

  function timelineDayHtml(d) {
    var tone = d.complication_tone ? ' data-tone="' + d.complication_tone + '"' : "";
    var info = timelineDayTitle(d);
    return (
      '<details class="tl-day"' + tone + (state.openDays[d.day] ? " open" : "") + ' data-timeline-day="' + esc(d.day) + '">' +
      '<summary class="tl-row">' +
      '<span class="tl-label">' + esc(dayLabel(d.day)) + "</span>" +
      '<span class="tl-icon">' + timelineDayIcon(d) + "</span>" +
      '<span class="tl-main"><strong>' + esc(info.title) + "</strong>" +
      (info.text ? ' <span class="tl-sub">– ' + esc(info.text) + "</span>" : "") + "</span>" +
      '<span class="tl-chev">' + icon("chevron", 16) + "</span>" +
      "</summary>" +
      '<div class="tl-body" id="tlBody-' + esc(d.day) + '">' + renderDayBody(d.day) + "</div>" +
      "</details>"
    );
  }

  var COLLAPSE_THRESHOLD = 10;

  // Mobile timeline: only Epikríza days and event days (admission, operation,
  // discharge, complication) are considered. Runs of quiet Epikríza days then
  // collapse into "… N dní" groups, exactly like the web app (a complication may
  // still be ongoing there, so the label does not claim "bez komplikací").
  function timelineDays(days) {
    return days.filter(function (d) {
      if (d.is_admission || d.is_operation || d.is_discharge || d.complication_tone != null) return true;
      return (d.document_types || []).some(function (t) {
        return fold(t).indexOf("epikr") !== -1;
      });
    });
  }

  function timelineRows(days) {
    var hospital = timelineDays(days).sort(function (a, b) {
      return a.day - b.day;
    });

    // neighbours = the nearest listed day before / after a complication day (as on the web),
    // not the calendar ±1 – a day without an Epikríza is not in the list
    var neighbours = {};
    hospital.forEach(function (d, i) {
      if (d.complication_tone == null) return;
      if (i > 0) neighbours[hospital[i - 1].day] = true;
      if (i < hospital.length - 1) neighbours[hospital[i + 1].day] = true;
    });
    function isEvent(d) {
      return d.is_admission || d.is_operation || d.is_discharge || d.complication_tone != null;
    }
    function alwaysVisible(d) {
      return isEvent(d) || !!neighbours[d.day];
    }
    var collapse = hospital.length > COLLAPSE_THRESHOLD;

    var asc = [];
    var run = [];
    function flush() {
      if (!run.length) return;
      var from = run[0].day;
      var to = run[run.length - 1].day;
      var key = "gap:" + from + ":" + to;
      var open = !!state.expandedGroups[key];
      if (open) {
        run.forEach(function (d) {
          asc.push({ kind: "day", day: d });
        });
      }
      asc.push({
        kind: "gap",
        key: key,
        count: run.length,
        open: open,
        label: "… " + pluralDays(run.length) + " (" + (from === to ? dayLabel(from) : dayLabel(from) + " až " + dayLabel(to)) + ")",
      });
      run = [];
    }
    hospital.forEach(function (d) {
      if (!collapse || alwaysVisible(d)) {
        flush();
        asc.push({ kind: "day", day: d });
      } else {
        run.push(d);
      }
    });
    flush();
    return asc.slice().reverse();
  }

  function timelineHtml(days) {
    return timelineRows(days)
      .map(function (row) {
        if (row.kind === "day") return timelineDayHtml(row.day);
        return (
          '<div class="tl-group">' +
          '<button class="tl-group-btn" type="button" data-action="toggle-tl-group" data-key="' + esc(row.key) + '" aria-expanded="' +
          (row.open ? "true" : "false") + '">' +
          '<span class="tl-group-chev' + (row.open ? " open" : "") + '">' + icon("chevron", 15) + "</span>" +
          "<span>" + esc(row.label) + "</span></button></div>"
        );
      })
      .join("");
  }

  function rerenderTimeline() {
    var el = document.querySelector(".timeline");
    if (el && state.timeline && state.timeline.days) el.innerHTML = timelineHtml(state.timeline.days);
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
    var out = [];
    if (!rows.length) {
      var st = data.analysis && data.analysis.state;
      if (st === "none") out.push('<p class="muted small">Analýza zatím neproběhla.</p>');
      else if (st === "queued" || st === "running") out.push('<p class="muted small">Analýza právě probíhá…</p>');
      else if (st === "failed") out.push('<p class="muted small">Analýza selhala.</p>');
      else out.push('<p class="muted small">Bez nalezených komplikací.</p>');
    } else {
      out.push(rows.map(compCardHtml).join(""));
    }
    var rejected = data.rejected || [];
    if (rejected.length) {
      out.push(
        '<details class="rejected-block"><summary>Zamítnuté návrhy (' + rejected.length + ")</summary><ul>" +
        rejected
          .map(function (c) {
            return (
              '<li><span>' + esc(dayLabel(c.day)) + " – <s>" +
              esc((c.complication_quotes && c.complication_quotes[0] && c.complication_quotes[0].text) || c.description) +
              "</s></span>" +
              (isDoctor() && c.can_undo
                ? ' <button class="btn btn-secondary btn-sm" type="button" data-action="comp-undo" data-id="' + esc(c.id) + '">Vrátit</button>'
                : "") +
              "</li>"
            );
          })
          .join("") +
        "</ul></details>"
      );
    }
    return out.join("");
  }

  var MED_PHASES = [
    { phase: "preoperative", label: "Předoperační" },
    { phase: "perioperative", label: "Perioperační (D0)" },
    { phase: "postoperative", label: "Pooperační" },
    { phase: "discharge", label: "Propouštěcí medikace" },
  ];

  function medItemHtml(m) {
    var name = m.name;
    if (m.quote) {
      name =
        '<button class="link-btn med-name" type="button" data-action="med-quote" data-doc="' +
        esc(m.quote.document_id) +
        '" data-start="' + esc(m.quote.start) + '" data-end="' + esc(m.quote.end) + '" data-label="' +
        esc((m.quote.document_type || "") + (m.quote.relative_time ? " " + relText(m.quote.relative_time) : "")) + '">' +
        esc(m.name) + "</button>";
    } else {
      name = "<strong>" + esc(m.name) + "</strong>";
    }
    var parts = [name];
    if (m.dose) parts.push(esc(m.dose));
    if (m.day != null) parts.push('<span class="muted">' + esc(dayLabel(m.day)) + "</span>");
    if (m.source === "eRecept") parts.push('<span class="chip chip-case med-erecept">eRecept</span>');
    return '<li class="med-item">' + parts.join(" ") + "</li>";
  }

  function medicationHtml() {
    var data = state.medication;
    if (!data) {
      return '<p class="muted small">Farmakoterapie není dostupná.</p>';
    }
    var out = [];
    if (data.analysis_state !== "done") {
      out.push('<p class="muted small">Analýza textu neproběhla – zobrazena jen medikace z eReceptu.</p>');
    }
    if (data.allergies && data.allergies.length) {
      out.push(
        '<div class="note-plan">' +
        "<strong>Alergie</strong>" +
        data.allergies
          .map(function (a) {
            var name = a.quote
              ? '<button class="link-btn" type="button" data-action="med-quote" data-doc="' + esc(a.quote.document_id) +
                '" data-start="' + esc(a.quote.start) + '" data-end="' + esc(a.quote.end) + '" data-label="' +
                esc((a.quote.document_type || "") + (a.quote.relative_time ? " " + relText(a.quote.relative_time) : "")) + '">' + esc(a.substance) + "</button>"
              : "<strong>" + esc(a.substance) + "</strong>";
            return name + (a.reaction ? " – " + esc(a.reaction) : "");
          })
          .join(" · ") +
        "</div>"
      );
    }
    MED_PHASES.forEach(function (ph) {
      var items = (data.items || []).filter(function (i) {
        return i.phase === ph.phase;
      });
      if (!items.length) return;
      out.push(
        '<details class="section med-phase" open>' +
        '<summary>' + icon("doc", 16) + "<span>" + esc(ph.label) + "</span>" +
        '<span class="summary-meta">' + items.length + "</span>" +
        '<span class="chev">' + icon("chevron", 15) + "</span></summary>" +
        '<div class="section-body">' +
        '<ul class="med-list">' + items.map(medItemHtml).join("") + "</ul>" +
        "</div></details>"
      );
    });
    return out.join("");
  }

  function updateMedicationBody() {
    var body = $("medCardBody");
    if (body) body.innerHTML = medicationHtml();
  }

  function medicationSectionHtml() {
    return (
      '<section class="card card-pad">' +
      '<div class="section-head">' + icon("lab", 17) + " Farmakoterapie" + "</div>" +
      '<div id="medCardBody">' + medicationHtml() + "</div>" +
      "</section>"
    );
  }

  function medicationTeaserHtml() {
    return (
      '<section class="card card-pad">' +
      '<button class="section-head-btn" type="button" data-action="open-medication">' +
      icon("lab", 17) + " Farmakoterapie" +
      '<span class="section-head-chev">' + icon("chevron", 14) + "</span>" +
      "</button>" +
      "</section>"
    );
  }

  function medicationScreenHtml() {
    var p = state.patient;
    var title = "Farmakoterapie" + (p ? " – " + p.name : "");
    return (
      '<div class="patient-nav">' +
      '<button class="back-btn" type="button" data-action="back-medication">' + icon("back", 17) + " Zpět</button>" +
      "</div>" +
      '<div class="stack">' +
      '<section class="card card-pad">' +
      '<div class="section-head">' + icon("lab", 17) + " " + esc(title) + "</div>" +
      '<div id="medCardBody">' + medicationHtml() + "</div>" +
      "</section>" +
      "</div>"
    );
  }

  function complicationsSectionHtml() {
    var inVisit = state.screen === "visit";
    var head = inVisit
      ? '<button class="section-head-btn" type="button" data-action="toggle-comps" aria-expanded="' + (state.compsOpen ? "true" : "false") + '">' +
        icon("warning", 17) + " Komplikace" +
        '<span class="section-head-chev' + (state.compsOpen ? " open" : "") + '">' + icon("chevron", 14) + "</span>" +
        "</button>"
      : '<div class="section-head">' + icon("warning", 17) + " Komplikace</div>";
    return (
      '<section class="card card-pad">' +
      head +
      (!inVisit || state.compsOpen ? complicationsSummaryHtml() : "") +
      "</section>"
    );
  }

  function attrValue(value) {
    return String(value == null ? "" : value).replace(/\\/g, "\\\\").replace(/"/g, '\\"');
  }

  /** Full original document with all citation highlights; the clicked citation is focused. */
  async function openDocument(docId, label, start, end, citationId) {
    var body = $("modal-root");
    if (!body || !state.currentEncounter) return;
    body.innerHTML =
      '<div class="modal-backdrop" data-action="close-modal-backdrop">' +
      '<div class="modal" role="dialog" aria-modal="true">' +
      '<h2 class="modal-title">' + esc(label || "Dokument") + "</h2>" +
      '<div class="modal-subtitle">' + loadingHtml("Načítám dokument…").replace(/<div class="loading">/, '<div class="loading" style="padding:10px 0">') + "</div>" +
      '<div class="modal-actions"><button class="btn btn-secondary" type="button" data-action="close-modal">Zavřít</button></div>' +
      "</div></div>";
    try {
      var doc = await api("/encounters/" + encodeURIComponent(state.currentEncounter) + "/documents/" + encodeURIComponent(docId));
      var meta = doc.text ? "" : metadataLine(doc);
      var content = doc.text
        ? '<div class="doc-text">' + documentTextHtml(doc, citationId, start, end) + "</div>"
        : meta
          ? '<p class="doc-meta">' + meta + "</p>"
          : "";
      var modal = body.querySelector(".modal");
      if (modal) {
        modal.innerHTML =
          '<h2 class="modal-title">' + esc(label || "Dokument") + "</h2>" +
          (content || '<p class="muted small">Dokument bez textu.</p>') +
          '<div class="modal-actions"><button class="btn btn-secondary" type="button" data-action="close-modal">Zavřít</button></div>';
        var focus = modal.querySelector(".hl-focus") || modal.querySelector("[data-citation-ids]");
        if (focus && focus.scrollIntoView) focus.scrollIntoView({ block: "center", behavior: "smooth" });
      }
    } catch (err) {
      var m = body.querySelector(".modal");
      if (m) {
        m.innerHTML =
          '<h2 class="modal-title">' + esc(label || "Dokument") + "</h2>" +
          '<div class="error">' + esc(err.message) + "</div>" +
          '<div class="modal-actions"><button class="btn btn-secondary" type="button" data-action="close-modal">Zavřít</button></div>';
      }
    }
  }

  /** Opens the day in the timeline and scrolls to the cited text (same as the web app); falls back to a document modal. */
  async function openCitation(day, docId, citationId, start, end, label) {
    if (day != null && day !== "" && state.timeline) {
      var dayNum = Number(day);
      state.openDays[dayNum] = true;
      if (!state.dayCache[String(dayNum)]) {
        try {
          await ensureDay(dayNum);
        } catch (err) {
          showToast(err.message);
          openDocument(docId, label, start, end, citationId);
          return;
        }
      }
      render();
      setTimeout(function () {
        var el = document.querySelector('[data-citation-ids~="' + attrValue(citationId) + '"]');
        if (el) {
          el.classList.add("hl-focus");
          if (el.scrollIntoView) el.scrollIntoView({ block: "center", behavior: "smooth" });
          return;
        }
        var dayEl = document.querySelector('.tl-day[data-timeline-day="' + dayNum + '"]');
        if (dayEl && dayEl.scrollIntoView) dayEl.scrollIntoView({ block: "start", behavior: "smooth" });
      }, 80);
      return;
    }
    openDocument(docId, label, start, end, citationId);
  }

  function patientHeaderHtml(p, compact) {
    var starBtn = "";
    if (isDoctor()) {
      var fav = !!p.is_favorite;
      starBtn =
        '<button class="star-btn detail-star' + (fav ? " on" : "") + '" type="button" data-action="toggle-favorite" data-id="' + esc(p.id) +
        '" aria-pressed="' + (fav ? "true" : "false") + '" aria-label="' +
        (fav ? "Odebrat z Moji pacienti" : "Přidat do Moji pacienti") + '" title="' +
        (fav ? "Odebrat z Moji pacienti" : "Přidat do Moji pacienti") + '">' + icon("star", 22) + "</button>";
    }
    var titleHtml = compact
      ? ""
      : '<div class="patient-title-row">' + starBtn + '<h1 class="patient-title">' + esc(p.name) + "</h1></div>";
    return (
      '<section class="card patient-head">' +
      titleHtml +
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
      '<span class="row">' +
      '<button class="btn btn-secondary btn-sm" type="button" data-action="open-consents">Souhlasy</button>' +
      '<button class="visit-btn" type="button" data-action="open-visit">' + icon("note", 15) + " Režim vizity</button>" +
      "</span>" +
      "</div>" +
      '<div class="stack">' +
      patientHeaderHtml(p, false) +
      '<section class="card card-pad"><strong class="primary">Důvod hospitalizace: </strong>' + esc(p.admission_reason || "neuvedeno") + "</section>" +
      complicationsSectionHtml() +
      medicationTeaserHtml() +
      '<section class="card card-pad">' +
      '<div class="section-head">' + icon("clipboard", 17) + " Časová osa" + "</div>" +
      (days.length
        ? '<div class="timeline">' + timelineHtml(days) + "</div>"
        : '<p class="muted small">Časová osa není dostupná.</p>') +
      "</section>" +
      previousEncountersHtml() +
      "</div>"
    );
  }

  /** Previous hospitalizations (read-only overview) – the mobile app shows the current one in full. */
  function previousEncountersHtml() {
    var previous = (state.encounters || []).filter(function (e) {
      return e.id !== state.currentEncounter;
    });
    if (!previous.length) return "";
    return (
      '<section class="card card-pad">' +
      '<div class="section-head">' + icon("calendar", 17) + " Předchozí hospitalizace (" + previous.length + ")</div>" +
      previous
        .map(function (e) {
          var stateText =
            e.analysis_state === "running" || e.analysis_state === "queued"
              ? "Analýza probíhá"
              : e.analysis_state === "failed"
                ? "Analýza selhala"
                : e.analysis_state === "none"
                  ? "Neanalyzováno"
                  : "";
          return (
            '<div class="encounter">' +
            '<div class="encounter-title">' + esc(e.case_id || "Hospitalizace") + "</div>" +
            '<div class="encounter-meta">' + esc(formatDate(e.period_start)) + " – " + esc(formatDate(e.period_end)) + "</div>" +
            (e.reason ? '<div class="encounter-reason">' + esc(e.reason) + "</div>" : "") +
            '<div class="row-wrap" style="margin-top:6px">' + gradeBadgeHtml(e.overall_grade) +
            (stateText ? '<span class="chip">' + esc(stateText) + "</span>" : "") + "</div>" +
            "</div>"
          );
        })
        .join("") +
      "</section>"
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
      day: null,
      simulated: false,
      previous: null,
      saved: null,
      savingDoc: false,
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
        // Today's record (documentation/denni_zaznam.md): the day of the hospitalization, the
        // draft (or the record already saved into the documentation) and yesterday's record.
        var rec = await api("/encounters/" + encodeURIComponent(state.currentEncounter) + "/daily-record");
        if (seq !== state.patientSeq) return;
        state.visit.date = rec.date || state.visit.date;
        state.visit.day = rec.day;
        state.visit.simulated = !!rec.simulated;
        state.visit.previous = rec.previous || null;
        state.visit.saved = rec.saved || null;
        if (state.visit.status === "idle" || state.visit.status === "loading") {
          state.visit.noteText = rec.text || "";
        }
      } catch (ignoredDaily) {
        // older server without /daily-record: plain visit note for the calendar today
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

  function canWriteRecord() {
    return !!(state.user && state.user.role === "doctor" && state.currentEncounter);
  }

  function dailyRecordHtml() {
    var v = state.visit;
    var out = "";
    if (canWriteRecord()) {
      out +=
        '<div class="note-actions">' +
        '<button type="button" class="btn btn-secondary" data-action="paste-yesterday"' + (v.previous ? "" : " disabled") + ">Vložit včerejší záznam</button>" +
        '<button type="button" class="btn btn-primary" data-action="save-daily"' + (v.savingDoc || v.loading ? " disabled" : "") + ">" +
        (v.savingDoc ? "Ukládám…" : v.saved ? "Uložit změny do dokumentace" : "Uložit do dokumentace") + "</button>" +
        "</div>";
    }
    if (v.previous) {
      out += '<p class="muted small">Včerejší záznam: ' + esc(v.previous.date ? formatDate(v.previous.date) : relDayLabel(v.previous.day)) +
        (v.previous.written_in_app ? " (zapsaný v aplikaci)" : " (epikríza z dokumentace)") + "</p>";
    }
    if (v.saved) {
      out += '<p class="note-status saved" id="dailySavedInfo">Uloženo do dokumentace' +
        (v.saved.saved_by ? " – " + esc(v.saved.saved_by) : "") +
        (v.saved.version && v.saved.version !== "1" ? " (verze " + esc(v.saved.version) + ")" : "") + "</p>";
    }
    return out;
  }

  function pasteYesterday() {
    var v = state.visit;
    if (!v.previous) return;
    var doPaste = function () {
      v.noteText = v.previous.text || "";
      var input = $("visitNoteInput");
      if (input) input.value = v.noteText;
      scheduleVisitNoteSave();
    };
    if (!v.noteText || !v.noteText.trim()) {
      doPaste();
      return;
    }
    // In-app confirmation instead of window.confirm – the WebView would show the
    // ugly native "The page at file:// says" dialog.
    var body = $("modal-root");
    if (!body) return;
    confirmPasteAction = doPaste;
    body.innerHTML = modalShell(
      "Vložit včerejší záznam",
      "Poznámka už obsahuje text. Nahradit ho včerejším záznamem?",
      "",
      '<button class="btn btn-secondary" type="button" data-action="close-modal">Zrušit</button>' +
        '<button class="btn btn-primary" type="button" data-action="paste-yesterday-confirm">Nahradit</button>'
    );
  }

  async function saveDailyRecord() {
    var v = state.visit;
    if (!canWriteRecord() || v.savingDoc) return;
    if (!v.noteText || !v.noteText.trim()) {
      showToast("Poznámka je prázdná – není co uložit.");
      return;
    }
    if (v.timer) {
      clearTimeout(v.timer);
      v.timer = null;
    }
    v.savingDoc = true;
    render();
    try {
      var rec = await api("/encounters/" + encodeURIComponent(state.currentEncounter) + "/daily-record", {
        method: "POST",
        body: { date: v.date, text: v.noteText },
      });
      v.saved = rec.saved || null;
      v.status = "saved";
      v.savingDoc = false;
      showToast("Záznam uložen do dokumentace");
      // the new day appears in the timeline
      try {
        state.timeline = await api("/encounters/" + encodeURIComponent(state.currentEncounter) + "/timeline");
      } catch (ignored) {}
      render();
    } catch (err) {
      v.savingDoc = false;
      render();
      showToast("Uložení se nezdařilo: " + err.message);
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
      '<div class="patient-title-row">' +
      (isDoctor()
        ? '<button class="star-btn detail-star' + (p.is_favorite ? " on" : "") + '" type="button" data-action="toggle-favorite" data-id="' + esc(p.id) +
          '" aria-label="' + (p.is_favorite ? "Odebrat z Moji pacienti" : "Přidat do Moji pacienti") + '">' + icon("star", 22) + "</button>"
        : "") +
      '<h1 class="patient-title">' + esc(p.name) + "</h1>" +
      "</div>" +
      '<div class="row-wrap">' + gradeBadgeHtml(p.overall_grade) + "</div>" +
      '<div class="patient-facts">' + patientFacts(p) + "</div>" +
      "</section>" +
      '<section class="card card-pad"><strong class="primary">Důvod hospitalizace: </strong>' + esc(p.admission_reason || "neuvedeno") + "</section>" +
      complicationsSectionHtml() +
      medicationTeaserHtml() +
      '<section class="card card-pad note-card">' +
      '<div class="section-head">' + icon("note", 17) + "<span>Dnešek: " + esc(formatDate(state.visit.date)) + "</span></div>" +
      '<div class="note-plan"><strong>Naplánováno' + esc(planDayText) + ":</strong>" +
      (state.plan ? esc(state.plan) : " Předchozí epikríza plán neobsahuje.") +
      "</div>" +
      '<textarea class="note-textarea" id="visitNoteInput" placeholder="Dnešní epikríza / poznámky…">' +
      esc(state.visit.noteText) +
      "</textarea>" +
      '<div id="visitNoteStatus">' + visitNoteStatusHtml() + "</div>" +
      '<div id="dailyRecord">' + dailyRecordHtml() + "</div>" +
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
      '<input class="input" id="loginName" name="login" autocomplete="username" autocapitalize="none" spellcheck="false" required' + (state.apiBase === DEMO_BASE ? ' value="lekar"' : '') + '></label>' +
      '<label class="field"><span>Heslo</span>' +
      '<input class="input" id="loginPassword" name="password" type="password" autocomplete="current-password" required' + (state.apiBase === DEMO_BASE ? ' value="demo"' : '') + '></label>' +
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
    confirmPasteAction = null;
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

  function formatDateTime(iso) {
    if (!iso) return "—";
    var m = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/.exec(String(iso));
    if (!m) return formatDate(iso);
    return Number(m[3]) + ". " + Number(m[2]) + ". " + m[1] + " " + m[4] + ":" + m[5];
  }

  var reviewBusy = false;

  function findComplication(id) {
    var groups = [];
    if (state.complications) {
      groups.push(state.complications.complications || []);
      groups.push(state.complications.rejected || []);
    }
    Object.keys(state.dayCache).forEach(function (key) {
      groups.push(state.dayCache[key].complications || []);
    });
    for (var i = 0; i < groups.length; i += 1) {
      for (var j = 0; j < groups[i].length; j += 1) {
        if (groups[i][j].id === id) return groups[i][j];
      }
    }
    return null;
  }

  async function postReview(c, suffix, body, successText) {
    if (!c || reviewBusy) return;
    reviewBusy = true;
    try {
      await api("/complications/" + encodeURIComponent(c.id) + "/" + suffix, {
        method: "POST",
        body: body,
      });
      closeModal();
      showToast(successText);
      await refreshEncounter();
    } catch (err) {
      showToast("Akce se nezdařila: " + err.message);
    } finally {
      reviewBusy = false;
    }
  }

  async function refreshEncounter() {
    if (!state.currentEncounter) return;
    var eid = encodeURIComponent(state.currentEncounter);
    var loaded = await Promise.all([
      api("/encounters/" + eid + "/complications").catch(function () { return null; }),
      api("/encounters/" + eid + "/timeline").catch(function () { return null; }),
    ]);
    if (loaded[0]) {
      state.complications = loaded[0];
      if (state.patient) state.patient.overall_grade = loaded[0].overall_grade;
    }
    if (loaded[1]) state.timeline = loaded[1];
    // Highlights and complication cards in expanded days must be refetched.
    state.dayCache = {};
    state.dayLoading = {};
    render();
    Object.keys(state.openDays).forEach(function (day) {
      if (state.openDays[day]) ensureTimelineDay(Number(day));
    });
  }

  function modalShell(title, subtitle, inner, footer) {
    return (
      '<div class="modal-backdrop" data-action="close-modal-backdrop">' +
      '<div class="modal" role="dialog" aria-modal="true">' +
      '<h2 class="modal-title">' + esc(title) + "</h2>" +
      (subtitle ? '<p class="modal-subtitle">' + subtitle + "</p>" : "") +
      inner +
      '<div class="modal-actions">' + footer + "</div>" +
      "</div></div>"
    );
  }

  function openConfirmDialog(c) {
    var candidates = c.grade_candidates || [];
    if (candidates.length <= 1) {
      postReview(c, "confirm", {}, "Komplikace potvrzena");
      return;
    }
    var body = $("modal-root");
    if (!body) return;
    body.innerHTML = modalShell(
      "Potvrdit komplikaci",
      "AI navrhla více stupňů (" + esc(candidates.join("/")) + "), typicky kvůli neuvedenému typu anestezie. Vyberte stupeň:",
      '<div class="row-wrap">' +
        candidates
          .map(function (g) {
            return '<button class="btn btn-secondary" type="button" data-action="confirm-grade" data-id="' + esc(c.id) + '" data-grade="' + esc(g) + '">' + esc(g) + "</button>";
          })
          .join("") +
        "</div>",
      '<button class="btn btn-secondary" type="button" data-action="close-modal">Zrušit</button>'
    );
  }

  function openRejectDialog(c) {
    var body = $("modal-root");
    if (!body) return;
    body.innerHTML = modalShell(
      "Zamítnout návrh komplikace",
      esc(dayLabel(c.day)) + " – „" + esc((c.complication_quotes && c.complication_quotes[0] && c.complication_quotes[0].text) || c.description) + "“",
      '<form id="compRejectForm" class="stack" data-id="' + esc(c.id) + '">' +
        '<label class="field"><span>Důvod</span><select class="input" id="compRejectReason">' +
        REASONS.map(function (r) { return '<option value="' + r.code + '">' + esc(r.label) + "</option>"; }).join("") +
        "</select></label>" +
        '<label class="field"><span>Poznámka (volitelně)</span><textarea class="input" id="compRejectText" rows="3"></textarea></label>' +
        '<div class="modal-actions">' +
        '<button class="btn btn-secondary" type="button" data-action="close-modal">Zrušit</button>' +
        '<button class="btn btn-danger" type="submit">Zamítnout</button>' +
        "</div></form>",
      ""
    );
  }

  function openRegradeDialog(c) {
    var body = $("modal-root");
    if (!body) return;
    var current = c.grade || (c.grade_candidates && c.grade_candidates[0]) || "I";
    body.innerHTML = modalShell(
      "Změnit stupeň Clavien–Dindo",
      "",
      '<form id="compRegradeForm" class="stack" data-id="' + esc(c.id) + '">' +
        '<label class="field"><span>Nový stupeň</span><select class="input" id="compRegradeGrade">' +
        GRADES.map(function (g) {
          return '<option value="' + g + '"' + (g === current ? " selected" : "") + ">" + g + "</option>";
        }).join("") +
        "</select></label>" +
        '<label class="field"><span>Důvod</span><select class="input" id="compRegradeReason">' +
        REASONS.map(function (r) {
          return '<option value="' + r.code + '"' + (r.code === "wrong_severity" ? " selected" : "") + ">" + esc(r.label) + "</option>";
        }).join("") +
        "</select></label>" +
        '<label class="field"><span>Poznámka (volitelně)</span><textarea class="input" id="compRegradeText" rows="3"></textarea></label>' +
        '<div class="modal-actions">' +
        '<button class="btn btn-secondary" type="button" data-action="close-modal">Zrušit</button>' +
        '<button class="btn btn-primary" type="submit">Uložit</button>' +
        "</div></form>",
      ""
    );
  }

  function openHistoryDialog(c) {
    var body = $("modal-root");
    if (!body) return;
    var items = c.history || [];
    body.innerHTML = modalShell(
      "Historie komplikace",
      "",
      items.length
        ? '<ol class="history-list">' +
          items
            .map(function (h) {
              return (
                '<li><div class="row-wrap"><strong>' + esc(HISTORY_LABELS[h.action] || h.action) +
                (h.grade ? " – " + esc(h.grade) : "") + "</strong><span class=\"muted small\">" + esc(formatDateTime(h.at)) + "</span></div>" +
                '<div class="muted small">' + esc(h.actor || "") + "</div>" +
                (h.reason_code ? '<div class="small">Důvod: ' + esc(reasonLabel(h.reason_code)) + (h.reason_text ? " – " + esc(h.reason_text) : "") + "</div>" : "") +
                (h.detail ? '<div class="muted small">' + esc(h.detail) + "</div>" : "") +
                "</li>"
              );
            })
            .join("") +
          "</ol>"
        : '<p class="muted small">Zatím žádná historie.</p>',
      '<button class="btn btn-secondary" type="button" data-action="close-modal">Zavřít</button>'
    );
  }

  async function openConsents() {
    if (!state.patientId) return;
    var body = $("modal-root");
    if (!body) return;
    body.innerHTML = modalShell(
      "Udělené souhlasy",
      "",
      loadingHtml("Načítám souhlasy…"),
      '<button class="btn btn-secondary" type="button" data-action="close-modal">Zavřít</button>'
    );
    try {
      var items = (await api("/patients/" + encodeURIComponent(state.patientId) + "/consents")) || [];
      var modal = body.querySelector(".modal");
      if (!modal) return;
      modal.innerHTML =
        '<h2 class="modal-title">Udělené souhlasy</h2>' +
        (items.length
          ? '<ul class="consent-list">' +
            items
              .map(function (c) {
                return (
                  "<li><strong>" + esc(c.title) + "</strong>" +
                  '<div class="muted small">' + esc(formatDate(c.date)) + " · " + esc(c.status || "") + "</div></li>"
                );
              })
              .join("") +
            "</ul>"
          : '<p class="muted small">Žádné záznamy o souhlasech.</p>') +
        '<div class="modal-actions"><button class="btn btn-secondary" type="button" data-action="close-modal">Zavřít</button></div>';
    } catch (err) {
      var m = body.querySelector(".modal");
      if (m) {
        m.innerHTML =
          '<h2 class="modal-title">Udělené souhlasy</h2>' +
          '<div class="error">' + esc(err.message) + "</div>" +
          '<div class="modal-actions"><button class="btn btn-secondary" type="button" data-action="close-modal">Zavřít</button></div>';
      }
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
    } else if (state.screen === "medication") {
      view.innerHTML = medicationScreenHtml();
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
    if (state.screen === "medication") {
      backFromMedication();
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

  function openMedication() {
    state.medicationFrom = state.screen;
    state.screen = "medication";
    render();
    window.scrollTo(0, 0);
  }

  function backFromMedication() {
    state.screen = state.medicationFrom || "patient";
    render();
    window.scrollTo(0, 0);
  }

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
    if (action === "paste-yesterday") {
      pasteYesterday();
    } else if (action === "save-daily") {
      saveDailyRecord();
    } else if (action === "toggle-doctor-menu") {
      toggleDoctorMenu();
    } else if (action === "logout") {
      logout();
    } else if (action === "open-patient") {
      openPatient(target.getAttribute("data-id"));
    } else if (action === "toggle-favorite") {
      toggleFavorite(target.getAttribute("data-id"));
    } else if (action === "list-all") {
      setListTab("all");
    } else if (action === "list-favorites") {
      setListTab("favorites");
    } else if (action === "back-rooms") {
      showRooms();
    } else if (action === "open-visit") {
      openVisit();
    } else if (action === "open-medication") {
      openMedication();
    } else if (action === "back-medication") {
      backFromMedication();
    } else if (action === "toggle-comps") {
      state.compsOpen = !state.compsOpen;
      render();
    } else if (action === "open-consents") {
      openConsents();
    } else if (action === "paste-yesterday-confirm") {
      var pasteFn = confirmPasteAction;
      confirmPasteAction = null;
      closeModal();
      if (pasteFn) pasteFn();
    } else if (action === "back-patient") {
      backFromVisit();
    } else if (action === "med-quote") {
      openDocument(
        target.getAttribute("data-doc"),
        target.getAttribute("data-label"),
        target.getAttribute("data-start"),
        target.getAttribute("data-end"),
        "med-quote"
      );
    } else if (action === "open-citation") {
      openCitation(
        target.getAttribute("data-day"),
        target.getAttribute("data-doc"),
        target.getAttribute("data-citation"),
        target.getAttribute("data-start"),
        target.getAttribute("data-end"),
        target.getAttribute("data-label")
      );
    } else if (action === "toggle-tl-group") {
      var groupKey = target.getAttribute("data-key");
      state.expandedGroups[groupKey] = !state.expandedGroups[groupKey];
      rerenderTimeline();
    } else if (action === "comp-confirm") {
      var confirmComp = findComplication(target.getAttribute("data-id"));
      if (confirmComp) openConfirmDialog(confirmComp);
    } else if (action === "confirm-grade") {
      var gradeComp = findComplication(target.getAttribute("data-id"));
      postReview(gradeComp, "confirm", { grade: target.getAttribute("data-grade") }, "Komplikace potvrzena");
    } else if (action === "comp-reject") {
      var rejectComp = findComplication(target.getAttribute("data-id"));
      if (rejectComp) openRejectDialog(rejectComp);
    } else if (action === "comp-regrade") {
      var regradeComp = findComplication(target.getAttribute("data-id"));
      if (regradeComp) openRegradeDialog(regradeComp);
    } else if (action === "comp-undo") {
      postReview(findComplication(target.getAttribute("data-id")), "undo", undefined, "Poslední akce vrácena");
    } else if (action === "comp-history") {
      var historyComp = findComplication(target.getAttribute("data-id"));
      if (historyComp) openHistoryDialog(historyComp);
    } else if (action === "remove-citation") {
      postReview(
        findComplication(target.getAttribute("data-id")),
        "citations/" + encodeURIComponent(target.getAttribute("data-citation")) + "/remove",
        {},
        "Citace odebrána jako nerelevantní"
      );
    } else if (action === "restore-citation") {
      postReview(
        findComplication(target.getAttribute("data-id")),
        "citations/" + encodeURIComponent(target.getAttribute("data-citation")) + "/restore",
        {},
        "Citace obnovena"
      );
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
    } else if (event.target && event.target.id === "compRejectForm") {
      event.preventDefault();
      var rejectTarget = findComplication(event.target.getAttribute("data-id"));
      var rejectText = $("compRejectText") ? $("compRejectText").value.trim() : "";
      postReview(
        rejectTarget,
        "reject",
        { reason_code: $("compRejectReason").value, reason_text: rejectText || null },
        "Návrh zamítnut"
      );
    } else if (event.target && event.target.id === "compRegradeForm") {
      event.preventDefault();
      var regradeTarget = findComplication(event.target.getAttribute("data-id"));
      var regradeText = $("compRegradeText") ? $("compRegradeText").value.trim() : "";
      postReview(
        regradeTarget,
        "regrade",
        {
          grade: $("compRegradeGrade").value,
          reason_code: $("compRegradeReason").value,
          reason_text: regradeText || null,
        },
        "Stupeň změněn"
      );
    }
  });

  document.addEventListener(
    "toggle",
    function (event) {
      var el = event.target;
      if (!el || el.tagName !== "DETAILS") return;
      var dayAttr = el.getAttribute("data-timeline-day");
      if (dayAttr != null) {
        state.openDays[Number(dayAttr)] = el.open;
        if (el.open) ensureTimelineDay(Number(dayAttr));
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
