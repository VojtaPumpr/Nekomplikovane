"""``cdc eval`` / ``cdc baseline`` / ``cdc predict``: batch runs and run outputs (tech. spec 12.3)."""

from __future__ import annotations

import csv
import json
import shutil
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Callable

import yaml

from ..case import CaseInput, case_from_xml
from ..config import Config
from ..extract.llm_call import call_validated
from ..labels import normalize_grade
from ..llm_client import CallContext, LLMClient
from ..models import PATIENT_GRADES, AnalysisResult, BaselineOutput
from ..pipeline import analyze_case
from ..prep.segment import prepare_case, render_case_header, render_documents
from .metrics import confusion, error_type, full_report

EMPTY_DEFAULT = {
    "complications": [],
    "intraoperative": {"no_complications_stated": None, "events": []},
    "medications": [],
    "allergies": [],
    "adverse_effects": [],
    "grade": "none",
    "rationale": "",
    "days": [],
}


def case_path(cfg: Config, case_id: str, dataset_dir: str | Path | None = None) -> Path:
    base = Path(dataset_dir) if dataset_dir else cfg.path(cfg["dataset_dir"])
    return base / cfg.get("xml_glob", "{case_id}_documents_content.xml").format(case_id=case_id)


def certainty_group(result: AnalysisResult) -> str:
    if not result.complications:
        return "no_complications"
    return "only_certain" if all(c.certainty == "certain" for c in result.complications) else "has_suspected"


def _citation_matches(result: AnalysisResult) -> dict[str, int]:
    out: dict[str, int] = {}
    for c in result.citations:
        out[c.match] = out.get(c.match, 0) + 1
    return out


def run_pipeline_batch(
    cfg: Config,
    client: LLMClient,
    cases: list[tuple[str, str | None]],
    out_dir: Path,
    retriever=None,
    mode: str = "full",
    workers: int = 2,
    dataset_dir: str | None = None,
    progress: Callable[[str], None] = print,
) -> list[dict]:
    """Analyze cases ``[(case_id, gold or None)]``; never crashes on a single case."""
    (out_dir / "results").mkdir(parents=True, exist_ok=True)

    def one(item: tuple[str, str | None]) -> dict:
        cid, gold = item
        row = {"case_id": cid, "gold": gold}
        try:
            case = case_from_xml(case_path(cfg, cid, dataset_dir))
            res = analyze_case(case, cfg, client, retriever=retriever, mode=mode, with_medication=False)
            (out_dir / "results" / f"{cid}.json").write_text(res.model_dump_json(indent=2), encoding="utf-8")
            row.update(
                pred=res.grade,
                candidates="/".join(res.candidates),
                confidence_score=res.confidence.score,
                confidence_level=res.confidence.level,
                warnings=",".join(sorted({w.code for w in res.warnings})),
                n_complications=len(res.complications),
                certainty_group=certainty_group(res),
                citation_matches=_citation_matches(res),
                usage=res.usage.model_dump(),
                error="",
            )
        except Exception as exc:  # report, do not crash the batch
            row.update(pred="not_assigned", candidates="", error=f"{type(exc).__name__}: {exc}")
            (out_dir / "errors.log").open("a", encoding="utf-8").write(f"{cid}\n{traceback.format_exc()}\n")
        progress(f"{cid}: gold={gold} pred={row['pred']} {row.get('error', '')}")
        return row

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        return list(pool.map(one, cases))


def run_baseline_batch(
    cfg: Config, client: LLMClient, cases: list[tuple[str, str | None]], out_dir: Path, workers: int = 2,
    dataset_dir: str | None = None, progress: Callable[[str], None] = print,
) -> list[dict]:
    """Zero-shot baseline: one prompt 'return the grade' (no rules, no citations)."""
    prompt = cfg.path(cfg["prompt"]["baseline"]).read_text(encoding="utf-8")

    def one(item):
        cid, gold = item
        row = {"case_id": cid, "gold": gold, "pred": "not_assigned", "candidates": "", "error": ""}
        try:
            case = case_from_xml(case_path(cfg, cid, dataset_dir))
            prepared = prepare_case(case, int(cfg.section("llm").get("context_tokens", 32000)))
            msgs = [
                {"role": "system", "content": prompt},
                {"role": "user", "content": render_case_header(case) + "\n\n" + render_documents(prepared)},
            ]
            out = call_validated(client, msgs, BaselineOutput, CallContext(cid, "baseline"), 0.0,
                                 int(cfg.section("llm").get("max_retries", 2)))
            if out.output is not None:
                g = normalize_grade(out.output.grade, "0")
                row["pred"] = g if g in PATIENT_GRADES else "not_assigned"
                row["candidates"] = row["pred"]
            else:
                row["error"] = out.error or ""
            row["usage"] = out.usage.model_dump()
        except Exception as exc:
            row["error"] = f"{type(exc).__name__}: {exc}"
        progress(f"{cid}: gold={gold} pred={row['pred']}")
        return row

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        return list(pool.map(one, cases))


# ---------------------------------------------------------------- outputs


def write_outputs(
    rows: list[dict], out_dir: Path, cfg: Config, name: str, compare_dirs: dict[str, Path] | None = None,
    extra_versions: dict | None = None,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    fields = ["case_id", "gold", "pred", "candidates", "confidence_score", "confidence_level", "warnings",
              "n_complications", "certainty_group", "error"]
    with (out_dir / "predictions.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, delimiter=";", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    (out_dir / "config.yaml").write_text(yaml.safe_dump(dict(cfg), allow_unicode=True, sort_keys=False), encoding="utf-8")
    versions = {"name": name, "created": datetime.now().isoformat(timespec="seconds"), **(extra_versions or {})}
    (out_dir / "versions.json").write_text(json.dumps(versions, ensure_ascii=False, indent=2), encoding="utf-8")

    labelled = [r for r in rows if r.get("gold")]
    if not labelled:
        return {}
    metrics = full_report(labelled)
    (out_dir / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    write_error_sheet(labelled, out_dir)
    labels = metrics["confusion_labels"]
    m = confusion([r["gold"] for r in labelled], [r["pred"] for r in labelled], labels)
    with (out_dir / "confusion_matrix.csv").open("w", encoding="utf-8", newline="") as fh:
        fh.write("gold\\pred;" + ";".join(labels) + "\n")
        for lab, row in zip(labels, m):
            fh.write(lab + ";" + ";".join(map(str, row)) + "\n")
    _plot_confusion(m, labels, out_dir / "confusion_matrix.png")

    compare = {}
    for label, d in (compare_dirs or {}).items():
        p = Path(d) / "metrics.json"
        if p.exists():
            compare[label] = json.loads(p.read_text(encoding="utf-8"))
    (out_dir / "report.md").write_text(render_report(name, metrics, m, labels, labelled, compare), encoding="utf-8")
    return metrics


ERROR_CAUSES = "A model | B citace | C pravidla | D agregace | E label | F data"


def write_error_sheet(rows: list[dict], out_dir: Path) -> None:
    """``errors.csv``: wrong cases by priority with empty columns for the manual error analysis."""
    errs = sorted((r for r in rows if r["gold"] != r["pred"]), key=lambda r: (error_type(r["gold"], r["pred"]), r["case_id"]))
    fields = ["priority", "case_id", "gold", "pred", "candidates", "confidence_level", "n_complications", "warnings",
              "error", "result_json", "cause", "note", "proposed_fix"]
    with (out_dir / "errors.csv").open("w", encoding="utf-8", newline="") as fh:
        fh.write(f"# cause: {ERROR_CAUSES}\n")
        w = csv.DictWriter(fh, fieldnames=fields, delimiter=";", extrasaction="ignore")
        w.writeheader()
        for r in errs:
            w.writerow({**r, "priority": error_type(r["gold"], r["pred"]), "result_json": f"results/{r['case_id']}.json",
                        "cause": "", "note": "", "proposed_fix": ""})


def _plot_confusion(m, labels, path: Path) -> None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.imshow(m, cmap="Blues")
    ax.set_xticks(range(len(labels)), labels, rotation=45)
    ax.set_yticks(range(len(labels)), labels)
    ax.set_xlabel("predikce")
    ax.set_ylabel("gold")
    for i, row in enumerate(m):
        for j, v in enumerate(row):
            if v:
                ax.text(j, i, str(v), ha="center", va="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def _fmt(v) -> str:
    return "–" if v is None else f"{v:.3f}" if isinstance(v, float) else str(v)


def render_report(name: str, metrics: dict, m, labels, rows, compare: dict[str, dict]) -> str:
    out = [f"# Evaluace – {name}", "", f"Případů: {metrics['n']}", ""]
    out += ["## Souhrn", "", "| metrika | hodnota |", "|---|---|"]
    for k in ("accuracy", "macro_f1", "coverage", "accuracy_on_covered", "strict_accuracy", "within_one_grade",
              "missed_complications", "false_alarms", "detection_sensitivity", "detection_specificity",
              "mean_abs_grade_error", "under_graded", "over_graded", "off_by_2_plus"):
        out.append(f"| {k} | {_fmt(metrics.get(k))} |")
    if compare:
        out += ["", "## Baseline vs. aktuální běh", ""]
        cols = list(compare) + ["aktuální běh"]
        out.append("| metrika | " + " | ".join(cols) + " |")
        out.append("|---|" + "---|" * len(cols))
        all_metrics = [compare[c] for c in compare] + [metrics]
        for k in ("accuracy", "macro_f1", "coverage", "strict_accuracy", "missed_complications",
                  "detection_sensitivity", "mean_abs_grade_error", "off_by_2_plus"):
            out.append(f"| {k} | " + " | ".join(_fmt(x.get(k)) for x in all_metrics) + " |")
        for g in PATIENT_GRADES:
            out.append(
                f"| F1 {g} | " + " | ".join(_fmt(x.get("per_class", {}).get(g, {}).get("f1")) for x in all_metrics) + " |"
            )
    out += ["", "## Po třídách", "", "| třída | precision | recall | F1 | support |", "|---|---|---|---|---|"]
    for g, v in metrics["per_class"].items():
        out.append(f"| {g} | {v['precision']:.3f} | {v['recall']:.3f} | {v['f1']:.3f} | {v['support']} |")
    out += ["", "## Matice záměn (řádky gold, sloupce predikce)", "",
            "| gold \\ pred | " + " | ".join(labels) + " |", "|---|" + "---|" * len(labels)]
    for lab, row in zip(labels, m):
        out.append(f"| {lab} | " + " | ".join(str(x) for x in row) + " |")
    if metrics.get("calibration_by_level"):
        out += ["", "## Kalibrace jistoty", "", "| úroveň | n | accuracy |", "|---|---|---|"]
        for k, v in metrics["calibration_by_level"].items():
            out.append(f"| {k} | {v['n']} | {v['accuracy']:.3f} |")
    if metrics.get("accuracy_by_certainty"):
        out += ["", "## Přesnost podle jistoty komplikací", "", "| skupina | n | accuracy |", "|---|---|---|"]
        for k, v in metrics["accuracy_by_certainty"].items():
            out.append(f"| {k} | {v['n']} | {v['accuracy']:.3f} |")
    if metrics.get("citation_validity"):
        out += ["", "## Validita citací", "", "| shoda | počet | podíl |", "|---|---|---|"]
        for k, v in metrics["citation_validity"].items():
            out.append(f"| {k} | {v['n']} | {v['share']:.3f} |")
    u = metrics.get("usage", {})
    out += ["", "## Cena a čas", "", f"- volání LLM: {u.get('calls')}", f"- tokeny (prompt/completion): "
            f"{u.get('prompt_tokens')} / {u.get('completion_tokens')}", f"- tokenů na případ: {u.get('per_case_tokens')}",
            f"- latence celkem: {u.get('latency_s_total')} s"]
    errors = [r for r in rows if r["gold"] != r["pred"]]
    if errors:
        out += ["", "## Chyby (pro analýzu chyb, kap. 14.4) – seřazeno podle priority, k vyplnění v errors.csv", "",
                "| priorita | případ | gold | pred | varování |", "|---|---|---|---|---|"]
        for r in sorted(errors, key=lambda r: (error_type(r["gold"], r["pred"]), r["case_id"]))[:80]:
            out.append(f"| {error_type(r['gold'], r['pred'])} | {r['case_id']} | {r['gold']} | {r['pred']} | "
                       f"{r.get('warnings', '') or r.get('error', '')} |")
    return "\n".join(out) + "\n"


def copy_prompts(cfg: Config, out_dir: Path) -> None:
    dst = out_dir / "prompts"
    dst.mkdir(parents=True, exist_ok=True)
    for p in cfg["prompt"].values():
        src = cfg.path(p)
        if src.exists():
            shutil.copy(src, dst / src.name)
    rules = cfg.path(cfg["rules"])
    shutil.copy(rules, out_dir / rules.name)
