import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
API = "/api/v1"


def enc_of(client, h, pid):
    return client.get(f"{API}/patients/{pid}/encounters", headers=h).json()[0]["id"]


# ---------------------------------------------------------------- auth


def test_login_and_me(client, doctor):
    assert client.post(f"{API}/auth/login", json={"login": "lekar", "password": "spatne"}).status_code == 401
    me = client.get(f"{API}/me", headers=doctor).json()
    assert me["role"] == "doctor" and me["display_name"].startswith("MUDr.")
    assert client.get(f"{API}/me").status_code == 401
    assert client.get(f"{API}/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401


# ---------------------------------------------------------------- search and favorites


def test_search_diacritics_rc_and_id(client, doctor):
    names = lambda q: [p["name"] for p in client.get(f"{API}/patients", params={"q": q}, headers=doctor).json()]  # noqa: E731
    assert names("dvorak") == ["Petr Dvořák"]
    jana = client.get(f"{API}/patients", params={"q": "jana"}, headers=doctor).json()[0]
    assert jana["room"] is None  # web does not need (and should not pay for) the room parse
    jana = client.get(f"{API}/patients", params={"q": "jana", "with_room": "true"}, headers=doctor).json()[0]
    assert jana["room"] == "standardní oddělení"  # parsed from the newest Epikríza
    assert jana["ward"] == "standardní oddělení" and jana["room_number"] is None
    assert names("Dvoř") == ["Petr Dvořák"]
    assert names("jana nov") == ["Jana Nováková"]
    assert names("995314") == ["Jana Nováková"]
    assert names("995314/00") == ["Jana Nováková"]
    assert names("SYN-0010") == ["Josef Černý"]
    assert names("pat-07") == ["Alena Horáková"]
    assert names("xyz") == []


def test_favorites(client, doctor, doctor2, staff):
    favs = [p["id"] for p in client.get(f"{API}/me/favorites", headers=doctor).json()]
    assert favs == ["pat-01", "pat-04"]
    assert client.put(f"{API}/me/favorites/pat-03", headers=doctor).status_code == 204
    assert "pat-03" in [p["id"] for p in client.get(f"{API}/me/favorites", headers=doctor).json()]
    assert client.get(f"{API}/me/favorites", headers=doctor2).json() == []  # per doctor
    assert client.delete(f"{API}/me/favorites/pat-03", headers=doctor).status_code == 204
    assert client.put(f"{API}/me/favorites/neexistuje", headers=doctor).status_code == 404
    assert client.get(f"{API}/me/favorites", headers=staff).status_code == 403
    assert client.put(f"{API}/me/favorites/pat-01", headers=staff).status_code == 403


# ---------------------------------------------------------------- patient header


def test_patient_header_grades(client, doctor):
    g = {pid: client.get(f"{API}/patients/{pid}", headers=doctor).json()["overall_grade"]
         for pid in ("pat-01", "pat-03", "pat-04", "pat-05", "pat-06")}
    assert g["pat-01"] == {"tone": "certain", "grade": "I", "suspected_grade": None}
    assert g["pat-03"]["tone"] == "none"  # analysis done, no complication -> green
    assert g["pat-04"] == {"tone": "suspected", "grade": "II", "suspected_grade": "IIIb"}
    assert g["pat-05"]["grade"] == "IVa"
    assert g["pat-06"]["tone"] == "unavailable"  # never analysed -> never "Bez komplikací"
    d = client.get(f"{API}/patients/pat-01", headers=doctor).json()
    assert d["rc"].startswith("99") and d["gender"] == "female" and d["phone"]
    assert any("PNC" in a["text"] for a in d["allergies"])
    assert "C25.0" in d["admission_reason"]
    assert d["room"] == "standardní oddělení" and d["latest_epikriza_day"] == 10
    assert d["ward"] == "standardní oddělení" and d["room_number"] is None
    assert d["latest_plan"] == "nadále sledování, RHB"
    assert d["death_date"] is None


def test_visit_note_roundtrip(client, doctor, staff):
    eid = enc_of(client, doctor, "pat-01")
    empty = client.get(f"{API}/encounters/{eid}/visit-note", params={"date": "2026-11-28"}, headers=doctor)
    assert empty.status_code == 200 and empty.json()["text"] == ""
    saved = client.put(
        f"{API}/encounters/{eid}/visit-note",
        headers=doctor,
        json={"date": "2026-11-28", "text": "Dnes kontrola rány, bez horečky."},
    )
    assert saved.status_code == 200 and saved.json()["updated_by"].startswith("MUDr.")
    latest = client.get(f"{API}/encounters/{eid}/visit-note", params={"date": "2026-11-28"}, headers=doctor).json()
    assert latest["text"].startswith("Dnes kontrola") and latest["updated_at"]
    assert client.put(f"{API}/encounters/{eid}/visit-note", headers=staff,
                      json={"date": "2026-11-28", "text": "x"}).status_code == 403
    assert client.get(f"{API}/encounters/{eid}/visit-note", params={"date": "28.11.2026"},
                      headers=doctor).status_code == 422


def test_consents_and_encounters(client, doctor):
    cons = client.get(f"{API}/patients/pat-01/consents", headers=doctor).json()
    assert len(cons) == 4 and {c["status"] for c in cons} == {"udělen", "odmítnut"}
    assert client.get(f"{API}/patients/pat-03/consents", headers=doctor).json() == []
    encs = client.get(f"{API}/patients/pat-02/encounters", headers=doctor).json()
    assert [e["case_id"] for e in encs] == ["SYN-0004", "SYN-0006"]
    assert encs[0]["is_current"] and not encs[1]["is_current"]
    assert encs[1]["overall_grade"]["tone"] == "none"


# ---------------------------------------------------------------- complications and roles


def test_complications_table(client, doctor):
    eid = enc_of(client, doctor, "pat-04")
    r = client.get(f"{API}/encounters/{eid}/complications", headers=doctor).json()
    assert r["analysis"]["state"] == "done"
    a = r["analysis"]
    assert {w["code"] for w in a["warning_details"]} == set(a["warnings"])
    assert all(w["severity"] in ("info", "warning", "critical") and w["message"] for w in a["warning_details"])
    rows = r["complications"]
    assert [x["day"] for x in rows] == [2, 6]  # sorted by day
    assert rows[0]["status"] == "ai_certain" and rows[0]["grade"] == "II"
    assert rows[1]["status"] == "ai_suspected" and rows[1]["grade_candidates"] == ["IIIb"]
    assert rows[1]["complication_quotes"][0]["text"] == "CT: kolekce v okolí anastomózy s únikem kontrastu"
    assert rows[0]["history"][0]["action"] == "ai_proposal"


def test_patient_sees_only_confirmed_and_only_self(client, patient, doctor):
    d = client.get(f"{API}/patients/pat-01", headers=patient).json()
    assert d["name"] == "Jana Nováková"
    eid = d["current_encounter_id"]
    r = client.get(f"{API}/encounters/{eid}/complications", headers=patient).json()
    assert all(c["status"] in ("confirmed", "regraded") for c in r["complications"])
    assert len(r["complications"]) == 1 and r["complications"][0]["history"] == []
    assert client.get(f"{API}/patients/pat-02", headers=patient).status_code == 403
    other = enc_of(client, doctor, "pat-04")
    assert client.get(f"{API}/encounters/{other}/complications", headers=patient).status_code == 403
    assert client.get(f"{API}/patients", headers=patient).status_code == 403


def test_patient_does_not_see_unreviewed(client, container):
    """pat-04 has only AI proposals: as a patient-role view, nothing is shown and the
    header says 'pending review', never 'no complications'."""
    eid = container.clinical.encounters("pat-04")[0]["id"]
    active, _ = container.results.complications(eid, "patient")
    assert active == []
    assert container.results.overall_grade(eid, "patient").tone == "pending_review"


def test_staff_read_only(client, staff, doctor):
    eid = enc_of(client, staff, "pat-04")
    r = client.get(f"{API}/encounters/{eid}/complications", headers=staff)
    assert r.status_code == 200
    cid = r.json()["complications"][1]["id"]
    assert client.post(f"{API}/complications/{cid}/confirm", headers=staff).status_code == 403
    assert client.post(f"{API}/complications/{cid}/reject", headers=staff,
                       json={"reason_code": "other"}).status_code == 403
    assert client.post(f"{API}/encounters/{eid}/analyses", headers=staff).status_code == 403


# ---------------------------------------------------------------- review actions


def test_review_flow_versions_and_audit(client, doctor, container):
    eid = enc_of(client, doctor, "pat-04")
    rows = client.get(f"{API}/encounters/{eid}/complications", headers=doctor).json()["complications"]
    susp = rows[1]["id"]
    obs_id = susp.replace(".", "-").lower().replace("-c2", "-c2") + "-grade"
    obs_id = f"{rows[1]['analysis_id']}-c2-grade"
    v_before = len(container.fhir.history("Observation", obs_id))

    r = client.post(f"{API}/complications/{susp}/confirm", headers=doctor)
    assert r.status_code == 200 and r.json()["status"] == "confirmed" and r.json()["grade"] == "IIIb"
    assert r.json()["can_undo"]
    hist = container.fhir.history("Observation", obs_id)
    assert len(hist) == v_before + 1 and hist[-1]["status"] == "final"
    assert hist[0]["status"] == "preliminary"  # original AI output kept
    header = client.get(f"{API}/patients/pat-04", headers=doctor).json()["overall_grade"]
    assert header == {"tone": "certain", "grade": "IIIb", "suspected_grade": None}

    r = client.post(f"{API}/complications/{susp}/undo", headers=doctor)
    assert r.json()["status"] == "ai_suspected"
    assert client.post(f"{API}/complications/{susp}/undo", headers=doctor).status_code == 409

    assert client.post(f"{API}/complications/{susp}/regrade", headers=doctor,
                       json={"grade": "IIIa", "reason_code": "wrong_severity"}).json()["grade"] == "IIIa"
    assert client.post(f"{API}/complications/{susp}/regrade", headers=doctor,
                       json={"grade": "IIIa"}).status_code == 422  # reason required
    r = client.post(f"{API}/complications/{susp}/reject", headers=doctor,
                    json={"reason_code": "not_a_complication", "reason_text": "plánovaná revize"})
    assert r.json()["status"] == "rejected"
    table = client.get(f"{API}/encounters/{eid}/complications", headers=doctor).json()
    assert [c["day"] for c in table["complications"]] == [2]
    assert [c["day"] for c in table["rejected"]] == [6]
    actions = [h["action"] for h in table["rejected"][0]["history"]]
    assert actions == ["ai_proposal", "confirm", "undo", "regrade", "reject"]
    provs = [r for r in container.fhir.search("Provenance") if any(obs_id in t["reference"] for t in r["target"])]
    assert len(provs) >= 5  # AI + 4 physician actions
    assert client.post(f"{API}/complications/neexistuje.C9/confirm", headers=doctor).status_code == 404


def test_remove_and_restore_citation(client, doctor, staff, container):
    eid = enc_of(client, doctor, "pat-02")
    comp = client.get(f"{API}/encounters/{eid}/complications", headers=doctor).json()["complications"][0]
    cid, q = comp["id"], (comp["complication_quotes"] + comp["intervention_quotes"])[0]
    url = f"{API}/complications/{cid}/citations/{q['citation_id']}"
    assert client.post(f"{url}/remove", headers=staff).status_code == 403
    assert client.post(f"{API}/complications/{cid}/citations/cit-neexistuje/remove", headers=doctor).status_code == 404

    r = client.post(f"{url}/remove", headers=doctor, json={"reason_text": "jiná událost"}).json()
    shown = [x["citation_id"] for x in r["complication_quotes"] + r["intervention_quotes"]]
    assert q["citation_id"] not in shown and [x["citation_id"] for x in r["removed_quotes"]] == [q["citation_id"]]
    assert r["status"] == comp["status"]  # removing a citation does not change the grade decision
    assert r["history"][-1]["action"] == "remove_citation" and q["text"] in r["history"][-1]["detail"]
    # stored with its position in the original text -> applies to later re-analyses as well
    rec = container.app.list_review_actions(complication_id=cid)[-1]
    assert (rec["document_id"], rec["start"], rec["end"]) == (q["document_id"], q["start"], q["end"])
    assert ("Encounter" not in eid) and (q["document_id"], q["start"], q["end"]) in container.results.removed_spans(eid)
    # the highlight disappears from the document
    doc = client.get(f"{API}/encounters/{eid}/documents/{q['document_id']}", headers=doctor).json()
    assert q["citation_id"] not in [h["citation_id"] for h in doc["highlights"]]

    r = client.post(f"{url}/restore", headers=doctor).json()
    assert q["citation_id"] in [x["citation_id"] for x in r["complication_quotes"] + r["intervention_quotes"]]
    assert r["removed_quotes"] == []
    # undo of a removal works like any other action
    client.post(f"{url}/remove", headers=doctor)
    r = client.post(f"{API}/complications/{cid}/undo", headers=doctor).json()
    assert r["removed_quotes"] == [] and r["status"] == comp["status"]


def test_reject_requires_reason(client, doctor):
    eid = enc_of(client, doctor, "pat-05")
    cid = client.get(f"{API}/encounters/{eid}/complications", headers=doctor).json()["complications"][0]["id"]
    assert client.post(f"{API}/complications/{cid}/reject", headers=doctor, json={}).status_code == 422


# ---------------------------------------------------------------- timeline, days, documents


def test_timeline_and_day_highlights(client, doctor, container):
    eid = enc_of(client, doctor, "pat-01")
    t = client.get(f"{API}/encounters/{eid}/timeline", headers=doctor).json()
    days = {d["day"]: d for d in t["days"]}
    assert t["operation_day"] == 0 and days[0]["is_operation"]
    assert days[t["admission_day"]]["is_admission"] and days[t["discharge_day"]]["is_discharge"]
    assert days[5]["complication_tone"] == "certain" and days[5]["complication_quote"] == "Od noci nauzea, 2x zvracela"
    assert days[21]["section"] == "after_discharge"
    detail = client.get(f"{API}/encounters/{eid}/days/D+5", headers=doctor).json()
    assert detail["complications"] and detail["documents"]
    doc = detail["documents"][0]
    assert doc["highlights"]
    for h in doc["highlights"]:  # critical: highlights point to the exact quote
        assert doc["text"][h["start"]:h["end"]] in {"Od noci nauzea, 2x zvracela", "odvedeno 300 ml stagnační sekrece",
                                                    "opětovně zavedena NGS", "antiemetika (Degan, Torecan)"}
    assert {h["kind"] for h in doc["highlights"]} == {"complication", "intervention"}
    assert client.get(f"{API}/encounters/{eid}/days/5", headers=doctor).json()["day"] == 5
    assert client.get(f"{API}/encounters/{eid}/days/x5", headers=doctor).status_code == 422
    one = client.get(f"{API}/documents/{doc['id']}", headers=doctor).json()
    assert one["text"] == doc["text"]


def test_document_metadata_for_textless_docs(client, doctor):
    """Documents without an attachment expose their source <Metadata> items."""
    eid = enc_of(client, doctor, "pat-01")
    detail = client.get(f"{API}/encounters/{eid}/days/D-3", headers=doctor).json()
    metas = [d["metadata"] for d in detail["documents"] if not d["text"] and d["metadata"]]
    assert metas, "text-less documents must carry metadata"
    keys = set().union(*(m.keys() for m in metas))
    assert "DTOperace" in keys and "DTPrijeti" in keys


def test_operation_and_medication(client, doctor):
    eid = enc_of(client, doctor, "pat-01")
    op = client.get(f"{API}/encounters/{eid}/operation", headers=doctor).json()
    assert op["protocols"] and "O P E R A Č N Í" in op["protocols"][0]["text"]
    assert op["no_complications_stated"]["text"] == "peroperačně bez komplikací"
    assert [e["quote"]["text"] for e in op["events"]] == ["Peroperačně podána 1 TU erymasy"]
    med = client.get(f"{API}/encounters/{eid}/medication", headers=doctor).json()
    by = {(m["name"], m["phase"]): m for m in med["items"]}
    assert by[("cefazolin", "perioperative")]["category"] == "antibiotic"
    assert ("Controloc", "preoperative") in by
    assert by[("CLEXANE", "discharge")]["source"] == "eRecept"
    assert med["allergies"][0]["substance"] == "PNC"
    eid6 = enc_of(client, doctor, "pat-06")  # never analysed -> eRecept only
    med6 = client.get(f"{API}/encounters/{eid6}/medication", headers=doctor).json()
    assert med6["analysis_state"] == "none" and all(m["source"] == "eRecept" for m in med6["items"])


def test_complications_endpoint_is_fast(client, doctor):
    eid = enc_of(client, doctor, "pat-04")
    t0 = time.perf_counter()
    for _ in range(5):
        client.get(f"{API}/encounters/{eid}/complications", headers=doctor)
    assert (time.perf_counter() - t0) / 5 < 0.5


# ---------------------------------------------------------------- analyses and imports


def test_rerun_analysis(client, doctor, container):
    eid = enc_of(client, doctor, "pat-06")
    r = client.post(f"{API}/encounters/{eid}/analyses", headers=doctor)
    assert r.status_code == 202
    container.jobs.wait()
    job = client.get(f"{API}/analyses/{r.json()['id']}", headers=doctor).json()
    assert job["status"] == "failed" and "fixture" in job["error"]  # no LLM and no fixtures for SYN-0005
    table = client.get(f"{API}/encounters/{eid}/complications", headers=doctor).json()
    assert table["analysis"]["state"] == "failed"
    assert client.get(f"{API}/patients/pat-06", headers=doctor).json()["overall_grade"]["tone"] == "unavailable"


def test_import_xml(client, admin, doctor, container):
    xml = (REPO / "dataset" / "synthetic" / "SYN-0003_documents_content.xml").read_bytes()
    r = client.post(f"{API}/imports", headers=admin, files=[("files", ("SYN-0003_documents_content.xml", xml, "application/xml"))])
    assert r.status_code == 202
    iid = r.json()["imports"][0]["id"]
    container.jobs.wait()
    rec = client.get(f"{API}/imports/{iid}", headers=admin).json()
    assert rec["status"] == "done" and rec["encounter_ids"] == ["enc-syn-0003"]
    stored = list((container.settings.data_dir / "imports").glob("*/SYN-0003*"))
    assert stored and stored[0].read_bytes() == xml  # original kept unchanged
    assert client.post(f"{API}/imports", headers=admin, files=[("files", ("x.txt", b"hello", "text/plain"))]).status_code == 422


def test_openapi_has_schemas(client):
    spec = client.get("/openapi.json").json()
    assert "Complication" in spec["components"]["schemas"]
    assert "/api/v1/encounters/{encounter_id}/timeline" in spec["paths"]


def test_erecept_item_opens_its_source_record(client, doctor):
    eid = enc_of(client, doctor, "pat-01")
    meds = client.get(f"{API}/encounters/{eid}/medication", headers=doctor).json()["items"]
    rx = [m for m in meds if m["source"] == "eRecept"]
    assert rx and all(m["quote"] for m in rx)  # every eRecept item links to its RCP.Lek record
    q = rx[0]["quote"]
    assert q["document_type"] == "RCP.Lek" and q["text"] == f"LekNazev: {rx[0]['name']}"
    doc = client.get(f"{API}/encounters/{eid}/documents/{q['document_id']}", headers=doctor).json()
    assert doc["document_type"] == "RCP.Lek" and doc["document_type_label"] == "eRecept"
    assert doc["text"][q["start"]:q["end"]] == q["text"]  # exact position in the record
    assert "ATC: " in doc["text"] and "Davkovani: " in doc["text"]


# ---------------------------------------------------------------- management statistics


def test_stats_only_for_management_and_admin(client, management, admin, doctor, staff, patient):
    url = f"{API}/stats/pancreas-resections"
    for h in (doctor, staff, patient):
        assert client.get(url, headers=h).status_code == 403
    assert client.get(url).status_code == 401
    assert client.get(url, headers=admin).status_code == 200
    t = client.get(url, headers=management).json()
    assert t["indicator_code"] == "VUK_CHI_003_21"
    assert t["title"] == "Porovnání výstupů dle oddělení"
    assert len(t["columns"]) == 27
    assert t["reference"]["cells"]["std_mortality_90"]["text"] == "6,64 %"
    # one counted hospitalization per patient: pat-02 has two -> only the first one counts.
    # Other tests in this module may import more cases, so compare with the patient list.
    patients = client.get(f"{API}/patients", headers=doctor).json()
    assert len(patients) >= 7
    assert t["total"]["n"] == len(patients)
    assert [r["label"] for r in t["rows"]] == ["Chirurgická klinika"]
    assert any("opakovaná hospitalizace" in n for n in t["notes"])
    dist = t["cdc_distribution"][-1]
    assert dist["n"] == len(patients) and dist["not_analysed"] >= 1  # Karel Veselý has no analysis


def test_stats_filters(client, management):
    url = f"{API}/stats/pancreas-resections"
    t = client.get(url, params={"group_by": "operation"}, headers=management).json()
    assert t["group_by"] == "operation" and t["rows"]
    assert client.get(url, params={"group_by": "nesmysl"}, headers=management).status_code == 422
    assert client.get(url, params={"year_from": 2021, "year_to": 2020}, headers=management).status_code == 422
    empty = client.get(url, params={"year_from": 2099}, headers=management).json()
    assert empty["total"]["n"] == 0 and empty["rows"] == []


def test_management_sees_no_patients(client, management):
    assert client.get(f"{API}/me", headers=management).json()["role"] == "management"
    assert client.get(f"{API}/patients", headers=management).status_code == 403
    assert client.get(f"{API}/patients/pat-01", headers=management).status_code == 403
    assert client.get(f"{API}/patients/pat-01/encounters", headers=management).status_code == 403


def test_op_date_for_real_dates_in_ui(client, doctor):
    encs = client.get(f"{API}/patients/pat-01/encounters", headers=doctor).json()
    assert encs[0]["op_date"] == "2020-01-06"  # parser anchor D+0
    eid = encs[0]["id"]
    assert client.get(f"{API}/encounters/{eid}/timeline", headers=doctor).json()["op_date"] == "2020-01-06"
    assert client.get(f"{API}/encounters/{eid}/medication", headers=doctor).json()["op_date"] == "2020-01-06"


def test_stats_operator_drill_down(client, management):
    t = client.get(f"{API}/stats/pancreas-resections", headers=management).json()
    assert all("children" in r for r in t["rows"])  # demo seed has no operators -> "Operatér neuveden"
    assert t["rows"][0]["children"][0]["kind"] == "subgroup"
    by_op = client.get(f"{API}/stats/pancreas-resections", params={"group_by": "operator"}, headers=management).json()
    assert by_op["group_by"] == "operator" and by_op["rows"]


# ---------------------------------------------------------------- today's record (denní záznam)


def test_daily_record_paste_yesterday_and_save_to_fhir(client, doctor, staff, patient, container):
    eid = enc_of(client, doctor, "pat-07")
    url = f"{API}/encounters/{eid}/daily-record"
    v = client.get(url, headers=doctor).json()
    # finished demo hospitalization -> simulated today = day after the last epicrisis
    assert v["simulated"] is True and v["text"] == "" and v["saved"] is None
    prev = v["previous"]
    assert prev and prev["day"] == v["day"] - 1 and prev["text"].startswith("EPIKRÍZA") and not prev["written_in_app"]
    assert client.get(url, headers=staff).status_code == 200
    assert client.get(url, headers=patient).status_code == 403

    text = prev["text"] + "\nDnes: afebrilní, rána klidná."
    assert client.post(url, json={"text": text}, headers=staff).status_code == 403
    saved = client.post(url, json={"text": text}, headers=doctor).json()
    assert saved["date"] == v["date"] and saved["text"] == text
    assert saved["saved"]["version"] == "1" and saved["saved"]["saved_by"]
    assert saved["analysis_outdated"] is True  # pat-07 has an analysis from before

    # FHIR DocumentReference like the parser's (type, relative day, encounter)
    doc = container.fhir.get("DocumentReference", saved["saved"]["document_id"])
    assert doc["type"]["text"] == "INP.Epikriza" and doc["context"]["encounter"][0]["reference"] == f"Encounter/{eid}"
    assert doc["meta"]["tag"][0]["code"] == "app-entered"
    rel = next(e for e in doc["extension"] if e["url"].endswith("source-relative-datetime"))
    assert rel["extension"][0]["valueString"].startswith(f"D+{v['day']} ")

    # the new day is in the timeline and its documents
    days = client.get(f"{API}/encounters/{eid}/timeline", headers=doctor).json()["days"]
    assert v["day"] in [d["day"] for d in days]
    detail = client.get(f"{API}/encounters/{eid}/days/{v['day']}", headers=doctor).json()
    assert any(d["document_type"] == "INP.Epikriza" and d["text"] == text for d in detail["documents"])

    # saving again the same day = new version of the same document (history kept)
    again = client.post(url, json={"date": v["date"], "text": text + " Oprava."}, headers=doctor).json()
    assert again["saved"]["document_id"] == saved["saved"]["document_id"] and again["saved"]["version"] == "2"
    assert len(container.fhir.history("DocumentReference", saved["saved"]["document_id"])) == 2

    # the next day offers today's record as "yesterday"
    from datetime import date, timedelta
    nxt = (date.fromisoformat(v["date"]) + timedelta(days=1)).isoformat()
    n = client.get(url, params={"date": nxt}, headers=doctor).json()
    assert n["previous"]["written_in_app"] is True and n["previous"]["text"].endswith("Oprava.")
    assert client.post(url, json={"text": ""}, headers=doctor).status_code == 422
    assert client.get(url, params={"date": "zitra"}, headers=doctor).status_code == 422


def test_daily_record_draft_is_prefilled(client, doctor):
    eid = enc_of(client, doctor, "pat-03")
    url = f"{API}/encounters/{eid}/daily-record"
    v = client.get(url, headers=doctor).json()
    client.put(f"{API}/encounters/{eid}/visit-note", json={"date": v["date"], "text": "Krátká poznámka z vizity"}, headers=doctor)
    v2 = client.get(url, headers=doctor).json()
    assert v2["text"] == "Krátká poznámka z vizity" and v2["saved"] is None and v2["draft_updated_by"]
