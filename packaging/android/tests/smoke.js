/* Smoke test for the Android mobile frontend (packaging/android/app/src/main/assets/www).
 *
 * Runs app.js in jsdom with a fake backend (no network). Covers: login, ward/room
 * grouping, favorite stars, patient detail, expandable timeline day, visit mode
 * "Dnešek" note auto-save.
 *
 * Run: node packaging/android/tests/smoke.js   (or `make test-android`)
 */
"use strict";

const fs = require("fs");
const path = require("path");
const { JSDOM, VirtualConsole } = require("../../../frontend/node_modules/jsdom");

const WWW = path.join(__dirname, "..", "app", "src", "main", "assets", "www");
const html = fs.readFileSync(path.join(WWW, "index.html"), "utf-8");
const appJs = fs.readFileSync(path.join(WWW, "app.js"), "utf-8");

const NOW = "2026-11-28";
function iso(d, h, m) {
  return `${NOW}T${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:00Z`;
}

// ---------------------------------------------------------------- fixtures

const patients = [
  { id: "pat-01", name: "Jana Nováková", birth_date: "1966-03-14", rc: "995314/0018", case_ids: ["SYN-0001"], is_favorite: true, room: "standardní oddělení, pokoj 12", ward: "standardní oddělení", room_number: "12" },
  { id: "pat-02", name: "Petr Dvořák", birth_date: "1963-09-02", rc: "990902/0027", case_ids: ["SYN-0004"], is_favorite: false, room: "JIP", ward: "JIP", room_number: null },
  { id: "pat-03", name: "Marie Svobodová", birth_date: "1958-11-23", rc: "996123/0036", case_ids: ["SYN-0003"], is_favorite: false, room: "ARO, pokoj 3", ward: "ARO", room_number: "3" },
  { id: "pat-04", name: "Josef Černý", birth_date: "1955-06-30", rc: "990630/0045", case_ids: ["SYN-0010"], is_favorite: true, room: "ORIM", ward: "ORIM", room_number: null },
];

const detail = {
  id: "pat-01",
  name: "Jana Nováková",
  birth_date: "1966-03-14",
  death_date: null,
  age: 60,
  gender: "female",
  rc: "995314/0018",
  case_ids: ["SYN-0001"],
  is_favorite: true,
  admission_reason: "ZN - hlava slinivky břišní (C25.0)",
  current_encounter_id: "enc-1",
  room: "standardní oddělení, pokoj 12",
  ward: "standardní oddělení",
  room_number: "12",
  latest_plan: "mobilizace, RHB, postupná perorální zátěž",
  latest_epikriza_day: 10,
  overall_grade: { tone: "certain", grade: "I", suspected_grade: null },
  allergies: [{ text: "PNC", source: "record" }],
};

const timeline = {
  encounter_id: "enc-1",
  admission_day: -3,
  operation_day: 0,
  discharge_day: 11,
  period_start: iso(-3, 8, 0),
  period_end: iso(11, 11, 0),
  op_date: "2025-03-12",
  days: [
    { day: -3, section: "hospital", document_types: ["Přijímací zpráva"], is_admission: true, is_operation: false, is_discharge: false, complication_tone: null, complication_ids: [], complication_quote: null, summary: "Přijímací zpráva", summary_source: "documents" },
    { day: 0, section: "hospital", document_types: ["Operační protokol", "Epikríza"], is_admission: false, is_operation: true, is_discharge: false, complication_tone: null, complication_ids: [], complication_quote: null, summary: "Pylorus šetřící pankreatoduodenektomie", summary_source: "documents" },
    { day: 5, section: "hospital", document_types: ["Epikríza"], is_admission: false, is_operation: false, is_discharge: false, complication_tone: "certain", complication_ids: ["a.C1"], complication_quote: "Od noci nauzea, 2x zvracela", summary: "Epikríza", summary_source: "documents" },
    { day: 11, section: "hospital", document_types: ["Závěrečná zpráva"], is_admission: false, is_operation: false, is_discharge: true, complication_tone: null, complication_ids: [], complication_quote: null, summary: "Závěrečná zpráva", summary_source: "documents" },
    { day: 12, section: "after_discharge", document_types: ["Kontrola"], is_admission: false, is_operation: false, is_discharge: false, complication_tone: null, complication_ids: [], complication_quote: null, summary: "Kontrola po propuštění", summary_source: "documents" },
    // D+8: a later day of the D+5 complication (one of its citations is from that day)
    { day: 8, section: "hospital", document_types: ["Epikríza"], is_admission: false, is_operation: false, is_discharge: false, complication_tone: "certain", complication_ids: ["a.C1"], complication_quote: "opětovně zavedena NGS", complication_course: true, summary: "Epikríza", summary_source: "documents" },
  ].concat(
    [-2, -1, 1, 2, 3, 4, 6, 7, 9, 10].map((d) => ({
      day: d, section: "hospital", document_types: ["Epikríza"], is_admission: false, is_operation: false, is_discharge: false,
      complication_tone: null, complication_ids: [], complication_quote: null, summary: "Epikríza", summary_source: "documents",
    }))
  ),
};

const DAY5_TEXT = "EPIKRÍZA: Od noci nauzea, 2x zvracela. Dnes lepší.";
const QUOTE5 = "Od noci nauzea, 2x zvracela";
const QSTART = DAY5_TEXT.indexOf(QUOTE5);
const QEND = QSTART + QUOTE5.length;

const complications = {
  encounter_id: "enc-1",
  analysis: { state: "done", analysis_id: "a", job_id: null, error: null, created_at: null, model: null, prompt: null, grade: "I", confidence_level: null, warnings: [] },
  overall_grade: { tone: "certain", grade: "I", suspected_grade: null },
  complications: [
    {
      id: "a.C1", analysis_id: "a", day: 5, description: "pooperační nauzea a zvracení",
      complication_quotes: [{ citation_id: "c1", text: QUOTE5, document_id: "d1", document_type: "INP.Epikriza", day: 5, relative_time: "D+5 05:43", start: QSTART, end: QEND }],
      // the same sentence cited also as the intervention -> shown once
      intervention_quotes: [{ citation_id: "c1b", text: QUOTE5, document_id: "d1", document_type: "INP.Epikriza", day: 5, relative_time: "D+5 05:43", start: QSTART, end: QEND }],
      ai_grade_candidates: ["I"], grade: "I", grade_candidates: ["I"],
      certainty: "certain", status: "confirmed", support: 1, can_undo: false, history: [],
    },
    {
      id: "a.C2", analysis_id: "a", day: 5, description: "suspektní pooperační infekce",
      complication_quotes: [{ citation_id: "c2", text: "Dnes lepší", document_id: "d1", document_type: "INP.Epikriza", day: 5, relative_time: "D+5 05:43", start: DAY5_TEXT.indexOf("Dnes lepší"), end: DAY5_TEXT.indexOf("Dnes lepší") + 10 }],
      // treatment cited two days later -> a second day line in the card
      intervention_quotes: [{ citation_id: "c2b", text: "ATB dle kultivace", document_id: "d7", document_type: "INP.Epikriza", day: 7, relative_time: "D+7 08:00", start: 0, end: 17 }],
      ai_grade_candidates: ["I", "II"], grade: null, grade_candidates: ["I", "II"],
      certainty: "suspected", status: "ai_suspected", support: 1, can_undo: false, history: [],
      confirmation_revoked: true, // confirmed earlier, then a citation was removed
    },
  ],
  rejected: [],
};

const day5 = {
  encounter_id: "enc-1",
  day: 5,
  documents: [
    {
      id: "d1", encounter_id: "enc-1", document_type: "INP.Epikriza", document_type_label: "Epikríza",
      relative_time: "D+5 05:43", day: 5, text: DAY5_TEXT, note: null,
      highlights: [{ start: QSTART, end: QEND, kind: "complication", tone: "certain", citation_id: "c1", complication_id: "a.C1" }],
    },
    {
      id: "d2", encounter_id: "enc-1", document_type: "INP.HospZprava", document_type_label: "Hospitalizační zpráva",
      relative_time: "D-3 08:10", day: -3, text: "", note: "metadata only - no document attachment",
      metadata: { DTPrijeti: "D-3 08:41:00", DTPropusteni: "D+11 11:00:00", DTOperace: "D+0 08:00:00", DGZakladni: "C250" },
      highlights: [],
    },
  ],
  complications: complications.complications,
};

const medication = {
  encounter_id: "enc-1",
  analysis_state: "done",
  items: [
    {
      name: "Paracetamol", dose: "1 g", phase: "postoperative", category: "analgesic", day: 5,
      atc: "N02BE01", atc_is_guess: false, source: "analysis",
      quote: { citation_id: "c3", text: "Dnes lepší", document_id: "d1", document_type: "INP.Epikriza", day: 5, relative_time: "D+5 05:43", start: DAY5_TEXT.indexOf("Dnes lepší"), end: DAY5_TEXT.indexOf("Dnes lepší") + 10 },
    },
    {
      name: "Controloc", dose: "40 mg", phase: "preoperative", category: "other", day: -3,
      atc: "A02BC02", atc_is_guess: false, source: "analysis", quote: null,
    },
    {
      name: "CLEXANE", dose: "0-0-1", phase: "discharge", category: "anticoagulant", day: 11,
      atc: "B01AB05", atc_is_guess: false, source: "eRecept", quote: null,
    },
  ],
  allergies: [],
  adverse_effects: [],
};

const consents = [
  { id: "cons-1", title: "Informovaný souhlas s operací", date: "2020-01-02", status: "udělen" },
];

const reviewCalls = [];

const noteStore = {};
// today's record (documentation/denni_zaznam.md)
const DAILY_DATE = "2025-03-24";
const YESTERDAY_RECORD = "EPIKRÍZA: 23. 3. 2025\nStav stabilizovaný. Plán: mobilizace.";
const dailyPosts = [];
let dailySaved = null;

// ---------------------------------------------------------------- fake backend

function json(body, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function fakeFetch(url, init) {
  const u = new URL(String(url));
  const method = (init && init.method) || "GET";
  const path = u.pathname;
  const token = (init && init.headers && init.headers.Authorization) || "";

  if (path === "/api/v1/auth/login" && method === "POST") {
    return Promise.resolve(json({ access_token: "tok", token_type: "bearer", user: { id: "u1", login: "lekar", display_name: "MUDr. Tereza Malá", role: "doctor", patient_id: null } }));
  }
  if (path === "/api/v1/me" && method === "GET") {
    if (!token) return Promise.resolve(json({ detail: "unauthorized" }, 401));
    return Promise.resolve(json({ id: "u1", login: "lekar", display_name: "MUDr. Tereza Malá", role: "doctor", patient_id: null }));
  }
  if (path === "/api/v1/patients" && method === "GET") {
    if (!token) return Promise.resolve(json({ detail: "unauthorized" }, 401));
    const q = (u.searchParams.get("q") || "").toLowerCase();
    const out = patients.filter((p) => !q || p.name.toLowerCase().includes(q) || (p.rc || "").replace("/", "").includes(q.replace("/", "")) || p.id === q);
    return Promise.resolve(json(out));
  }
  if (/^\/api\/v1\/patients\/[^/]+$/.test(path) && method === "GET") {
    return Promise.resolve(json(detail));
  }
  if (path === "/api/v1/me/favorites" && method === "GET") {
    return Promise.resolve(json(patients.filter((p) => p.is_favorite)));
  }
  if (/^\/api\/v1\/me\/favorites\/[^/]+$/.test(path) && (method === "PUT" || method === "DELETE")) {
    const id = path.split("/").pop();
    const p = patients.find((x) => x.id === id);
    if (p) p.is_favorite = method === "PUT";
    return Promise.resolve(new Response(null, { status: 204 }));
  }
  if (path === "/api/v1/patients/pat-01/encounters" && method === "GET") {
    return Promise.resolve(json([]));
  }
  if (path === "/api/v1/patients/pat-01/consents" && method === "GET") {
    return Promise.resolve(json(consents));
  }
  if (path === "/api/v1/encounters/enc-1/timeline" && method === "GET") {
    return Promise.resolve(json(timeline));
  }
  if (path === "/api/v1/encounters/enc-1/complications" && method === "GET") {
    return Promise.resolve(json(complications));
  }
  if (path === "/api/v1/encounters/enc-1/medication" && method === "GET") {
    return Promise.resolve(json(medication));
  }
  if (path === "/api/v1/encounters/enc-1/documents/d1" && method === "GET") {
    return Promise.resolve(json(day5.documents[0]));
  }
  if (path === "/api/v1/encounters/enc-1/days/5" && method === "GET") {
    return Promise.resolve(json(day5));
  }
  if (/^\/api\/v1\/encounters\/enc-1\/days\/-?\d+$/.test(path) && method === "GET") {
    return Promise.resolve(json({ encounter_id: "enc-1", day: Number(path.split("/").pop()), documents: [], complications: [] }));
  }
  if (/^\/api\/v1\/complications\/[^/]+\/(confirm|reject|regrade|undo)$/.test(path) && method === "POST") {
    const [, , , , id, action] = path.split("/");
    const c = complications.complications.find((x) => x.id === id) || complications.rejected.find((x) => x.id === id);
    const body = init.body ? JSON.parse(init.body) : {};
    reviewCalls.push({ id, action, body });
    if (c) {
      if (action === "confirm") {
        c.status = "confirmed";
        c.grade = body.grade || c.grade_candidates[c.grade_candidates.length - 1];
        c.grade_candidates = [c.grade];
        c.certainty = "certain";
        c.can_undo = true;
        c.history = [{ at: iso(0, 9, 0), actor: "MUDr. Tereza Malá", action: "confirm", grade: c.grade, reason_code: null, reason_text: null, detail: null }];
      } else if (action === "reject") {
        c.status = "rejected";
        complications.complications = complications.complications.filter((x) => x.id !== id);
        complications.rejected.push(c);
      } else if (action === "regrade") {
        c.status = "regraded";
        c.grade = body.grade;
        c.grade_candidates = [body.grade];
        c.certainty = "certain";
        c.can_undo = true;
      } else if (action === "undo") {
        c.status = "ai_suspected";
        c.can_undo = false;
      }
    }
    return Promise.resolve(json(c));
  }
  if (path === "/api/v1/encounters/enc-1/daily-record") {
    if (method === "GET") {
      const note = noteStore[DAILY_DATE];
      return Promise.resolve(json({
        encounter_id: "enc-1", date: DAILY_DATE, day: 12, simulated: true, text: note ? note.text : "",
        draft_updated_at: null, draft_updated_by: null, saved: dailySaved, saved_differs: false,
        previous: { text: YESTERDAY_RECORD, day: 11, date: "2025-03-23", document_id: "d11", written_in_app: false },
        analysis_outdated: false,
      }));
    }
    if (method === "POST") {
      const body = JSON.parse(init.body);
      dailyPosts.push(body);
      noteStore[body.date] = { text: body.text };
      dailySaved = { document_id: "doc-app-enc-1-20250324", text: body.text, saved_at: "2026-11-28T19:41:00Z", saved_by: "MUDr. Tereza Malá", version: "1" };
      return Promise.resolve(json({
        encounter_id: "enc-1", date: body.date, day: 12, simulated: true, text: body.text,
        draft_updated_at: null, draft_updated_by: null, saved: dailySaved, saved_differs: false, previous: null, analysis_outdated: false,
      }));
    }
  }
  if (path === "/api/v1/encounters/enc-1/visit-note") {
    const date = u.searchParams.get("date");
    if (method === "GET") {
      const note = noteStore[date];
      return Promise.resolve(json({ encounter_id: "enc-1", date, text: note ? note.text : "", updated_at: note ? iso(0, 9, 0) : null, updated_by: note ? "MUDr. Tereza Malá" : null }));
    }
    if (method === "PUT") {
      const body = JSON.parse(init.body);
      noteStore[body.date] = { text: body.text };
      return Promise.resolve(json({ encounter_id: "enc-1", date: body.date, text: body.text, updated_at: iso(0, 9, 0), updated_by: "MUDr. Tereza Malá" }));
    }
  }
  return Promise.resolve(json({ detail: "not found: " + method + " " + path }, 404));
}

// ---------------------------------------------------------------- test helpers

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

async function waitFor(fn, timeout = 5000, label = "condition") {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    const v = fn();
    if (v) return v;
    await sleep(40);
  }
  throw new Error("timeout: " + label);
}

function assert(cond, message) {
  if (!cond) throw new Error("ASSERT FAILED: " + message);
}

async function main() {
  const errors = [];
  const vc = new VirtualConsole();
  vc.on("jsdomError", (e) => errors.push(e.message));
  const dom = new JSDOM(html, {
    url: "http://localhost/index.html",
    runScripts: "dangerously",
    pretendToBeVisual: true,
    virtualConsole: vc,
    beforeParse(w) {
      w.fetch = fakeFetch;
      w.scrollTo = () => {};
      w.addEventListener("error", (e) => errors.push("window: " + e.message));
    },
  });
  const { window } = dom;
  const doc = window.document;
  window.eval(appJs);

  // login
  await waitFor(() => doc.querySelector("#loginForm"), 3000, "login form");
  assert(!!doc.querySelector('.server-line [data-action="open-settings"]'), "server settings on the login screen");
  doc.getElementById("loginName").value = "lekar";
  doc.getElementById("loginPassword").value = "demo";
  doc.getElementById("loginForm").dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));

  await waitFor(() => doc.querySelector(".ward-section"), 5000, "rooms");
  assert(doc.getElementById("doctorInitials").textContent === "TM", "avatar = first letters of the name (title skipped)");
  assert(!doc.getElementById("doctorMenu").textContent.includes("Nastavení serveru"), "no server settings in the profile menu");
  const wardTitles = Array.from(doc.querySelectorAll(".ward-title > span")).map((e) => e.textContent);
  assert(wardTitles[0] === "JIP", "JIP first, got " + wardTitles.join(", "));
  assert(wardTitles.includes("ARO") && wardTitles.includes("ORIM") && wardTitles.includes("standardní oddělení"), "all wards present");
  assert(doc.querySelectorAll(".star-btn.on").length === 2, "two favorite stars");

  // "Moji pacienti" tab (answer to open question 6)
  doc.querySelector('[data-action="list-favorites"]').click();
  await waitFor(() => doc.querySelectorAll(".patient-main-btn").length === 2, 5000, "favorites list");
  const favoriteNames = Array.from(doc.querySelectorAll(".patient-name")).map((e) => e.textContent);
  assert(favoriteNames.includes("Jana Nováková") && favoriteNames.includes("Josef Černý"), "only favorites listed");
  doc.querySelector('[data-action="list-all"]').click();
  await waitFor(() => doc.querySelectorAll(".patient-main-btn").length === 4, 5000, "all patients tab");

  // interactive star (answer to open question 4)
  assert(doc.querySelector('.patient-row[data-id="pat-02"]').firstElementChild.classList.contains("star-btn"), "star is left of the name");
  doc.querySelector('.patient-row[data-id="pat-02"] .star-btn').click();
  await waitFor(() => doc.querySelectorAll(".star-btn.on").length === 3, 5000, "favorite added");

  // removing two favorites quickly on the LIST -> one toast, "Vrátit" restores both
  doc.querySelector('.patient-row[data-id="pat-01"] .star-btn').click();
  await waitFor(() => !doc.querySelector('.patient-row[data-id="pat-01"] .star-btn').classList.contains("on"), 3000, "pat-01 removed");
  doc.querySelector('.patient-row[data-id="pat-04"] .star-btn').click();
  await waitFor(() => {
    var t = doc.getElementById("toast");
    return !t.hidden && t.textContent.includes("Odebráno 2 z Moji pacienti");
  }, 3000, "multi-remove toast");
  var undoBtn = doc.querySelector("#toast .toast-action");
  assert(!!undoBtn && undoBtn.textContent === "Vrátit", "toast has a Vrátit button");
  assert(doc.querySelectorAll(".star-btn.on").length === 1, "two favorites removed");
  undoBtn.click();
  await waitFor(() => doc.querySelectorAll(".star-btn.on").length === 3, 5000, "both favorites restored via toast");

  // patient detail
  doc.querySelector('.patient-row[data-id="pat-01"] .patient-main-btn').click();
  await waitFor(() => doc.querySelector(".visit-btn"), 5000, "patient detail");
  assert(doc.querySelector(".patient-title").textContent === "Jana Nováková", "patient name");
  assert(!!doc.querySelector(".patient-title-row .star-btn.on"), "star left of the name on the patient detail");

  // removing from the DETAIL shows a plain toast without Vrátit
  doc.querySelector(".patient-title-row .star-btn").click();
  await waitFor(() => {
    var t = doc.getElementById("toast");
    return !t.hidden && t.textContent.includes("Odebrán z Moji pacienti");
  }, 3000, "detail remove toast");
  assert(!doc.querySelector("#toast .toast-action"), "no Vrátit button on the detail");
  doc.querySelector(".patient-title-row .star-btn").click();
  await waitFor(() => doc.querySelector(".patient-title-row .star-btn").classList.contains("on"), 5000, "detail star re-added");
  assert(doc.querySelector(".grade-badge").textContent.includes("Clavien–Dindo: I"), "grade badge");
  assert(doc.querySelectorAll(".tl-day").length === 9, "nine visible days (events, complication course D+8 + neighbours), got " + doc.querySelectorAll(".tl-day").length);
  assert(doc.querySelector('.tl-day[data-timeline-day="8"]').textContent.includes("Průběh komplikace"), "later complication day shown as its course");
  assert(!doc.body.textContent.includes("Po propuštění"), "no after-discharge block");
  assert(!doc.body.textContent.includes("Před přijetím"), "no before-admission block");
  assert(!doc.querySelector('.tl-day[data-timeline-day="12"]'), "non-Epikríza days are not listed");
  assert(!doc.querySelector('.tl-day[data-timeline-day="10"]'), "quiet Epikríza day hidden in a group");
  const groups = doc.querySelectorAll(".tl-group");
  assert(groups.length >= 1 && /… \d+ (den|dny|dní) \(/.test(groups[0].textContent) && !groups[0].textContent.includes("bez komplikací"), "quiet days collapsed into neutral '… N dní' groups, got " + groups[0].textContent);
  // expand a group -> the hidden Epikríza days appear
  doc.querySelector(".tl-group-btn").click();
  await waitFor(() => doc.querySelector('.tl-day[data-timeline-day="10"]'), 3000, "group expanded");
  const opDay = doc.querySelector('.tl-day[data-timeline-day="0"]');
  assert(!!opDay, "operation day row present");
  // real dates instead of D±N (op_date from the timeline API)
  assert(opDay.querySelector(".tl-label").textContent === "12. 3. 2025", "operation day shown as date, got " + opDay.querySelector(".tl-label").textContent);

  // Farmakoterapie + citations + editable complications (like the web app)
  assert(doc.body.textContent.includes("Farmakoterapie"), "medication section present");
  assert(doc.body.textContent.includes("Paracetamol"), "medication item rendered");
  assert(doc.body.textContent.includes("Controloc"), "medication from all categories rendered");
  assert(!doc.body.textContent.includes("Antibiotika") && !doc.body.textContent.includes("Antikoagulancia"), "no category headings");
  var medItems = Array.from(doc.querySelectorAll(".med-item"));
  var paracetamolItem = medItems.find((li) => li.textContent.includes("Paracetamol"));
  assert(!paracetamolItem.querySelector(".atc-inline"), "no ATC expander");
  assert(!doc.body.textContent.includes("ATC"), "ATC codes are not shown at all");
  var clexaneItem = medItems.find((li) => li.textContent.includes("CLEXANE"));
  assert(clexaneItem.textContent.trim().startsWith("CLEXANE"), "eRecept is after the drug name");
  assert(clexaneItem.textContent.trim().endsWith("eRecept"), "eRecept is at the end of the row");
  assert(doc.querySelectorAll(".comp-mini").length === 2, "two complication cards");
  const c1Card = doc.querySelector('.comp-mini[data-comp-id="a.C1"]');
  assert(c1Card.querySelector(".comp-quote-label").textContent === "Komplikace a jejich intervence", "one group: complications and their interventions");
  assert(c1Card.querySelectorAll(".comp-quote-line").length === 1, "a citation used for both is shown once");
  assert(!doc.body.textContent.includes("Intervence"), "no separate Intervence group");
  assert(doc.querySelector('.comp-mini[data-comp-id="a.C2"] .comp-revoked'), "revoked confirmation is announced on the card");
  const c2Days = [...doc.querySelectorAll('.comp-mini[data-comp-id="a.C2"] .comp-quote-day')].map((d) => d.getAttribute("data-day"));
  assert(c2Days.join(",") === "5,7", "citations grouped by day (5, 7), got " + c2Days.join(","));
  assert(doc.querySelectorAll(".citation-link").length >= 2, "citations are links");
  assert(!!doc.querySelector('[data-action="comp-reject"]'), "doctor can reject");
  assert(doc.querySelector('input[type="checkbox"][data-action="comp-reject"]') && doc.querySelector('input[type="checkbox"][data-action="comp-confirm"]'), "confirm and reject are checkboxes");
  assert(!!doc.querySelector('[data-action="comp-regrade"]'), "doctor can regrade");

  // consents (answer to open question 5)
  doc.querySelector('[data-action="open-consents"]').click();
  await waitFor(() => doc.querySelector(".consent-list"), 5000, "consents modal");
  assert(doc.body.textContent.includes("Informovaný souhlas s operací"), "consent title");
  doc.querySelector('[data-action="close-modal"]').click();

  // citation click -> opens the day and highlights the cited text
  doc.querySelector('.citation-link[data-citation="c1"]').click();
  await waitFor(() => doc.querySelector('.tl-day[data-timeline-day="5"]').open, 5000, "cited day opened");
  await waitFor(() => doc.querySelector('#tlBody-5 mark[data-citation-ids~="c1"]'), 5000, "cited text highlighted");
  assert(doc.querySelector('#tlBody-5 .doc-text').textContent.includes("Od noci nauzea"), "day document text");
  assert(doc.querySelector('#tlBody-5').textContent.includes("Přijetí: D-3 08:41:00"), "metadata shown for text-less document");
  assert(doc.querySelector('#tlBody-5').textContent.includes("Operace: D+0 08:00:00"), "metadata DTOperace shown");
  assert(!doc.querySelector(".tl-marker"), "no operation/complication tags in the timeline");
  assert(doc.querySelector('#tlBody-5 .doc-time').textContent === "17. 3. 2025 05:43", "document time as date");

  // confirm a suspected complication (multiple grades -> chooser)
  doc.querySelector('[data-action="comp-confirm"][data-id="a.C2"]').click();
  await waitFor(() => doc.querySelector('[data-action="confirm-grade"]'), 3000, "grade chooser");
  doc.querySelector('[data-action="confirm-grade"][data-grade="II"]').click();
  await waitFor(
    () => reviewCalls.some((c) => c.id === "a.C2" && c.action === "confirm" && c.body.grade === "II"),
    5000,
    "confirm API call"
  );
  await waitFor(
    () => doc.querySelector('.comp-mini[data-comp-id="a.C2"][data-status="confirmed"]'),
    5000,
    "confirmed card"
  );
  var confirmedCardEl = doc.querySelector('.comp-mini[data-comp-id="a.C2"]');
  assert(!confirmedCardEl.querySelector('[data-action="comp-reject"]'), "no reject after confirmation");
  assert(!confirmedCardEl.querySelector('[data-action="comp-regrade"]'), "no regrade after confirmation");

  // revoke the confirmation (Odvolat potvrzení)
  const confirmedCard = doc.querySelector('.comp-mini[data-comp-id="a.C2"]');
  await waitFor(() => confirmedCard.querySelector('[data-action="comp-undo"]'), 5000, "revoke button");
  assert(confirmedCard.textContent.includes("Odvolat potvrzení"), "revoke label on the confirmed card");
  confirmedCard.querySelector('[data-action="comp-undo"]').click();
  await waitFor(() => reviewCalls.some((c) => c.id === "a.C2" && c.action === "undo"), 5000, "undo API call");
  await waitFor(() => doc.querySelector('.comp-mini[data-comp-id="a.C2"][data-status="ai_suspected"]'), 5000, "undo reflected after refresh");
  var revertedCard = doc.querySelector('.comp-mini[data-comp-id="a.C2"]');
  assert(!!revertedCard.querySelector('[data-action="comp-confirm"]'), "confirm back after revoke");
  assert(!!revertedCard.querySelector('[data-action="comp-reject"]'), "reject back after revoke");
  assert(!!revertedCard.querySelector('[data-action="comp-regrade"]'), "regrade back after revoke");

  // reject with reason dialog (a.C2 is back to suspected after the revoke)
  doc.querySelector('[data-action="comp-reject"][data-id="a.C2"]').click();
  await waitFor(() => doc.getElementById("compRejectForm"), 3000, "reject dialog");
  doc.getElementById("compRejectText").value = "Fyziologická reakce.";
  doc.getElementById("compRejectForm").dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));
  await waitFor(() => reviewCalls.some((c) => c.id === "a.C2" && c.action === "reject"), 5000, "reject API call");
  await waitFor(() => doc.querySelector(".rejected-block"), 5000, "rejected proposals");

  // visit mode + plan + auto-save
  doc.querySelector(".visit-btn").click();
  await waitFor(() => doc.getElementById("visitNoteInput"), 5000, "visit screen");
  assert(doc.body.textContent.includes("Farmakoterapie"), "medication also in visit mode");
  await waitFor(() => !doc.getElementById("visitNoteStatus").textContent.includes("Načítám"), 5000, "note loaded");
  assert(doc.querySelector(".note-plan").textContent.includes("mobilizace, RHB"), "plan from previous epikríza");
  const ta = doc.getElementById("visitNoteInput");
  ta.value = "Dnes kontrola rány.";
  ta.dispatchEvent(new window.Event("input", { bubbles: true }));
  await waitFor(() => doc.getElementById("visitNoteStatus").textContent.includes("Uloženo"), 5000, "auto-save");
  assert(noteStore[new Date().toISOString().slice(0, 10)] === undefined || Object.values(noteStore).some((n) => n.text === "Dnes kontrola rány."), "note saved via PUT");

  // paste yesterday's record -> in-app confirmation modal (never window.confirm)
  doc.querySelector('[data-action="paste-yesterday"]').click();
  await waitFor(() => doc.querySelector('[data-action="paste-yesterday-confirm"]'), 3000, "paste confirm modal");
  assert(doc.querySelector(".modal").textContent.includes("Nahradit ho včerejším záznamem"), "modal asks before replacing");
  doc.querySelector('[data-action="paste-yesterday-confirm"]').click();
  await waitFor(() => doc.getElementById("visitNoteInput").value.includes("EPIKRÍZA: 23. 3. 2025"), 3000, "note replaced with yesterday's record");
  // the note belongs to the day of the hospitalization from the server (not the phone's calendar)
  assert(noteStore[DAILY_DATE] && noteStore[DAILY_DATE].text === "Dnes kontrola rány.", "draft saved for the record day");

  // paste yesterday's record (replaces the text after confirmation) and save into the documentation
  window.confirm = () => true;
  doc.querySelector('[data-action="paste-yesterday"]').click();
  assert(doc.getElementById("visitNoteInput").value === YESTERDAY_RECORD, "yesterday's record pasted");
  doc.getElementById("visitNoteInput").value = YESTERDAY_RECORD + " Dnes bez obtíží.";
  doc.getElementById("visitNoteInput").dispatchEvent(new window.Event("input", { bubbles: true }));
  doc.querySelector('[data-action="save-daily"]').click();
  await waitFor(() => dailyPosts.length === 1, 5000, "daily record POST");
  assert(dailyPosts[0].date === DAILY_DATE && dailyPosts[0].text === YESTERDAY_RECORD + " Dnes bez obtíží.", "saved text and day");
  await waitFor(() => doc.getElementById("dailySavedInfo"), 5000, "saved info");
  assert(doc.getElementById("dailySavedInfo").textContent.includes("Uloženo do dokumentace"), "saved into the documentation");

  assert(errors.length === 0, "no JS errors: " + errors.join(" | "));
  window.close();
  console.log("smoke: OK");
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
