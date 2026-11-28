"""Builds the table "Porovnání výstupů dle oddělení" from :class:`CaseFacts` (pure function)."""

from __future__ import annotations

from typing import Callable

from .facts import GRADE_ORDER, TNM_KEYS, CaseFacts, Exclusion
from .indicators import Cell, Row, fit_logistic, fmt_ci, fmt_num, fmt_pct, share, signal, standardized_rate

# (key, label, column group) – labels and order exactly as on the KZP portal
COLUMNS: list[tuple[str, str, str]] = [
    ("cases", "Počet případů", "Výsledky"),
    ("std_mortality_90", "Standardizovaná 90denní mortalita", "Výsledky"),
    ("ci_90", "Interval spolehlivosti", "Výsledky"),
    ("mean_age", "Průměrný věk", "Výsledky"),
    ("mean_los", "Průměrná délka hospitalizace", "Výsledky"),
    ("crude_mortality_90", "Hrubá 90denní mortalita", "Výsledky"),
    ("std_hospital_mortality", "Standardizovaná nemocniční mortalita", "Výsledky"),
    ("surgical_complications", "Chirurgické komplikace", "Výsledky"),
    ("other_complications", "Ostatní komplikace", "Výsledky"),
    ("laparoscopic", "Podíl laparoskopických výkonů", "Výkony"),
    ("TPD", "TPD", "Výkony"),
    ("LP", "LP", "Výkony"),
    ("HPD", "HPD", "Výkony"),
    ("DTP", "DTP", "Výkony"),
    ("dg_c25", "Podíl pacientů s diagnózou C25*", "Pacienti"),
    ("dg_c", "Podíl pacientů s diagnózou C*", "Pacienti"),
    ("chemotherapy", "Podíl pacientů s chemoterapií", "Pacienti"),
    ("radiotherapy", "Podíl pacientů s radioterapií", "Pacienti"),
    ("diabetes", "Podíl pacientů s diabetem", "Pacienti"),
    ("anticoagulants", "Podíl pacientů s antikoagulací", "Pacienti"),
    ("hypertension", "Podíl pacientů s hypertenzí", "Pacienti"),
    ("tnm_1", "TNM Stadium 1", "TNM"),
    ("tnm_2", "TNM Stadium 2", "TNM"),
    ("tnm_3", "TNM Stadium 3", "TNM"),
    ("tnm_4", "TNM Stadium 4", "TNM"),
    ("tnm_unknown", "TNM Stadium Neznámé", "TNM"),
    ("tnm_missing", "TNM Stadium Nevyplněno", "TNM"),
]

LEGEND = [
    ("TPD", "Totální pankreatoduodenektomie"),
    ("LP", "Levostranná pankreatektomie"),
    ("HPD", "Pravostranná hemipankreatoduodenektomie"),
    ("DTP", "Dokončená totální pankreatoduodenektomie"),
]

CDC_KEYS = ["0", "I", "II", "IIIa", "IIIb", "IVa", "IVb", "V"]
SMALL_GROUP = 5


def _flag_share(items: list[CaseFacts], pred: Callable[[CaseFacts], bool], with_count: bool = False) -> Cell:
    rate, k, _ = share(pred(f) for f in items)
    return Cell(fmt_pct(rate, k if with_count else None), rate, k)


def _mean(values: list[float | None]) -> float | None:
    v = [x for x in values if x is not None]
    return sum(v) / len(v) if v else None


NO_OPERATOR = "Operatér neuveden"
TITLES = {
    "department": "Porovnání výstupů dle oddělení",
    "operation": "Porovnání výstupů dle typu výkonu",
    "operator": "Porovnání výstupů dle lékaře (operatéra)",
}


def _group_key(f: CaseFacts, group_by: str, labels: dict[str, str]) -> str:
    if group_by == "operation":
        return labels.get(f.procedure_type or "", f.procedure_type or "Jiný výkon")
    if group_by == "operator":
        return f.operator or NO_OPERATOR
    return f.department


def _by_operator(items: list[CaseFacts]) -> list[tuple[str, list[CaseFacts]]]:
    groups: dict[str, list[CaseFacts]] = {}
    for f in items:
        groups.setdefault(f.operator or NO_OPERATOR, []).append(f)
    return sorted(groups.items(), key=lambda kv: (kv[0] == NO_OPERATOR, -len(kv[1]), kv[0]))


def build_table(
    facts: list[CaseFacts],
    cfg: dict,
    group_by: str = "department",
    year_from: int | None = None,
    year_to: int | None = None,
    exclusions: list[Exclusion] | None = None,
) -> dict:
    ref = cfg["reference"]
    years = sorted({f.year for f in facts if f.year is not None})
    sel = [
        f for f in facts
        if (year_from is None or (f.year is not None and f.year >= year_from))
        and (year_to is None or (f.year is not None and f.year <= year_to))
    ]
    pt_labels = {p["key"]: p["label"] for p in cfg["procedure_types"]}

    # risk models on all selected cases (internal reference, see DECISIONS.md)
    ages = [f.age for f in sel]
    males = [f.male for f in sel]
    y90 = [int(f.death_90) for f in sel]
    yh = [int(f.death_hospital) for f in sel]
    m90 = fit_logistic(ages, males, y90)
    mh = fit_logistic(ages, males, yh)
    alpha90 = sum(y90) / len(sel) if sel else 0.0
    alphah = sum(yh) / len(sel) if sel else 0.0
    # No death (or no survivor) in the period: the model cannot be fitted. Fall back to the
    # national reference as both alpha and expected risk (no adjustment) so that the CI stays
    # meaningful instead of collapsing to 0 %; 0 %.
    if not m90.fitted and ref.get("std_mortality_90"):
        alpha90 = float(ref["std_mortality_90"])
    if not mh.fitted and ref.get("std_hospital_mortality"):
        alphah = float(ref["std_hospital_mortality"])
    p90 = {f.encounter_id: m90.predict(f.age, f.male) if m90.fitted else alpha90 for f in sel}
    ph = {f.encounter_id: mh.predict(f.age, f.male) if mh.fitted else alphah for f in sel}

    def row(label: str, kind: str, items: list[CaseFacts]) -> Row:
        n = len(items)
        r = Row(label=label, kind=kind, n=n)
        c = r.cells
        c["cases"] = Cell(str(n), float(n), n)
        s90 = standardized_rate([int(f.death_90) for f in items], [p90[f.encounter_id] for f in items], alpha90)
        sig = signal(s90.ci_low, s90.ci_high, ref.get("std_mortality_90"))
        note = "malý počet případů – výsledek nelze spolehlivě posoudit" if 0 < n < SMALL_GROUP else None
        if not m90.fitted and n:
            note = "bez adjustace – v období není žádné úmrtí, model nelze naučit (očekávané riziko = národní reference)"
        c["std_mortality_90"] = Cell(fmt_pct(s90.value), s90.value, s90.observed, sig, note)
        c["ci_90"] = Cell(fmt_ci(s90.ci_low, s90.ci_high), s90.ci_high)
        age = _mean([f.age for f in items])
        los = _mean([f.los_days for f in items])
        c["mean_age"] = Cell(fmt_num(age), age)
        c["mean_los"] = Cell(fmt_num(los), los)
        c["crude_mortality_90"] = Cell(fmt_pct(s90.crude, s90.observed), s90.crude, s90.observed)
        sh = standardized_rate([int(f.death_hospital) for f in items], [ph[f.encounter_id] for f in items], alphah)
        c["std_hospital_mortality"] = Cell(fmt_pct(sh.value, sh.observed), sh.value, sh.observed)
        c["surgical_complications"] = _flag_share(items, lambda f: f.surgical_complication, True)
        c["other_complications"] = _flag_share(items, lambda f: f.other_complication, True)
        c["laparoscopic"] = _flag_share(items, lambda f: f.laparoscopic)
        for k in ("TPD", "LP", "HPD", "DTP"):
            c[k] = _flag_share(items, lambda f, k=k: f.procedure_type == k)
        for k in ("dg_c25", "dg_c", "chemotherapy", "radiotherapy", "diabetes", "anticoagulants", "hypertension"):
            c[k] = _flag_share(items, lambda f, k=k: bool(getattr(f, k)))
        for k in TNM_KEYS:
            c[f"tnm_{k}"] = _flag_share(items, lambda f, k=k: f.tnm == k, True)
        return r

    groups: dict[str, list[CaseFacts]] = {}
    for f in sel:
        groups.setdefault(_group_key(f, group_by, pt_labels), []).append(f)
    if group_by == "operation":
        order = [pt_labels[p["key"]] for p in cfg["procedure_types"]]
        keys = sorted(groups, key=lambda g: (order.index(g) if g in order else 99, g))
    elif group_by == "operator":
        keys = [k for k, _ in _by_operator(sel)]
    else:
        keys = sorted(groups)
    rows = [row(k, "group", groups[k]) for k in keys]
    # drill-down: department -> operating surgeons
    children: dict[str, list[Row]] = {}
    if group_by == "department":
        for k in keys:
            children[k] = [row(op, "subgroup", items) for op, items in _by_operator(groups[k])]
    total = row("Nemocnice celkem", "total", sel)

    reference = Row(label=ref.get("label", "Referenční hodnoty"), kind="reference", n=int(ref.get("cases", 0)))
    for key, _, _ in COLUMNS:
        reference.cells[key] = Cell("-")
    reference.cells["cases"] = Cell(str(ref.get("cases", "-")), float(ref.get("cases", 0)))
    for key in ("std_mortality_90", "std_hospital_mortality", "surgical_complications", "other_complications"):
        if ref.get(key) is not None:
            reference.cells[key] = Cell(fmt_pct(ref[key]), float(ref[key]))

    # Clavien–Dindo distribution (our addition, outside the portal table)
    def cdc(label: str, items: list[CaseFacts]) -> dict:
        counts = {k: 0 for k in CDC_KEYS}
        not_analysed = pending = 0
        for f in items:
            if not f.analysed:
                not_analysed += 1
                continue
            counts[f.cdc_grade if f.cdc_grade in GRADE_ORDER or f.cdc_grade == "0" else "0"] += 1
            pending += int(f.cdc_pending)
        return {"label": label, "n": len(items), "counts": counts, "pending_review": pending, "not_analysed": not_analysed}

    limit = int(cfg.get("followup_days", 90))
    short = sum(1 for f in sel if not f.death_90 and (f.followup_days is None or f.followup_days < limit))
    text_demo = sum(1 for f in sel if f.sources.get("age") == "text")
    missing_demo = sum(1 for f in sel if f.age is None or f.male is None)
    excl = exclusions or []
    reasons = {"not_resection": "bez resekčního výkonu", "acute_pancreatitis": "akutní pankreatitida (K85*)",
               "readmission": "opakovaná hospitalizace pacienta"}
    notes = [
        "Standardizace věkem a pohlavím (logistická regrese naučená na datech nemocnice ve zvoleném období); "
        "referenční mortalita α = hrubá mortalita celé nemocnice. Barva hodnoty: celý 95% interval spolehlivosti "
        f"nad národní referencí {fmt_pct(ref.get('std_mortality_90'))} červeně, pod ní zeleně, jinak oranžově.",
    ]
    if short:
        notes.append(f"{short} z {len(sel)} případů má dokumentaci kratší než {limit} dní po operaci a úmrtí v ní "
                     "není doloženo – 90denní mortalita může být podhodnocená.")
    if text_demo:
        notes.append(f"U {text_demo} případů je věk a pohlaví převzato z hlavičky závěrečné zprávy (chybí v záznamu pacienta).")
    if missing_demo:
        notes.append(f"U {missing_demo} případů chybí věk nebo pohlaví – v modelu dosazen průměr.")
    for code, label in reasons.items():
        k = sum(1 for e in excl if e.reason == code)
        if k:
            notes.append(f"Vyřazeno {k} hospitalizací: {label}.")
    notes.append("Chirurgické a ostatní komplikace podle MKN-10 kódů a dalších operací za hospitalizace (definice KZP); "
                 "rozložení podle Clavien–Dindo je pod tabulkou.")

    def ser(r: Row) -> dict:
        return {"label": r.label, "kind": r.kind, "n": r.n, "cells": {k: v.as_dict() for k, v in r.cells.items()},
                "children": [ser(ch) for ch in children.get(r.label, [])] if r.kind == "group" else []}

    return {
        "indicator_code": cfg.get("code"),
        "indicator_title": cfg.get("title"),
        "source_url": cfg.get("source_url"),
        "title": TITLES.get(group_by, TITLES["department"]),
        "group_by": group_by,
        "period": {"year_from": year_from, "year_to": year_to, "available_years": years},
        "columns": [{"key": k, "label": label, "group": g} for k, label, g in COLUMNS],
        "reference": ser(reference),
        "rows": [ser(r) for r in rows],
        "total": ser(total),
        "notes": notes,
        "legend": [{"abbr": a, "text": t} for a, t in LEGEND],
        "cdc_distribution": [cdc(k, groups[k]) for k in keys] + [cdc("Nemocnice celkem", sel)],
        "model": {"fitted": m90.fitted, "deaths_90": sum(y90), "deaths_hospital": sum(yh), "alpha_90": alpha90,
                  "alpha_hospital": alphah},
    }
