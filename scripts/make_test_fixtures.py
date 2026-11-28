"""Syntetické LLM fixtures pro zvolený split – bez LLM klíče.

Pro každý případ ze ``dataset/splits.csv`` se ``split == --split`` zapíše
``extract_1..N.json`` + ``medication_1.json`` do ``backend/tests/fixtures/llm_<split>``.
Pro demo se používá ``train`` (test split zůstává čistý pro evaluaci).

Citace jsou **doslovné výřezy** řádků z původních dokumentů (stejná segmentace, jakou
používá pipeline), popis komplikace a stupeň se berou z ``dataset/labels.csv``. Stupeň
se do výsledku promítne přes vstupy pravidel (léčby / JIP / orgánové selhání / úmrtí),
aby odpovídal labelu. Vše je označené ``_synthetic: true`` – nejde o výstup modelu.

    python scripts/make_test_fixtures.py --split train
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "backend"), str(REPO / "src")]

from cdc_harness.case import case_from_xml  # noqa: E402
from cdc_harness.prep.segment import PHASE_OP, PHASE_POST, PHASE_PRE, prepare_case  # noqa: E402

NOTE = "Syntetický výstup vygenerovaný z dataset/labels.csv a doslovných citací v XML – NEJDE o odpověď modelu."

GRADE_ORDER = ["0", "I", "II", "IIIa", "IIIb", "IVa", "IVb", "V"]
GRADE_NONE = {"0", "none", ""}

STOP = {
    "bez", "komplikaci", "komplikace", "grade", "stupen", "stupne", "pacient", "pacientky",
    "den", "dne", "typu", "typ", "pro", "pri", "po", "na", "ve", "ze", "do", "se", "je",
    "byl", "byla", "bylo", "a", "s", "v", "z", "k", "o", "u",
}
ACRONYMS = {"atb", "ct", "gfs", "upv", "mods", "ngs", "orim", "cvvhdf", "ercp", "jip", "icu", "aki", "dg"}

TREATMENT_KEYWORDS = {
    "II": ["transfuz", "erymas", "parenter", "vyziv", "antibiotik", "atb", "amiodaron", "antipyretik",
           "analgetik", "heparin", "lmwh", "kardioverz", "farmakolog", "substituce", "iont"],
    "IIIa": ["drenaz", "perkutann", "ct navig", "endoskop", "gfs", "ercp", "sgfs", "punkce", "pigtail",
             "ptd", "angiograf", "emboliz", "transhepat"],
    "IIIb": ["relaparotomi", "reoperac", "revizi", "laparotomi", "operační revizi", "operacni revizi"],
}

ORGAN_KEYWORDS = {
    "ledviny": ["ledvin", "renal", "cvvhdf", "dialyz", "oligur", "anuri"],
    "plíce": ["plic", "respir", "upv", "intubac", "ventilac"],
    "oběh": ["oběh", "obeh", "cirkul", "vazopresor", "noradrenalin", "sok"],
    "játra": ["jater", "hepat", "bilirubin"],
    "CNS": ["cns", "neuro", "delir"],
    "koagulace": ["koagul", "dic", "trombocyt"],
}


def fold(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)
    ).lower()


def fold_map(text: str) -> tuple[str, list[int]]:
    out: list[str] = []
    index: list[int] = []
    for i, ch in enumerate(text):
        part = "".join(c for c in unicodedata.normalize("NFKD", ch) if not unicodedata.combining(c)).lower()
        out.append(part)
        index.extend([i] * len(part))
    return "".join(out), index


def label_keywords(raw: str) -> list[str]:
    parts = re.split(r"\s[-–]\s", raw, maxsplit=1)
    text = parts[1] if len(parts) > 1 else raw
    words: list[str] = []
    for word in re.findall(r"[0-9A-Za-zÁ-ž]+", text):
        token = fold(word)
        if (len(token) >= 4 or token in ACRONYMS) and token not in STOP and token not in words:
            words.append(token)
    return words


def description(raw: str) -> str:
    parts = re.split(r"\s[-–]\s", raw, maxsplit=1)
    text = parts[1] if len(parts) > 1 else raw
    return " ".join(text.split()[:15])


def make_quote(segment, keyword: str) -> str | None:
    folded, index = fold_map(segment.text)
    pos = folded.find(keyword)
    if pos < 0:
        return None
    start = index[pos]
    end = index[pos + len(keyword) - 1] + 1
    # Prefer the clause/sentence around the match, capped to 20 words.
    left = max(segment.text.rfind(". ", 0, start), segment.text.rfind("; ", 0, start),
               segment.text.rfind(": ", 0, start), segment.text.rfind(" – ", 0, start))
    left = left + 2 if left != -1 and start - left < 140 else max(0, start - 60)
    rights = [p for p in (segment.text.find(". ", end), segment.text.find("; ", end)) if p != -1]
    right = min(rights) + 1 if rights and min(rights) - end < 160 else min(len(segment.text), end + 120)
    while left > 0 and not segment.text[left - 1].isspace():
        left -= 1
    while right < len(segment.text) and not segment.text[right - 1].isspace():
        right += 1
    quote = segment.text[left:right].strip()
    words = list(re.finditer(r"\S+", quote))
    if len(words) < 3:
        # Krátká klauze (např. zkratka „a.“) – vezmi širší okno kolem nálezu.
        left = max(0, start - 60)
        right = min(len(segment.text), end + 120)
        while left > 0 and not segment.text[left - 1].isspace():
            left -= 1
        while right < len(segment.text) and not segment.text[right - 1].isspace():
            right += 1
        quote = segment.text[left:right].strip()
        words = list(re.finditer(r"\S+", quote))
    if len(words) > 20:
        quote = quote[: words[19].end()]
    return quote.strip() or None


def onset_from(segment, doc) -> int:
    """Prefer an explicit ``D+N`` in the quote, fall back to the document day."""
    match = re.search(r"D\s*\+\s*(\d+)", segment.text)
    if match:
        return int(match.group(1))
    day = doc.doc.day
    return day if day is not None and day >= 0 else 0


def best_segment(prepared, keywords: list[str], *, prefer_post: bool = True, allow_pre: bool = False):
    """Return (segment, quote, keyword) with the most matched label keywords."""
    candidates = []
    for doc in prepared.documents:
        if doc.phase == PHASE_PRE and not allow_pre:
            continue
        for segment in doc.segments:
            if not segment.text.strip():
                continue
            folded = fold(segment.text)
            matched = [kw for kw in keywords if kw in folded]
            if not matched:
                continue
            day = doc.doc.day
            score = float(len(matched))
            if prefer_post and doc.phase == PHASE_POST:
                score += 0.5
            if doc.phase == PHASE_PRE:
                score -= 0.5
            if day is None or day >= 0:
                score += 0.25
            candidates.append((score, len(matched), segment, doc, max(matched, key=len)))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
    for _, _, segment, doc, keyword in candidates:
        quote = make_quote(segment, keyword)
        if quote:
            return segment, quote, keyword, doc
    return None


def no_complications_quote(prepared):
    for phase in (PHASE_OP, PHASE_POST, None):
        for doc in prepared.documents:
            if phase is not None and doc.phase != phase:
                continue
            for segment in doc.segments:
                folded = fold(segment.text)
                pos = folded.find("bez komplikaci")
                if pos < 0:
                    continue
                quote = make_quote(segment, "bez komplikaci")
                if quote:
                    return {"segment_id": segment.segment_id, "quote": quote}
    return None


def treatment_for(prepared, grade: str):
    keywords = TREATMENT_KEYWORDS.get(grade)
    if not keywords:
        return None
    found = best_segment(prepared, keywords)
    if not found:
        return None
    segment, quote, keyword, _doc = found
    folded = fold(segment.text)
    if grade == "II":
        if "transfuz" in folded or "erymas" in folded:
            kind, detail = "transfusion", "transfuze"
        elif "parenter" in folded or "vyziv" in folded:
            kind, detail = "parenteral_nutrition", "parenterální výživa"
        else:
            kind, detail = "other_drug", "farmakoterapie"
        anesthesia = "not_applicable"
    elif grade == "IIIa":
        if any(k in folded for k in ("endoskop", "gfs", "ercp", "sgfs")):
            kind, detail = "intervention_endoscopic", "endoskopický výkon"
        else:
            kind, detail = "intervention_radiological", "perkutánní drenáž"
        anesthesia = "local"
    else:
        kind, detail = "intervention_surgical", "operační revize"
        anesthesia = "general"
    return {
        "type": kind,
        "detail": detail,
        "anesthesia": anesthesia,
        "segment_id": segment.segment_id,
        "quote": quote,
    }


def organ_findings(raw: str, grade: str) -> tuple[int, list[str]]:
    folded = fold(raw)
    organs = [organ for organ, words in ORGAN_KEYWORDS.items() if any(word in folded for word in words)]
    if grade == "IVb":
        return 2, organs[:2]
    if grade == "IVa":
        return 1, organs[:1]
    return 0, []


def organ_quote(prepared):
    keywords = sorted({word for words in ORGAN_KEYWORDS.values() for word in words})
    found = best_segment(prepared, keywords)
    if not found:
        return None
    segment, quote, _keyword, _doc = found
    return {"segment_id": segment.segment_id, "quote": quote}


def build_complication(prepared, grade: str, raw: str, keywords: list[str]):
    found = best_segment(prepared, keywords)
    if not found:
        return None
    segment, quote, _keyword, doc = found
    onset = onset_from(segment, doc)
    organ_count, organs = organ_findings(raw, grade)
    organ_evidence = organ_quote(prepared) if grade in {"IVa", "IVb"} else None
    if organ_evidence is None:
        organ_count = None
    treatment = treatment_for(prepared, grade)
    icu = grade in {"IVa", "IVb"}
    return {
        "id": "C1",
        "description": description(raw),
        "onset_day": onset,
        "evidence": [{"segment_id": segment.segment_id, "quote": quote}],
        "treatments": [treatment] if treatment else [],
        "icu": {"admitted": icu, "planned": False},
        "organ_dysfunction": {
            "count": organ_count,
            "organs": organs,
            "evidence": [organ_evidence] if organ_evidence else [],
        },
        "death": grade == "V",
    }


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--splits", default=str(REPO / "dataset" / "splits.csv"))
    ap.add_argument("--labels", default=str(REPO / "dataset" / "labels.csv"))
    ap.add_argument("--dataset", default=str(REPO / "dataset" / "synthetic"))
    ap.add_argument("--out", default=str(REPO / "backend" / "tests" / "fixtures" / "llm_test"))
    ap.add_argument("--split", default="train")
    ap.add_argument("--runs", type=int, default=5)
    args = ap.parse_args()

    splits = {
        row["pseudonym"].strip(): row["split"].strip()
        for row in csv.DictReader(Path(args.splits).open(encoding="utf-8-sig", newline=""), delimiter=";")
    }
    labels = {
        row["pseudonym"].strip(): row
        for row in csv.DictReader(Path(args.labels).open(encoding="utf-8-sig", newline=""), delimiter=";")
    }
    cases = sorted(cid for cid, split in splits.items() if split == args.split)
    if not cases:
        print(f"Žádné případy pro split {args.split!r}.", file=sys.stderr)
        return 1

    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    stats = {"cases": 0, "evidence": 0, "no_evidence": [], "no_treatment": [], "no_intraop": []}
    for cid in cases:
        row = labels.get(cid)
        if row is None:
            print(f"  {cid}: chybí label, přeskakuji", file=sys.stderr)
            continue
        raw = (row.get("dindo_clavien_raw") or "").strip()
        grade = (row.get("grade") or "").strip()
        xml = Path(args.dataset) / f"{cid}_documents_content.xml"
        if not xml.exists():
            print(f"  {cid}: chybí XML {xml}", file=sys.stderr)
            continue

        prepared = prepare_case(case_from_xml(xml), max_prompt_tokens=32000)
        intraop = no_complications_quote(prepared)
        if intraop is None:
            stats["no_intraop"].append(cid)

        complication = None
        if grade not in GRADE_NONE:
            complication = build_complication(prepared, grade, raw, label_keywords(raw))
            if complication is None:
                stats["no_evidence"].append(cid)
            else:
                stats["evidence"] += 1
                if grade in TREATMENT_KEYWORDS and not complication["treatments"]:
                    stats["no_treatment"].append(cid)

        for run in range(1, args.runs + 1):
            has_complication = complication is not None
            response = {
                "complications": [complication] if has_complication else [],
                "intraoperative": {"no_complications_stated": intraop, "events": []},
            }
            write_json(
                out / cid / f"extract_{run}.json",
                {"_synthetic": True, "_description": NOTE, "_note": f"{args.split}, run {run}/{args.runs}", "response": response},
            )
        write_json(
            out / cid / "medication_1.json",
            {
                "_synthetic": True,
                "_description": NOTE,
                "response": {"medications": [], "allergies": [], "adverse_effects": []},
            },
        )
        stats["cases"] += 1

    print(f"Vygenerováno {stats['cases']} případů do {out}")
    print(f"  s doslovnou citací komplikace: {stats['evidence']}")
    if stats["no_evidence"]:
        print(f"  BEZ citace ({len(stats['no_evidence'])}): {', '.join(stats['no_evidence'])}")
    if stats["no_treatment"]:
        print(f"  bez citace léčby – stupeň se nemusí trefit ({len(stats['no_treatment'])}): {', '.join(stats['no_treatment'])}")
    if stats["no_intraop"]:
        print(f"  bez 'bez komplikací' citace ({len(stats['no_intraop'])}): {', '.join(stats['no_intraop'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
