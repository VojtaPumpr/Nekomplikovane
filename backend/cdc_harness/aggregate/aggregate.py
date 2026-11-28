"""Step 5 – aggregation of N runs, complication matching, certainty, confidence, warnings.

Tech. spec chap. 9 with the changes of the project spec chap. 6.1.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from ..citations.verify import VerifiedQuote
from ..extract.extractor import RunComplication, RunResult
from ..models import (
    AnalysisWarning,
    Citation,
    CitedText,
    ComplicationResult,
    Confidence,
    IntraoperativeEventResult,
    IntraoperativeResult,
    TreatmentResult,
)
from ..prep.segment import PreparedCase
from ..rules.engine import grade_rank, sort_grades

INTERVENTION_TYPES = {
    "bedside_wound_opening",
    "bedside_procedure",
    "other_drug",
    "transfusion",
    "parenteral_nutrition",
    "intervention_endoscopic",
    "intervention_radiological",
    "intervention_surgical",
    "icu_management",
    "grade1_drug",
    "physiotherapy",
    "death",
}


# ---------------------------------------------------------------- citations registry


class CitationRegistry:
    """Deduplicates verified quotes into ``cit-N`` citations (same document and offsets)."""

    def __init__(self, prepared: PreparedCase):
        self.prepared = prepared
        self._by_key: dict[tuple[str, int, int], Citation] = {}

    def add(self, vq: VerifiedQuote) -> Citation:
        key = (vq.doc_ref, vq.start, vq.end)
        if key in self._by_key:
            return self._by_key[key]
        doc = self.prepared.case.document(vq.doc_ref)
        cit = Citation(
            id=f"cit-{len(self._by_key) + 1}",
            document_reference_id=vq.doc_ref,
            document_type=doc.doc_type if doc else "",
            relative_time=doc.rel_time.display() if doc and doc.rel_time else None,
            day=doc.rel_time.day if doc and doc.rel_time else None,
            segment_id=vq.segment_id,
            start=vq.start,
            end=vq.end,
            quote=vq.quote_verbatim,
            match=vq.match,  # type: ignore[arg-type]
        )
        self._by_key[key] = cit
        return cit

    @property
    def citations(self) -> list[Citation]:
        return list(self._by_key.values())


# ---------------------------------------------------------------- voting


@dataclass(slots=True)
class Vote:
    final_grade: str
    agreement: float
    votes: dict[str, float]


def vote(runs: list[RunResult]) -> Vote:
    """Single-candidate run = 1 vote; multi-candidate run splits 1 vote (tech. spec 9.1).

    Ties are broken towards the more severe grade (do not miss a complication).
    """
    votes: dict[str, float] = defaultdict(float)
    for r in runs:
        for g in r.candidates:
            votes[g] += 1.0 / len(r.candidates)
    if not votes:
        return Vote("not_assigned", 0.0, {})
    best = max(votes.items(), key=lambda kv: (round(kv[1], 9), grade_rank(kv[0])))
    return Vote(best[0], best[1] / len(runs), dict(votes))


# ---------------------------------------------------------------- matching across runs


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower()).strip()


@dataclass(slots=True)
class Cluster:
    members: list[RunComplication] = field(default_factory=list)

    @property
    def runs(self) -> set[int]:
        return {m.run for m in self.members}

    def matches(self, comp: RunComplication, day_tol: int, text_threshold: float) -> bool:
        if comp.run in self.runs:
            return False
        for m in self.members:
            close_day = abs(m.raw.onset_day - comp.raw.onset_day) <= day_tol
            if close_day and (m.segment_ids & comp.segment_ids):
                return True
        for m in self.members:
            if fuzz.token_set_ratio(_norm(m.raw.description), _norm(comp.raw.description)) >= text_threshold:
                return True
        return False


def cluster_complications(runs: list[RunResult], day_tol: int, text_threshold: float) -> list[Cluster]:
    clusters: list[Cluster] = []
    for r in runs:
        for comp in sorted(r.complications, key=lambda c: c.raw.onset_day):
            target = next((c for c in clusters if c.matches(comp, day_tol, text_threshold)), None)
            if target is None:
                target = Cluster()
                clusters.append(target)
            target.members.append(comp)
    return clusters


# ---------------------------------------------------------------- aggregation


@dataclass(slots=True)
class Aggregated:
    grade: str
    candidates: list[str]
    confidence: Confidence
    complications: list[ComplicationResult]
    low_support: list[ComplicationResult]
    intraoperative: IntraoperativeResult
    warnings: list[AnalysisWarning]
    best_run: int | None
    votes: dict[str, float]


def _complication_result(
    cluster: Cluster, rep: RunComplication, n_valid: int, registry: CitationRegistry, cfg: dict
) -> ComplicationResult:
    support = len(cluster.runs) / n_valid if n_valid else 0.0
    member_sets = {tuple(m.grade.candidates) for m in cluster.members}
    if len(member_sets) == 1:
        candidates = list(rep.grade.candidates)
    else:
        candidates = sort_grades(g for s in member_sets for g in s)
    certain = (
        support >= float(cfg.get("certain_support", 0.8))
        and len(candidates) == 1
        and not rep.unverified_treatments
    )
    comp_quotes = []
    seen: set[str] = set()
    for vq in rep.evidence:
        cit = registry.add(vq)
        if cit.id not in seen:
            seen.add(cit.id)
            comp_quotes.append(CitedText(citation_id=cit.id, text=cit.quote))
    # The same treatment is often cited from every daily note (copy-forwarded text):
    # one entry per (type, anesthesia, verified) with all its citations, first detail kept.
    treatments: list[TreatmentResult] = []
    merged: dict[tuple[str, str, bool], TreatmentResult] = {}
    interv_quotes = []
    for t in rep.treatments:
        ids = []
        cit = None
        if t.quote is not None:
            cit = registry.add(t.quote)
            ids.append(cit.id)
        key = (t.raw.type, t.raw.anesthesia, t.quote is not None)
        if key in merged:
            merged[key].citation_ids.extend(i for i in ids if i not in merged[key].citation_ids)
            continue
        if cit is not None and cit.id not in seen and t.raw.type in INTERVENTION_TYPES:
            seen.add(cit.id)
            interv_quotes.append(CitedText(citation_id=cit.id, text=cit.quote))
        merged[key] = TreatmentResult(
            type=t.raw.type,
            detail=t.raw.detail,
            anesthesia=t.raw.anesthesia,
            citation_ids=ids,
            verified=t.quote is not None,
        )
        treatments.append(merged[key])
    organ_ids = [registry.add(q).id for q in rep.organ_evidence]
    all_ids = [c.citation_id for c in comp_quotes] + [i for t in treatments for i in t.citation_ids] + organ_ids
    return ComplicationResult(
        id="",
        description=rep.raw.description,
        onset_day=rep.raw.onset_day,
        grade_candidates=candidates,
        certainty="certain" if certain else "suspected",
        support=round(support, 3),
        status="ai_certain" if certain else "ai_suspected",
        complication_quotes=comp_quotes,
        intervention_quotes=interv_quotes,
        treatments=treatments,
        citation_ids=list(dict.fromkeys(all_ids)),
        icu=rep.raw.icu,
        organ_count=rep.raw.organ_dysfunction.count,
        organs=rep.raw.organ_dysfunction.organs,
        death=rep.raw.death,
        runs=sorted(cluster.runs),
    )


_DISCHARGE_NO_COMPLICATION = re.compile(r"bez (chirurgických )?komplikac|nekomplikovan", re.IGNORECASE)


def _discharge_claims_no_complication(prepared: PreparedCase) -> bool:
    for d in prepared.documents:
        if d.doc.doc_type == "INP.ZaverecnaZprava":
            text = d.doc.content
            m = re.search(r"PRŮBĚH HOSPITALIZACE:(.*?)(\n\s*\n[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ ]+:|\Z)", text, re.S)
            section = m.group(1) if m else text
            section = re.sub(r"peroperačně bez komplikací", "", section, flags=re.IGNORECASE)
            if _DISCHARGE_NO_COMPLICATION.search(section):
                return True
    return False


def aggregate(runs: list[RunResult], prepared: PreparedCase, cfg: dict) -> tuple[Aggregated, CitationRegistry]:
    comp_cfg = cfg.get("complications", {})
    conf_cfg = cfg.get("confidence", {})
    registry = CitationRegistry(prepared)
    warnings: list[AnalysisWarning] = []
    valid = [r for r in runs if r.valid]
    n_total = len(runs)

    # --- documentation warnings
    if prepared.empty_in_window:
        always_empty = set((cfg.get("documents") or {}).get("always_empty_types") or [])
        only_structural = all(d.doc_type in always_empty for d in prepared.empty_in_window)
        warnings.append(
            AnalysisWarning(
                code="INCOMPLETE_DOCUMENTATION",
                # metadata-only records are empty in every case: info, must not lower confidence
                severity="info" if only_structural else "warning",
                message=f"V okně případu je {len(prepared.empty_in_window)} dokumentů bez textu (např. "
                + ", ".join(sorted({d.doc_type for d in prepared.empty_in_window})[:4])
                + ").",
                related=[d.id for d in prepared.empty_in_window],
            )
        )
    for t in prepared.missing_key_documents:
        warnings.append(
            AnalysisWarning(code="MISSING_KEY_DOCUMENT", severity="critical", message=f"Chybí text dokumentu {t}.")
        )
    if prepared.truncated:
        warnings.append(
            AnalysisWarning(
                code="CONTEXT_TRUNCATED",
                severity="warning",
                message=f"Prompt byl zkrácen, vynecháno {len(prepared.truncated)} předoperačních dokumentů.",
                related=[d.id for d in prepared.truncated],
            )
        )
    invalid = [r for r in runs if not r.valid]
    if invalid:
        warnings.append(
            AnalysisWarning(
                code="INVALID_LLM_OUTPUT",
                severity="warning",
                message=f"{len(invalid)} z {n_total} běhů modelu nevrátilo validní výstup.",
                related=[f"run-{r.run}" for r in invalid],
            )
        )

    if not valid:
        warnings.append(
            AnalysisWarning(code="NO_VALID_RUN", severity="critical", message="Žádný běh modelu nebyl validní.")
        )
        conf = Confidence(score=0.0, level="low", agreement=0.0, runs_valid=0, runs_total=n_total)
        return (
            Aggregated("not_assigned", [], conf, [], [], IntraoperativeResult(), warnings, None, {}),
            registry,
        )

    v = vote(valid)
    if v.agreement < 1.0:
        warnings.append(
            AnalysisWarning(
                code="RUN_DISAGREEMENT",
                severity="warning",
                message="Běhy modelu se neshodují ve stupni: "
                + ", ".join(f"{g}: {n:g}" for g, n in sorted(v.votes.items(), key=lambda kv: -kv[1])),
            )
        )

    # --- best run: agrees with the final grade, most verified citations
    agreeing = [r for r in valid if v.final_grade in r.candidates] or valid
    best = max(agreeing, key=lambda r: (r.candidates == [v.final_grade], r.n_verified, -r.run))

    # --- complications (matching, support, certainty)
    clusters = cluster_complications(
        valid, int(comp_cfg.get("match_day_tolerance", 1)), float(comp_cfg.get("match_text_threshold", 80))
    )
    shown: list[ComplicationResult] = []
    low: list[ComplicationResult] = []
    min_support = float(comp_cfg.get("min_support", 0.4))
    for cluster in clusters:
        rep = next((m for m in cluster.members if m.run == best.run), None) or max(
            cluster.members, key=lambda m: (len(m.verified_quotes), -m.run)
        )
        res = _complication_result(cluster, rep, len(valid), registry, comp_cfg)
        (shown if res.support >= min_support else low).append(res)
        # rule flags of displayed complications
        if res.support >= min_support:
            for flag in rep.grade.flags:
                msg = {
                    "ANESTHESIA_UNKNOWN": "U zákroku není uveden typ anestezie",
                    "ORGAN_COUNT_UNKNOWN": "Pobyt na JIP bez jasného počtu selhávajících orgánů",
                    "ICU_WITHOUT_ORGAN_DYSFUNCTION": "Pobyt na JIP bez doloženého selhání orgánu – do stupně IV "
                    "nezapočten (monitorace po výkonu?), zkontrolujte",
                }.get(flag, flag)
                warnings.append(
                    AnalysisWarning(
                        code=flag,
                        severity="warning" if len(res.grade_candidates) > 1 else "info",
                        message=f"{msg} (komplikace „{res.description}“, D{res.onset_day:+d}).",
                        related=[res.description],
                    )
                )
            for t in rep.unverified_treatments:
                determining = rep.grade_if_all != rep.grade.candidates
                warnings.append(
                    AnalysisWarning(
                        code="CITATION_NOT_FOUND",
                        severity="critical" if determining else "warning",
                        message=f"Citace léčby „{t.raw.quote[:80]}“ ({t.raw.segment_id}) nebyla v textu nalezena; "
                        "léčba se do stupně nezapočítala.",
                    )
                )
    dropped = [d for r in valid for d in r.dropped]
    if dropped:
        in_best = any(d.run == best.run for d in dropped)
        warnings.append(
            AnalysisWarning(
                code="CITATION_NOT_FOUND",
                severity="warning" if in_best else "info",
                message=f"Navržené komplikace bez ověřitelné citace byly vyřazeny ({len(dropped)}× v bězích "
                + ", ".join(str(r) for r in sorted({d.run for d in dropped}))
                + "): "
                + "; ".join(sorted({f"„{d.raw.description}“" for d in dropped}))[:300],
                related=[f"run-{d.run}" for d in dropped],
            )
        )
    shown.sort(key=lambda c: (c.onset_day, -grade_rank(c.grade_candidates[-1])))
    low.sort(key=lambda c: c.onset_day)
    for i, c in enumerate(shown, 1):
        c.id = f"C{i}"
    for i, c in enumerate(low, 1):
        c.id = f"L{i}"

    # --- intraoperative (from the best run)
    intra = IntraoperativeResult()
    if best.intraoperative is not None:
        vq = best.intra_quotes.get("no_complications_stated")
        if vq is not None:
            cit = registry.add(vq)
            intra.no_complications_stated = CitedText(citation_id=cit.id, text=cit.quote)
        for i, ev in enumerate(best.intraoperative.events):
            vq = best.intra_quotes.get(f"event{i}")
            if vq is not None:
                cit = registry.add(vq)
                intra.events.append(IntraoperativeEventResult(description=ev.description, citation_id=cit.id, text=cit.quote))

    if any(c.match == "fuzzy" for c in registry.citations):
        warnings.append(
            AnalysisWarning(
                code="CITATION_FUZZY_MATCH",
                severity="info",
                message="Některé citace byly v textu nalezeny jen přibližně.",
                related=[c.id for c in registry.citations if c.match == "fuzzy"],
            )
        )
    if shown and _discharge_claims_no_complication(prepared):
        warnings.append(
            AnalysisWarning(
                code="DISCHARGE_CONTRADICTION",
                severity="info",
                message="Závěrečná zpráva uvádí průběh bez komplikací, v průběhu hospitalizace nalezena komplikace "
                + ", ".join(c.id for c in shown)
                + ".",
            )
        )

    # --- confidence (RUN_DISAGREEMENT is already reflected in agreement, not penalized twice)
    n_crit = sum(1 for w in warnings if w.severity == "critical")
    n_warn = sum(1 for w in warnings if w.severity == "warning" and w.code != "RUN_DISAGREEMENT")
    score = v.agreement * float(conf_cfg.get("critical_penalty", 0.8)) ** n_crit * float(
        conf_cfg.get("warning_penalty", 0.9)
    ) ** n_warn
    level = "high" if score >= float(conf_cfg.get("high", 0.85)) else "medium" if score >= float(conf_cfg.get("medium", 0.6)) else "low"
    conf = Confidence(
        score=round(score, 3), level=level, agreement=round(v.agreement, 3), runs_valid=len(valid), runs_total=n_total
    )
    if level == "low":
        grade = "not_assigned"
        candidates = sorted((g for g, n in v.votes.items() if n > 0), key=grade_rank)
    else:
        grade = v.final_grade
        candidates = best.candidates if v.final_grade in best.candidates else [v.final_grade]
    return Aggregated(grade, candidates, conf, shown, low, intra, warnings, best.run, v.votes), registry
