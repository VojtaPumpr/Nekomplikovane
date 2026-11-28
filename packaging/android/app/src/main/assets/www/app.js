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
    selectedDay: null,
    dayCache: {},
    dayLoading: false,
    plan: null,
    planDay: null,
    room: null,
    complications: null,
    complicationsLoading: false,
    complicationsFor: null,
    openSections: {},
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

  function dayLabel(day) {
    if (day == null) return "";
    if (day === 0) return "D0";
    return day > 0 ? "D+" + day : "D" + day;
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
    state.selectedDay = null;
    state.dayCache = {};
    state.plan = null;
    state.planDay = null;
    state.room = null;
    state.complications = null;
    state.complicationsFor = null;
    state.openSections = {};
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
    var doctor = $("doctorName");
    var mode = $("visitMode");
    var wrap = $("doctorWrap");
    if (!doctor || !mode || !wrap) return;
    doctor.textContent = state.user ? state.user.display_name : "";
    wrap.hidden = !state.user;
    mode.hidden = !state.user;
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

  function roomGroups(patients) {
    var groups = {};
    patients.forEach(function (p) {
      var room = p.room && String(p.room).trim() ? String(p.room).trim() : "Pokoj neuveden";
      if (!groups[room]) groups[room] = [];
      groups[room].push(p);
    });
    return Object.keys(groups)
      .sort(function (a, b) {
        var d = roomRank(a) - roomRank(b);
        return d !== 0 ? d : a.localeCompare(b, "cs");
      })
      .map(function (room) {
        return { room: room, patients: groups[room] };
      });
  }

  function roomRank(room) {
    var r = fold(room);
    if (r.indexOf("jip") !== -1) return 0;
    if (r.indexOf("orim") !== -1) return 1;
    if (r.indexOf("standard") !== -1) return 2;
    if (r.indexOf("neuveden") !== -1) return 99;
    return 10;
  }

  function patientMeta(p) {
    var parts = [];
    if (p.birth_date) {
      var age = ageAt(p.birth_date);
      parts.push("* " + formatDate(p.birth_date) + (age != null ? " (" + age + " let)" : ""));
    }
    if (p.rc) parts.push("RČ: " + p.rc);
    if (!p.rc && p.case_ids && p.case_ids.length) parts.push(p.case_ids.join(", "));
    return parts.join(" · ");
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
      'placeholder="Vyhledat pacienta (jméno, RČ nebo ID)" aria-label="Vyhledat pacienta" autocomplete="off" value="' +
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

    var groups = roomGroups(state.patients);
    if (count) {
      count.textContent = pluralPatients(state.patients.length) + " · " + pluralRooms(groups.length);
    }

    if (!groups.length) {
      list.innerHTML = '<div class="card empty">' + (state.query.trim().length >= 2 ? "Nic nenalezeno." : "Žádní pacienti.") + "</div>";
      return;
    }

    list.innerHTML = groups
      .map(function (group) {
        var rows = group.patients
          .map(function (p) {
            return (
              '<button class="patient-row" type="button" data-action="open-patient" data-id="' +
              esc(p.id) +
              '">' +
              '<span class="patient-avatar">' + esc(initials(p.name)) + "</span>" +
              '<span class="patient-main">' +
              '<span class="patient-name">' + esc(p.name) + "</span>" +
              '<span class="patient-meta">' + esc(patientMeta(p)) + "</span>" +
              "</span>" +
              '<span class="chevron">' + icon("chevron", 18) + "</span>" +
              "</button>"
            );
          })
          .join("");
        return (
          '<section class="room-group">' +
          '<div class="room-title">' + icon("bed", 17) + "<span>" + esc(group.room) + "</span>" +
          '<span class="room-count">' + group.patients.length + "</span></div>" +
          '<div class="patient-list">' + rows + "</div>" +
          "</section>"
        );
      })
      .join('<div style="height:10px"></div>');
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
    state.selectedDay = null;
    state.dayCache = {};
    state.plan = null;
    state.planDay = null;
    state.room = null;
    state.complications = null;
    state.complicationsFor = null;
    state.openSections = {};
    renderTopbar();
    render();
    window.scrollTo(0, 0);

    try {
      var results = await Promise.all([
        api("/patients/" + encodeURIComponent(patientId)),
        api("/patients/" + encodeURIComponent(patientId) + "/encounters"),
      ]);
      if (seq !== state.patientSeq) return;

      var detail = results[0];
      var encounters = results[1] || [];
      var current = detail.current_encounter_id || (encounters[0] && encounters[0].id) || null;
      var timeline = null;
      if (current) {
        try {
          timeline = await api("/encounters/" + encodeURIComponent(current) + "/timeline");
        } catch (ignored) {
          timeline = null;
        }
      }
      if (seq !== state.patientSeq) return;

      state.patient = detail;
      state.encounters = encounters;
      state.currentEncounter = current;
      state.timeline = timeline;
      state.room = detail.room || null;
      state.plan = detail.latest_plan || null;
      state.planDay = detail.latest_epikriza_day != null ? detail.latest_epikriza_day : null;

      var days = timeline && timeline.days ? timeline.days : [];
      state.selectedDay = days.length ? days[days.length - 1].day : null;

      if ((!state.plan || !state.room) && current && timeline) {
        var info = await resolveEpikrizaInfo(detail, timeline, current);
        if (seq !== state.patientSeq) return;
        state.room = info.room;
        state.plan = info.plan;
        state.planDay = info.day;
      }

      if (state.selectedDay != null && current) {
        state.dayLoading = true;
        try {
          await ensureDay(state.selectedDay);
        } catch (err) {
          showToast(err.message);
        }
        state.dayLoading = false;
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

  async function selectDay(day) {
    if (state.selectedDay === day) return;
    state.selectedDay = day;
    var y = window.scrollY;
    if (!state.dayCache[String(day)]) {
      state.dayLoading = true;
      render();
      try {
        await ensureDay(day);
      } catch (err) {
        showToast(err.message);
      }
      state.dayLoading = false;
    }
    render();
    window.scrollTo(0, y);
  }

  async function ensureComplications() {
    var eid = state.currentEncounter;
    if (!eid) return;
    if (state.complicationsFor === eid && state.complications) return;
    if (state.complicationsLoading) return;

    state.complicationsLoading = true;
    updateComplicationsBody(loadingHtml("Načítám komplikace…"));
    try {
      var data = await api("/encounters/" + encodeURIComponent(eid) + "/complications");
      state.complications = data;
      state.complicationsFor = eid;
      updateComplicationsBody(renderComplicationsBody());
    } catch (err) {
      updateComplicationsBody('<div class="error">' + esc(err.message) + "</div>");
    } finally {
      state.complicationsLoading = false;
    }
  }

  function updateComplicationsBody(html) {
    var body = $("complicationsBody");
    if (body) body.innerHTML = html;
  }

  function updateDocsBody() {
    var body = $("docsBody");
    if (body) body.innerHTML = renderDocsBody();
  }

  function renderDocsBody() {
    if (state.dayLoading && !state.dayCache[String(state.selectedDay)]) {
      return loadingHtml("Načítám dokumenty…");
    }
    var detail = state.dayCache[String(state.selectedDay)];
    if (!detail) return '<p class="muted small">Dokumenty nejsou dostupné.</p>';
    var docs = detail.documents || [];
    if (!docs.length) return '<p class="muted small">Žádné dokumenty.</p>';
    return docs
      .map(function (d) {
        return (
          '<div class="doc">' +
          '<div class="doc-head"><span>' + esc(d.document_type_label || d.document_type) + "</span>" +
          '<span class="doc-time">' + esc(d.relative_time || "") + "</span></div>" +
          (d.text
            ? '<pre class="doc-text">' + esc(d.text) + "</pre>"
            : '<p class="doc-note">' + esc(d.note || "Dokument nemá text.") + "</p>") +
          "</div>"
        );
      })
      .join("");
  }

  function renderComplicationsBody() {
    var data = state.complications;
    if (!data) return loadingHtml("Načítám komplikace…");
    var rows = data.complications || [];
    if (!rows.length) {
      var stateText = data.analysis && data.analysis.state;
      if (stateText === "none") return '<p class="muted small">Analýza zatím neproběhla.</p>';
      if (stateText === "queued" || stateText === "running") return '<p class="muted small">Analýza právě probíhá…</p>';
      if (stateText === "failed") return '<p class="muted small">Analýza selhala.</p>';
      return '<p class="muted small">Bez nalezených komplikací.</p>';
    }
    return rows
      .map(function (c) {
        var tone = c.certainty === "certain" ? "certain" : "suspected";
        var grade = c.grade || (c.grade_candidates || []).join(" / ") || "—";
        var gradeClass = tone === "certain" ? "chip-grade-certain" : "chip-grade-suspected";
        return (
          '<div class="comp" data-tone="' + tone + '">' +
          '<div class="comp-head"><span class="chip ' + gradeClass + '">' + esc(grade) + "</span>" +
          "<span>" + esc(dayLabel(c.day)) + "</span>" +
          "<span>" + (tone === "certain" ? "jistá" : "suspektní") + "</span></div>" +
          '<p class="comp-text">' + esc(c.description) + "</p>" +
          "</div>"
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
    if (state.room) {
      facts.push('<span class="fact">' + icon("room", 15) + "<span>" + esc(state.room) + "</span></span>");
    } else {
      facts.push('<span class="fact">' + icon("room", 15) + "<span>Pokoj neuveden</span></span>");
    }
    return facts.join("");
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

  function encounterHtml(e) {
    var period = "";
    if (e.period_start || e.period_end) {
      period = formatDate(e.period_start) + (e.period_end ? " – " + formatDate(e.period_end) : "");
    }
    return (
      '<div class="encounter">' +
      '<div class="encounter-title">' + esc(e.case_id || e.id) + (e.is_current ? ' <span class="chip chip-room">aktuální</span>' : "") + "</div>" +
      (period ? '<div class="encounter-meta">' + esc(period) + "</div>" : "") +
      (e.reason ? '<div class="encounter-reason">' + esc(e.reason) + "</div>" : "") +
      (e.operation_name ? '<div class="encounter-meta">Operace: ' + esc(e.operation_name) + "</div>" : "") +
      "</div>"
    );
  }

  function patientHtml() {
    if (state.loadingPatient) {
      return (
        '<button class="back-btn" type="button" data-action="back-rooms">' + icon("back", 17) + " Pokoje a pacienti</button>" +
        '<div class="card">' + loadingHtml("Načítám pacienta…") + "</div>"
      );
    }
    if (state.patientError || !state.patient) {
      return (
        '<button class="back-btn" type="button" data-action="back-rooms">' + icon("back", 17) + " Pokoje a pacienti</button>" +
        '<div class="card card-pad">' + errorHtml(state.patientError || "Pacient nenalezen.", "retry-patient") + "</div>"
      );
    }

    var p = state.patient;
    var days = state.timeline && state.timeline.days ? state.timeline.days : [];
    var dayDetail = state.dayCache[String(state.selectedDay)];
    var docsCount = state.dayLoading && !dayDetail ? "…" : dayDetail ? pluralDocs((dayDetail.documents || []).length) : "—";
    var planDayText = state.planDay != null ? dayLabel(state.planDay) : "nejnovější Epikríza";

    var dayChips = days
      .map(function (d) {
        var tone = d.complication_tone ? " has-complication" : "";
        var active = d.day === state.selectedDay ? " active" : "";
        return (
          '<button class="day-chip' + tone + active + '" type="button" data-action="select-day" data-day="' +
          esc(d.day) + '" aria-pressed="' + (d.day === state.selectedDay) + '">' + esc(dayLabel(d.day)) + "</button>"
        );
      })
      .join("");

    var openDocs = state.openSections.docs ? " open" : "";
    var openComplications = state.openSections.complications ? " open" : "";
    var openEncounters = state.openSections.encounters ? " open" : "";

    return (
      '<button class="back-btn" type="button" data-action="back-rooms">' + icon("back", 17) + " Pokoje a pacienti</button>" +
      '<div class="stack">' +
      '<section class="card patient-head">' +
      '<h1 class="patient-title">' + esc(p.name) + "</h1>" +
      '<div class="patient-facts">' + patientFacts(p) + "</div>" +
      '<div class="row-wrap" style="margin-top:8px">' + patientBadges(p) + "</div>" +
      "</section>" +

      '<details class="section plan-details" open>' +
      '<summary>' + icon("doc", 17) + "<span>Plán</span><span class=\"summary-meta\">" + esc(planDayText) + "</span>" +
      '<span class="chev">' + icon("chevron", 16) + "</span></summary>" +
      '<div class="section-body">' +
      (state.plan
        ? '<p class="plan-text">' + esc(state.plan) + "</p>"
        : '<p class="muted small">V nejnovější Epikríze nebyl plán nalezen.</p>') +
      (state.plan ? '<div class="plan-source">Nejnovější Epikríza' + (state.planDay != null ? " · " + esc(dayLabel(state.planDay)) : "") + "</div>" : "") +
      "</div></details>" +

      '<section class="card day-card">' +
      '<div class="day-card-head"><span>Den hospitalizace</span>' +
      (state.selectedDay != null && days.length && state.selectedDay === days[days.length - 1].day
        ? '<span class="chip chip-room">poslední den</span>'
        : '<span class="muted tiny">' + (days.length ? pluralDocs(days.length) : "") + "</span>") +
      "</div>" +
      (days.length
        ? '<div class="day-scroll">' + dayChips + "</div>"
        : '<div class="section-body"><p class="muted small">Časová osa není dostupná.</p></div>') +
      "</section>" +

      '<details class="section" data-section="docs"' + openDocs + ">" +
      '<summary>' + icon("doc", 17) + "<span>Dokumenty dne " + esc(dayLabel(state.selectedDay)) + "</span>" +
      '<span class="summary-meta">' + esc(docsCount) + "</span><span class=\"chev\">" + icon("chevron", 16) + "</span></summary>" +
      '<div class="section-body" id="docsBody">' + renderDocsBody() + "</div>" +
      "</details>" +

      '<details class="section" data-section="complications"' + openComplications + ">" +
      '<summary>' + icon("warning", 17) + "<span>Komplikace</span>" +
      (state.complications ? '<span class="summary-meta">' + pluralFindings((state.complications.complications || []).length) + "</span>" : "") +
      '<span class="chev">' + icon("chevron", 16) + "</span></summary>" +
      '<div class="section-body" id="complicationsBody">' + renderComplicationsBody() + "</div>" +
      "</details>" +

      '<details class="section" data-section="encounters"' + openEncounters + ">" +
      '<summary>' + icon("bed", 17) + "<span>Hospitalizace</span>" +
      '<span class="summary-meta">' + pluralEncounters(state.encounters.length) + "</span><span class=\"chev\">" + icon("chevron", 16) + "</span></summary>" +
      '<div class="section-body">' +
      (state.encounters.length
        ? state.encounters.map(encounterHtml).join("")
        : '<p class="muted small">Žádné hospitalizace.</p>') +
      "</div></details>" +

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
      // A re-render (e.g. after changing the day) must not lose an already open
      // collapsed section – load its data again when needed.
      if (state.openSections.complications) ensureComplications();
      if (state.openSections.docs && !state.dayLoading && state.selectedDay != null && !state.dayCache[String(state.selectedDay)]) {
        state.dayLoading = true;
        ensureDay(state.selectedDay)
          .catch(function (err) {
            showToast(err.message);
          })
          .then(function () {
            state.dayLoading = false;
            updateDocsBody();
          });
      }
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
    if (state.screen === "patient") {
      showRooms();
      return true;
    }
    return false;
  };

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
    } else if (action === "select-day") {
      selectDay(Number(target.getAttribute("data-day")));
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
  });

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
      if (!el || el.tagName !== "DETAILS" || !el.getAttribute("data-section")) return;
      var key = el.getAttribute("data-section");
      state.openSections[key] = el.open;
      if (el.open && key === "complications") ensureComplications();
      if (el.open && key === "docs" && !state.dayLoading && state.selectedDay != null && !state.dayCache[String(state.selectedDay)]) {
        state.dayLoading = true;
        updateDocsBody();
        ensureDay(state.selectedDay)
          .catch(function (err) {
            showToast(err.message);
          })
          .then(function () {
            state.dayLoading = false;
            updateDocsBody();
          });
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
