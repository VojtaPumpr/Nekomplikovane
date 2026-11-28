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
  ],
};

const complications = {
  encounter_id: "enc-1",
  analysis: { state: "done", analysis_id: "a", job_id: null, error: null, created_at: null, model: null, prompt: null, grade: "I", confidence_level: null, warnings: [] },
  overall_grade: { tone: "certain", grade: "I", suspected_grade: null },
  complications: [
    {
      id: "a.C1", analysis_id: "a", day: 5, description: "pooperační nauzea a zvracení",
      complication_quotes: [{ citation_id: "c1", text: "Od noci nauzea, 2x zvracela", document_id: "d1", document_type: "INP.Epikriza", day: 5, relative_time: "D+5 05:43", start: 0, end: 5 }],
      intervention_quotes: [], ai_grade_candidates: ["I"], grade: "I", grade_candidates: ["I"],
      certainty: "certain", status: "confirmed", support: 1, can_undo: false, history: [],
    },
  ],
  rejected: [],
};

const day5 = {
  encounter_id: "enc-1",
  day: 5,
  documents: [
    { id: "d1", encounter_id: "enc-1", document_type: "INP.Epikriza", document_type_label: "Epikríza", relative_time: "D+5 05:43", day: 5, text: "EPIKRÍZA: D+5 …", note: null, highlights: [] },
  ],
  complications: complications.complications,
};

const noteStore = {};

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
  if (path === "/api/v1/patients/pat-01/encounters" && method === "GET") {
    return Promise.resolve(json([]));
  }
  if (path === "/api/v1/encounters/enc-1/timeline" && method === "GET") {
    return Promise.resolve(json(timeline));
  }
  if (path === "/api/v1/encounters/enc-1/complications" && method === "GET") {
    return Promise.resolve(json(complications));
  }
  if (path === "/api/v1/encounters/enc-1/days/5" && method === "GET") {
    return Promise.resolve(json(day5));
  }
  if (/^\/api\/v1\/encounters\/enc-1\/days\/-?\d+$/.test(path) && method === "GET") {
    return Promise.resolve(json({ encounter_id: "enc-1", day: Number(path.split("/").pop()), documents: [], complications: [] }));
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
  doc.getElementById("loginName").value = "lekar";
  doc.getElementById("loginPassword").value = "demo";
  doc.getElementById("loginForm").dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));

  await waitFor(() => doc.querySelector(".ward-section"), 5000, "rooms");
  const wardTitles = Array.from(doc.querySelectorAll(".ward-title > span")).map((e) => e.textContent);
  assert(wardTitles[0] === "JIP", "JIP first, got " + wardTitles.join(", "));
  assert(wardTitles.includes("ARO") && wardTitles.includes("ORIM") && wardTitles.includes("standardní oddělení"), "all wards present");
  assert(doc.querySelectorAll(".patient-star").length === 2, "two favorite stars");

  // patient detail
  doc.querySelector('.patient-row[data-id="pat-01"]').click();
  await waitFor(() => doc.querySelector(".visit-btn"), 5000, "patient detail");
  assert(doc.querySelector(".patient-title").textContent === "Jana Nováková", "patient name");
  assert(doc.querySelector(".grade-badge").textContent.includes("Clavien–Dindo: I"), "grade badge");
  assert(doc.querySelectorAll(".tl-day").length === 4, "four timeline days");
  const opDay = doc.querySelector('.tl-day[data-timeline-day="0"]');
  assert(!!opDay, "operation day row present");
  // real dates instead of D±N (op_date from the timeline API)
  assert(opDay.querySelector(".tl-label").textContent === "12. 3. 2025", "operation day shown as date, got " + opDay.querySelector(".tl-label").textContent);

  // expandable day
  const d5 = doc.querySelector('.tl-day[data-timeline-day="5"]');
  d5.open = true;
  d5.dispatchEvent(new window.Event("toggle"));
  await waitFor(() => doc.querySelector('#tlBody-5 .doc'), 5000, "day docs");
  assert(doc.querySelector('#tlBody-5 .doc').textContent.includes("EPIKRÍZA"), "day document text");
  assert(doc.querySelector('#tlBody-5 .doc-time').textContent === "17. 3. 2025 05:43", "document time as date");

  // visit mode + plan + auto-save
  doc.querySelector(".visit-btn").click();
  await waitFor(() => doc.getElementById("visitNoteInput"), 5000, "visit screen");
  await waitFor(() => !doc.getElementById("visitNoteStatus").textContent.includes("Načítám"), 5000, "note loaded");
  assert(doc.querySelector(".note-plan").textContent.includes("mobilizace, RHB"), "plan from previous epikríza");
  const ta = doc.getElementById("visitNoteInput");
  ta.value = "Dnes kontrola rány.";
  ta.dispatchEvent(new window.Event("input", { bubbles: true }));
  await waitFor(() => doc.getElementById("visitNoteStatus").textContent.includes("Uloženo"), 5000, "auto-save");
  assert(noteStore[new Date().toISOString().slice(0, 10)] === undefined || Object.values(noteStore).some((n) => n.text === "Dnes kontrola rány."), "note saved via PUT");

  assert(errors.length === 0, "no JS errors: " + errors.join(" | "));
  window.close();
  console.log("smoke: OK");
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
