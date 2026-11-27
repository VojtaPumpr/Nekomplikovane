"""Medication extraction (project spec 6.4): deterministic eRecept + LLM from text."""

from __future__ import annotations

from ..case import CaseInput
from ..citations.verify import verify_quote
from ..llm_client import CallContext, LLMClient
from ..models import AdverseEffectItem, AllergyItem, MedicationItem, MedicationOutput, MedicationResult, Usage
from ..prep.segment import PreparedCase, render_case_header, render_documents
from ..extract.llm_call import call_validated
from .atc import category_from_atc


def medication_from_orders(case: CaseInput) -> list[MedicationItem]:
    """``MedicationRequest`` from ``RCP.Lek`` -> discharge medication (source eRecept)."""
    items = []
    for i, m in enumerate(case.medications, 1):
        items.append(
            MedicationItem(
                id=f"med-rx-{i}",
                name=m.name,
                dose=m.dosage or "",
                phase="discharge",
                category=category_from_atc(m.atc) or "other",
                atc=m.atc,
                atc_is_guess=False,
                source="eRecept",
                day=m.rel_time.day if m.rel_time else None,
            )
        )
    return items


def build_medication_messages(prepared: PreparedCase, system_prompt: str) -> list[dict[str, str]]:
    user = "\n\n".join(
        [
            "# Případ",
            render_case_header(prepared.case),
            "# Dokumentace",
            render_documents(prepared),
            "# Úkol\nVypiš léky, alergie a nežádoucí účinky podle pravidel. Vrať pouze JSON.",
        ]
    )
    return [{"role": "system", "content": system_prompt}, {"role": "user", "content": user}]


def extract_medication(
    prepared: PreparedCase, client: LLMClient, system_prompt: str, cfg: dict, registry, warnings: list
) -> tuple[MedicationResult, Usage]:
    """One call, temperature 0. Items without a verified quote are dropped and logged."""
    result = MedicationResult(items=medication_from_orders(prepared.case))
    ctx = CallContext(case_id=prepared.case.case_id, step="medication", run=1)
    outcome = call_validated(
        client,
        build_medication_messages(prepared, system_prompt),
        MedicationOutput,
        ctx,
        temperature=0.0,
        max_retries=int(cfg.get("llm", {}).get("max_retries", 2)),
    )
    if outcome.output is None:
        warnings.append(("MEDICATION_EXTRACTION_FAILED", outcome.error or ""))
        return result, outcome.usage
    cit_cfg = cfg.get("citations", {})

    def verify(seg, quote):
        return verify_quote(
            prepared, seg, quote, float(cit_cfg.get("fuzzy_threshold", 90)), int(cit_cfg.get("neighbor_lines", 1))
        )

    seen: set[tuple[str, str]] = set()
    dropped = 0
    for m in outcome.output.medications:
        vq = verify(m.segment_id, m.quote)
        if vq is None:
            dropped += 1
            continue
        key = (m.name.strip().lower(), m.phase)
        if key in seen:
            continue
        seen.add(key)
        cit = registry.add(vq)
        atc_cat = category_from_atc(m.atc_guess)
        result.items.append(
            MedicationItem(
                id=f"med-txt-{len(result.items) + 1}",
                name=m.name,
                dose=m.dose,
                phase=m.phase,
                category=m.category if m.category != "other" or not atc_cat else atc_cat,
                atc=m.atc_guess,
                atc_is_guess=m.atc_guess is not None,
                source="text",
                citation_id=cit.id,
                day=cit.day,
            )
        )
    for a in outcome.output.allergies:
        vq = verify(a.segment_id, a.quote)
        if vq is None:
            dropped += 1
            continue
        cit = registry.add(vq)
        if not any(x.substance.lower() == a.substance.lower() for x in result.allergies):
            result.allergies.append(AllergyItem(substance=a.substance, reaction=a.reaction, citation_id=cit.id))
    for e in outcome.output.adverse_effects:
        vq = verify(e.segment_id, e.quote)
        if vq is None:
            dropped += 1
            continue
        result.adverse_effects.append(AdverseEffectItem(drug=e.drug, effect=e.effect, citation_id=registry.add(vq).id))
    if dropped:
        warnings.append(("MEDICATION_CITATION_NOT_FOUND", f"{dropped} položek farmakoterapie bez ověřené citace vyřazeno."))
    return result, outcome.usage
