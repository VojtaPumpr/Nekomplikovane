"""Step 2 – LLM extraction (one run) + step 3 – verification of its citations."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from ..citations.verify import MATCH_NOT_FOUND, VerifiedQuote, verify_quote
from ..llm_client import CallContext, LLMClient
from ..models import ExtractedComplication, ExtractedTreatment, ExtractionOutput, Intraoperative, Usage
from ..prep.segment import PreparedCase, render_case_header, render_documents, source_keys
from ..rules.engine import CdcRules, ComplicationGrade, patient_candidates
from .llm_call import call_validated


@dataclass(slots=True)
class FewShotExample:
    case_id: str
    grade: str
    excerpt: str
    rationale: str


def build_extract_messages(
    prepared: PreparedCase,
    system_prompt: str,
    examples: list[FewShotExample] | None = None,
    keys: set[str] | None = None,
) -> list[dict[str, str]]:
    parts = ["# Případ", render_case_header(prepared.case)]
    if examples:
        parts.append(
            "# Ukázky jiných pacientů (jen pro orientaci, jak vypadají komplikace a jejich závažnost; "
            "NECITUJ z nich, citovat smíš jen dokumenty tohoto případu)"
        )
        for i, ex in enumerate(examples, 1):
            grade = "bez komplikací" if ex.grade == "none" else f"Clavien–Dindo {ex.grade}"
            parts.append(f"## Ukázka {i} ({grade})\nZdůvodnění: {ex.rationale}\nVýňatek:\n{ex.excerpt}")
    parts.append("# Dokumentace tohoto případu")
    parts.append(render_documents(prepared, keys=keys))
    parts.append(
        "# Úkol\nNajdi pooperační komplikace tohoto případu a jejich léčbu podle pravidel. "
        "Vrať pouze JSON podle schématu; citace doslovně z uvedených řádků."
    )
    return [{"role": "system", "content": system_prompt}, {"role": "user", "content": "\n\n".join(parts)}]


INTERVENTION_TYPES = ("intervention_endoscopic", "intervention_radiological", "intervention_surgical")
# Abbreviations case-sensitive ("v ca 3 cm" = circa), words case-insensitive.
_ANEST_LOCAL = re.compile(r"\b[vV] LA\b|\b[vV] (lokální|místní|svodné) anestezii\b|\b[vV] (analgo)?sedaci\b", re.UNICODE)
_ANEST_LOCAL_I = re.compile(r"\bv (lokální|místní|svodné) anestezii\b|\bv (analgo)?sedaci\b", re.IGNORECASE)
_ANEST_GENERAL = re.compile(r"\b[vV] CA\b", re.UNICODE)
_ANEST_GENERAL_I = re.compile(r"\bv celkové anestezii\b|\bv narkóze\b", re.IGNORECASE)


def anesthesia_from_text(text: str) -> str | None:
    """Anesthesia stated in a line of documentation: "local", "general" or None (none / both)."""
    local = bool(_ANEST_LOCAL.search(text) or _ANEST_LOCAL_I.search(text))
    general = bool(_ANEST_GENERAL.search(text) or _ANEST_GENERAL_I.search(text))
    if local == general:
        return None
    return "local" if local else "general"


@dataclass(slots=True)
class CheckedTreatment:
    raw: ExtractedTreatment
    quote: VerifiedQuote | None


@dataclass(slots=True)
class RunComplication:
    run: int
    raw: ExtractedComplication
    evidence: list[VerifiedQuote]
    treatments: list[CheckedTreatment]
    organ_evidence: list[VerifiedQuote]
    grade: ComplicationGrade
    grade_if_all: list[str]  # grade if unverified treatments were counted (for severity)

    @property
    def verified_quotes(self) -> list[VerifiedQuote]:
        return self.evidence + [t.quote for t in self.treatments if t.quote] + self.organ_evidence

    @property
    def segment_ids(self) -> set[str]:
        return {q.segment_id for q in self.verified_quotes}

    @property
    def unverified_treatments(self) -> list[CheckedTreatment]:
        return [t for t in self.treatments if t.quote is None]


@dataclass(slots=True)
class DroppedComplication:
    run: int
    raw: ExtractedComplication
    reason: str


@dataclass(slots=True)
class RunResult:
    run: int
    valid: bool
    error: str | None = None
    complications: list[RunComplication] = field(default_factory=list)
    dropped: list[DroppedComplication] = field(default_factory=list)
    intraoperative: Intraoperative | None = None
    intra_quotes: dict[str, VerifiedQuote | None] = field(default_factory=dict)
    candidates: list[str] = field(default_factory=list)
    citation_matches: dict[str, int] = field(default_factory=dict)
    usage: Usage = field(default_factory=Usage)

    @property
    def n_verified(self) -> int:
        return sum(len(c.verified_quotes) for c in self.complications)


def _verify(prepared, seg, quote, cfg_cit, stats) -> VerifiedQuote | None:
    vq = verify_quote(
        prepared,
        seg,
        quote,
        fuzzy_threshold=float(cfg_cit.get("fuzzy_threshold", 90)),
        neighbor_lines=int(cfg_cit.get("neighbor_lines", 1)),
    )
    key = vq.match if vq else MATCH_NOT_FOUND
    stats[key] = stats.get(key, 0) + 1
    return vq


def verify_extraction(
    run: int,
    output: ExtractionOutput,
    prepared: PreparedCase,
    rules: CdcRules,
    cfg_cit: dict,
    evidence_keys: set[str] | None = None,
) -> RunResult:
    """Verify citations; ``evidence_keys`` (documents D01…) limits where a complication may be cited from."""
    stats: dict[str, int] = {}

    def allowed(q: VerifiedQuote | None) -> VerifiedQuote | None:
        if q is None or evidence_keys is None:
            return q
        seg = prepared.segments.get(q.segment_id)
        if seg is not None and seg.doc_key in evidence_keys:
            return q
        stats["wrong_source"] = stats.get("wrong_source", 0) + 1
        return None

    result = RunResult(run=run, valid=True, intraoperative=output.intraoperative, citation_matches=stats)
    for comp in output.complications:
        evidence = [q for q in (allowed(_verify(prepared, e.segment_id, e.quote, cfg_cit, stats)) for e in comp.evidence) if q]
        treatments = [
            CheckedTreatment(t, allowed(_verify(prepared, t.segment_id, t.quote, cfg_cit, stats))) for t in comp.treatments
        ]
        organ_ev = [
            q
            for q in (allowed(_verify(prepared, e.segment_id, e.quote, cfg_cit, stats)) for e in comp.organ_dysfunction.evidence)
            if q
        ]
        verified_tr = [t for t in treatments if t.quote is not None]
        if rules.data.get("anesthesia_from_text"):
            for t in verified_tr:
                if t.raw.type in INTERVENTION_TYPES and t.raw.anesthesia == "unknown":
                    seg = prepared.segments.get(t.quote.segment_id)
                    found = anesthesia_from_text(seg.text if seg else t.quote.quote_verbatim)
                    if found:
                        t.raw.anesthesia = found  # stated in the cited line itself, not guessed
        if not evidence and not verified_tr:
            result.dropped.append(DroppedComplication(run, comp, "no verified citation"))
            continue
        organ_count = comp.organ_dysfunction.count
        if organ_count is not None and organ_count > 0 and not organ_ev:
            organ_count = None  # unsupported organ count is treated as unknown
        # A death / ICU flag counts only if its own citation (when given) was verified.
        death_tr = [t for t in treatments if t.raw.type == "death"]
        icu_tr = [t for t in treatments if t.raw.type == "icu_management"]
        death = comp.death and (not death_tr or any(t.quote for t in death_tr))
        icu_admitted = (
            comp.icu.admitted and not comp.icu.planned and (not icu_tr or any(t.quote for t in icu_tr))
        )
        grade = rules.grade_complication(
            [(t.raw.type, t.raw.anesthesia) for t in verified_tr], organ_count, death, icu_admitted
        )
        grade_all = rules.grade_complication(
            [(t.raw.type, t.raw.anesthesia) for t in treatments], organ_count, comp.death, comp.icu.admitted and not comp.icu.planned
        ).candidates
        result.complications.append(RunComplication(run, comp, evidence, treatments, organ_ev, grade, grade_all))
    if output.intraoperative.no_complications_stated:
        q = output.intraoperative.no_complications_stated
        result.intra_quotes["no_complications_stated"] = _verify(prepared, q.segment_id, q.quote, cfg_cit, stats)
    for i, ev in enumerate(output.intraoperative.events):
        result.intra_quotes[f"event{i}"] = _verify(prepared, ev.segment_id, ev.quote, cfg_cit, stats)
    result.candidates = patient_candidates([c.grade.candidates for c in result.complications])
    return result


def run_extraction(
    run: int,
    prepared: PreparedCase,
    client: LLMClient,
    rules: CdcRules,
    system_prompt: str,
    cfg: dict,
    temperature: float,
    examples: list[FewShotExample] | None = None,
) -> RunResult:
    docs_cfg = cfg.get("documents", {}) or {}

    def types(name: str) -> set[str] | None:
        return set(docs_cfg[name]) if docs_cfg.get(name) else None

    post = types("postoperative_source_types")
    shown = source_keys(prepared, types("extraction_types"), post)
    evidence_keys = source_keys(prepared, types("complication_evidence_types"), post)
    messages = build_extract_messages(prepared, system_prompt, examples, keys=shown)
    ctx = CallContext(case_id=prepared.case.case_id, step="extract", run=run)
    outcome = call_validated(
        client,
        messages,
        ExtractionOutput,
        ctx,
        temperature=temperature,
        max_retries=int(cfg.get("llm", {}).get("max_retries", 2)),
        seed=run,
    )
    if outcome.output is None:
        return RunResult(run=run, valid=False, error=outcome.error, usage=outcome.usage)
    res = verify_extraction(run, outcome.output, prepared, rules, cfg.get("citations", {}), evidence_keys)
    res.usage = outcome.usage
    return res


def load_prompt(path: Path) -> tuple[str, str]:
    """Return (prompt text, version name derived from the file name)."""
    return path.read_text(encoding="utf-8"), path.stem
