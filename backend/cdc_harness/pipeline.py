"""End-to-end analysis of one case (steps 0–6)."""

from __future__ import annotations

import os

import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from . import HARNESS_VERSION
from .aggregate.aggregate import aggregate
from .case import CaseInput
from .config import Config
from .extract.extractor import FewShotExample, RunResult, load_prompt, run_extraction
from .extract.llm_call import call_validated
from .fewshot.retrieval import FewShotRetriever
from .llm_client import CallContext, LLMClient
from .medication.extract import extract_medication
from .models import AnalysisResult, AnalysisWarning, DaySummary, DaySummaryOutput, RunSummary, Usage, VersionInfo
from .prep.segment import PreparedCase, prepare_case, render_documents
from .rules.engine import CdcRules

class AnalysisError(RuntimeError):
    """The analysis produced no usable result (e.g. no valid LLM run)."""


FORBIDDEN_IN_SUMMARY = re.compile(r"komplikac|infekc|leak|píštěl|krvácen|absces|selhán|sepse|insuficien", re.IGNORECASE)


def _add_usage(total: Usage, part: Usage) -> None:
    total.calls += part.calls
    total.prompt_tokens += part.prompt_tokens
    total.completion_tokens += part.completion_tokens
    total.latency_s += part.latency_s


def day_summaries(
    prepared: PreparedCase, client: LLMClient, prompt: str, complication_days: set[int], cfg: dict
) -> tuple[list[DaySummary], Usage]:
    """P2: short AI summary per day. Falls back (drops the summary) when it mentions a
    complication on a day without an extracted complication (project spec 6.5)."""
    days = sorted({d.doc.day for d in prepared.documents if d.doc.day is not None})
    msgs = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"Dny: {days}\n\n" + render_documents(prepared)},
    ]
    out = call_validated(
        client, msgs, DaySummaryOutput, CallContext(prepared.case.case_id, "day_summary"), 0.0,
        int(cfg.get("llm", {}).get("max_retries", 2)),
    )
    if out.output is None:
        return [], out.usage
    res = []
    for item in out.output.days:
        text = " ".join(item.summary.split()[:15])
        if item.day not in complication_days and FORBIDDEN_IN_SUMMARY.search(text):
            continue
        res.append(DaySummary(day=item.day, summary=text, source="ai"))
    return res, out.usage


def analyze_case(
    case: CaseInput,
    cfg: Config,
    client: LLMClient,
    retriever: FewShotRetriever | None = None,
    mode: str = "full",
    analysis_id: str | None = None,
    with_medication: bool | None = None,
) -> AnalysisResult:
    """Run the whole harness on one case and return the JSON-able result."""
    llm_cfg = cfg.section("llm")
    runs_cfg = cfg.section("runs")
    if mode == "fast":
        n_runs = int(runs_cfg.get("fast_mode_n", 1))
        temperature = float(runs_cfg.get("fast_temperature", 0.0))
    else:
        # ANALYSIS_RUNS overrides config.yaml (e.g. cheaper runs on the server)
        n_runs = int(os.environ.get("ANALYSIS_RUNS") or runs_cfg.get("n", 5))
        temperature = float(llm_cfg.get("temperature", 0.7))
    rules = CdcRules.load(cfg.path(cfg["rules"]))
    extract_prompt, extract_version = load_prompt(cfg.path(cfg["prompt"]["extract"]))

    prepared = prepare_case(case, max_prompt_tokens=int(llm_cfg.get("context_tokens", 32000)))

    examples: list[FewShotExample] = []
    fs_enabled = bool(cfg.section("few_shot").get("enabled")) and retriever is not None
    if fs_enabled:
        examples = retriever.retrieve(case)

    def one(run: int) -> RunResult:
        return run_extraction(run, prepared, client, rules, extract_prompt, cfg, temperature, examples)

    workers = max(1, min(int(runs_cfg.get("workers", 4)), n_runs))
    if workers == 1:
        runs = [one(r) for r in range(1, n_runs + 1)]
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            runs = list(pool.map(one, range(1, n_runs + 1)))

    if not any(r.valid for r in runs):
        # Never store an empty result: the UI would show "no complications".
        first = next((r.error for r in runs if r.error), "unknown error")
        raise AnalysisError(f"Žádný běh modelu nebyl validní ({len(runs)}×): {first}")
    agg, registry = aggregate(runs, prepared, cfg)
    usage = Usage()
    for r in runs:
        _add_usage(usage, r.usage)

    warnings = list(agg.warnings)
    medication = None
    med_version = None
    if with_medication if with_medication is not None else bool(cfg.section("medication").get("enabled", True)):
        med_prompt, med_version = load_prompt(cfg.path(cfg["prompt"]["medication"]))
        med_warnings: list[tuple[str, str]] = []
        medication, med_usage = extract_medication(prepared, client, med_prompt, cfg, registry, med_warnings)
        _add_usage(usage, med_usage)
        for code, msg in med_warnings:
            warnings.append(AnalysisWarning(code=code, severity="info", message=msg))

    summaries: list[DaySummary] = []
    if cfg.section("day_summary").get("enabled"):
        ds_prompt, _ = load_prompt(cfg.path(cfg["prompt"]["day_summary"]))
        summaries, ds_usage = day_summaries(prepared, client, ds_prompt, {c.onset_day for c in agg.complications}, cfg)
        _add_usage(usage, ds_usage)

    return AnalysisResult(
        analysis_id=analysis_id or f"an-{uuid.uuid4().hex[:12]}",
        case_id=case.case_id,
        encounter_id=case.encounter_id,
        patient_id=case.patient_id,
        status="preliminary",
        grade=agg.grade,
        candidates=agg.candidates,
        confidence=agg.confidence,
        complications=agg.complications,
        low_support=agg.low_support,
        citations=registry.citations,
        warnings=warnings,
        intraoperative=agg.intraoperative,
        medication=medication,
        day_summaries=summaries,
        runs=[
            RunSummary(
                run=r.run, valid=r.valid, candidates=r.candidates, n_complications=len(r.complications), error=r.error
            )
            for r in runs
        ],
        few_shot_cases=[e.case_id for e in examples],
        version=VersionInfo(
            harness=HARNESS_VERSION,
            model=getattr(client, "model", "unknown"),
            prompt=extract_version,
            rules=rules.version,
            embedding=getattr(getattr(retriever, "embedder", None), "name", None) if fs_enabled else None,
            few_shot=fs_enabled,
            n_runs=n_runs,
            medication_prompt=med_version,
        ),
        usage=usage,
        created_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
