"""Generate SYNTHETIC LLM fixtures for the demo (backend/tests/fixtures/llm_demo/).

The content (which complication, which quote, which treatment type) is written by hand
below; the script only looks up the segment ID (``Dxx:Ly``) where each verbatim quote
occurs, so the fixtures are consistent with the segmentation. Every file is marked
``"_synthetic": true`` – these are NOT real model outputs.

    python scripts/make_demo_fixtures.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "backend"), str(REPO / "src")]

from cdc_harness.case import case_from_xml  # noqa: E402
from cdc_harness.prep.segment import prepare_case  # noqa: E402

OUT = REPO / "backend" / "tests" / "fixtures" / "llm_demo"
NOTE = "Ručně navržený (syntetický) výstup LLM pro demo – NEJDE o skutečnou odpověď modelu."
N_RUNS = 5

# complication: (description, onset, evidence[(day, quote)], treatments[(type, anesthesia, day, quote, detail)],
#                icu_admitted, organ_count, organs, organ_evidence[(day, quote)], runs)
DEMO = {
    "SYN-0002": [
        ("akutní renální selhání s oligurií", 6,
         [(6, "Oligurie, kreatinin 281 µmol/l"), (6, "bez odpovědi na volumoterapii a diuretika")],
         [("icu_management", "not_applicable", 6, "Překlad na ORIM, zahájena CVVHDF.", "překlad na ORIM, CVVHDF")],
         True, 1, ["ledviny"], [(7, "ORIM: CVVHDF, kreatinin 472, oběhově stabilní, spontánní ventilace.")], {1, 2, 3, 4, 5}),
    ],
    "SYN-0004": [
        ("intraabdominální absces v subhepatiu", 7,
         [(7, "ohraničená kolekce 4,9 cm v subhepatiu s plynovými bublinkami - absces")],
         [("intervention_radiological", "local", 8, "Po drenáži pod CT kontrolou v LA (pigtail 10F)", "CT navigovaná drenáž"),
          ("other_drug", "not_applicable", 8, "ATB (Tazocin 4,5 g i.v. á 8 h, dle citlivosti)", "léčebná ATB")],
         False, 0, [], [], {1, 2, 3, 4, 5}),
    ],
    "SYN-0010": [
        ("nově vzniklá fibrilace síní", 2,
         [(2, "na monitoru FiS s RCHK 140/min")],
         [("other_drug", "not_applicable", 2, "Zahájen amiodaron i.v.", "amiodaron")],
         False, 0, [], [], {1, 2, 3, 4, 5}),
        ("insuficience pankreatické anastomózy s kolekcí", 6,
         [(6, "CT: kolekce v okolí anastomózy s únikem kontrastu"), (6, "Indikována relaparotomie.")],
         [("intervention_surgical", "general", 7, "Po relaparotomii a resutuře anastomózy", "relaparotomie, resutura")],
         False, 0, [], [], {1, 2, 3}),
    ],
    # Demo uses TRAIN cases only (test split stays held-out for evaluation).
    "SYN-0272": [],  # filled below after inspecting the text (paralytic ileus)
    "SYN-0012": [],
    "SYN-0006": [],
}


def find_segment(prepared, day, quote):
    for d in prepared.documents:
        if day is not None and d.doc.day != day:
            continue
        for s in d.segments:
            if quote in s.text:
                return s.segment_id
    raise SystemExit(f"{prepared.case.case_id}: quote not found on day {day}: {quote!r}")


def find_line(prepared, pattern, phase=None):
    for d in prepared.documents:
        if phase and d.phase != phase:
            continue
        for s in d.segments:
            m = re.search(pattern, s.text)
            if m:
                return s.segment_id, m.group(0)
    return None


def build(case_id: str, comps) -> None:
    prepared = prepare_case(case_from_xml(REPO / "dataset" / "synthetic" / f"{case_id}_documents_content.xml"))
    intra = {"no_complications_stated": None, "events": []}
    hit = find_line(prepared, r"peroperačně bez komplikací")
    if hit:
        intra["no_complications_stated"] = {"segment_id": hit[0], "quote": hit[1]}
    hit = find_line(prepared, r"Peroperačně podána \d+ TU erymasy")
    if hit:
        intra["events"].append({"description": "peroperační transfuze", "segment_id": hit[0], "quote": hit[1]})
    out = OUT / case_id
    out.mkdir(parents=True, exist_ok=True)
    for run in range(1, N_RUNS + 1):
        complications = []
        for i, (desc, onset, ev, tr, icu, count, organs, organ_ev, runs) in enumerate(comps, 1):
            if run not in runs:
                continue
            complications.append({
                "id": f"C{i}", "description": desc, "onset_day": onset,
                "evidence": [{"segment_id": find_segment(prepared, d, q), "quote": q} for d, q in ev],
                "treatments": [{"type": t, "detail": det, "anesthesia": a, "segment_id": find_segment(prepared, d, q), "quote": q}
                               for t, a, d, q, det in tr],
                "icu": {"admitted": icu, "planned": False},
                "organ_dysfunction": {"count": count, "organs": organs,
                                      "evidence": [{"segment_id": find_segment(prepared, d, q), "quote": q} for d, q in organ_ev]},
                "death": False,
            })
        data = {"_synthetic": True, "_description": NOTE, "response": {"complications": complications, "intraoperative": intra}}
        (out / f"extract_{run}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    meds = []
    for pattern, phase, cat, atc in [
        (r"FA: [^\n]+", "preoperative", "other", None),
        (r"ATB profylaxe: cefazolin 2 g i\.v\.", "perioperative", "antibiotic", "J01DB04"),
        (r"LMWH profylaxe do 28 dnů od operace", "discharge", "anticoagulant", None),
        (r"Tazocin 4,5 g i\.v\.", "postoperative", "antibiotic", "J01CR05"),
        (r"amiodaron i\.v\.", "postoperative", "other", "C01BD01"),
    ]:
        hit = find_line(prepared, pattern)
        if hit and "bez pravidelné medikace" not in hit[1]:
            name = {"preoperative": hit[1].removeprefix("FA: ").split(" ")[0]}.get(phase) or hit[1].split(" ")[0 if phase != "perioperative" else 2]
            meds.append({"name": name, "dose": "", "phase": phase, "category": cat, "atc_guess": atc,
                         "segment_id": hit[0], "quote": hit[1]})
    allergies = []
    hit = find_line(prepared, r"Alergie: (?!neguje)[^\n]+")
    if hit:
        sub = hit[1].removeprefix("Alergie: ")
        substance, _, reaction = sub.partition(" - ")
        allergies.append({"substance": substance, "reaction": reaction, "segment_id": hit[0], "quote": hit[1]})
    med = {"_synthetic": True, "_description": NOTE,
           "response": {"medications": meds, "allergies": allergies, "adverse_effects": []}}
    (out / "medication_1.json").write_text(json.dumps(med, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(case_id, "ok", len(comps), "complications,", len(meds), "medications")


if __name__ == "__main__":
    prepared9 = prepare_case(case_from_xml(REPO / "dataset" / "synthetic" / "SYN-0272_documents_content.xml"))
    hit = find_line(prepared9, r"Břicho meteoristické, peristaltika neslyšná, plyny neodchází")
    day9 = next(d.doc.day for d in prepared9.documents if any(s.segment_id == hit[0] for s in d.segments))
    DEMO["SYN-0272"] = [
        ("prolongovaný paralytický ileus", day9,
         [(day9, "Břicho meteoristické, peristaltika neslyšná, plyny neodchází.")],
         [("grade1_drug", "not_applicable", day9, "prokinetika", "prokinetika"),
          ("physiotherapy", "not_applicable", day9, "mobilizace", "mobilizace")],
         False, 0, [], [], {1, 2, 4, 5}),
    ]
    for cid, comps in DEMO.items():
        build(cid, comps)
