"""Evaluation metrics (tech. spec 12.2 + project spec 7)."""

from __future__ import annotations

from collections import Counter, defaultdict

from ..models import PATIENT_GRADES
from ..rules.engine import grade_rank


def classification_metrics(gold: list[str], pred: list[str], labels: list[str] | None = None) -> dict:
    labels = labels or PATIENT_GRADES
    n = len(gold)
    correct = sum(g == p for g, p in zip(gold, pred))
    per_class = {}
    f1s = []
    for c in labels:
        tp = sum(g == c and p == c for g, p in zip(gold, pred))
        fp = sum(g != c and p == c for g, p in zip(gold, pred))
        fn = sum(g == c and p != c for g, p in zip(gold, pred))
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        support = tp + fn
        per_class[c] = {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4), "support": support}
        if support:
            f1s.append(f1)
    return {
        "n": n,
        "accuracy": round(correct / n, 4) if n else 0.0,
        "macro_f1": round(sum(f1s) / len(f1s), 4) if f1s else 0.0,
        "per_class": per_class,
    }


def confusion(gold: list[str], pred: list[str], labels: list[str]) -> list[list[int]]:
    idx = {c: i for i, c in enumerate(labels)}
    m = [[0] * len(labels) for _ in labels]
    for g, p in zip(gold, pred):
        if g in idx and p in idx:
            m[idx[g]][idx[p]] += 1
    return m


def within_one(gold: list[str], pred: list[str]) -> float:
    ok = [abs(grade_rank(g) - grade_rank(p)) <= 1 for g, p in zip(gold, pred) if p in PATIENT_GRADES]
    return round(sum(ok) / len(ok), 4) if ok else 0.0


def detection_and_distance(gold: list[str], pred: list[str]) -> dict:
    """Clinically oriented view: was a complication found at all, and how far off is the grade.

    Only cases with an assigned grade (``pred`` in PATIENT_GRADES) count; ``not_assigned``
    is reported by ``coverage``. Distance = difference of ordinal ranks (none < I < … < V).
    """
    pairs = [(g, p) for g, p in zip(gold, pred) if p in PATIENT_GRADES and g in PATIENT_GRADES]
    pos = [(g, p) for g, p in pairs if g != "none"]
    neg = [(g, p) for g, p in pairs if g == "none"]
    missed = sum(p == "none" for _, p in pos)
    false_alarm = sum(p != "none" for _, p in neg)
    dist = [grade_rank(p) - grade_rank(g) for g, p in pairs]
    return {
        "missed_complications": missed,  # gold has a complication, prediction "none"
        "false_alarms": false_alarm,  # gold "none", prediction a complication
        "detection_sensitivity": round((len(pos) - missed) / len(pos), 4) if pos else None,
        "detection_specificity": round((len(neg) - false_alarm) / len(neg), 4) if neg else None,
        "mean_abs_grade_error": round(sum(abs(d) for d in dist) / len(dist), 4) if dist else None,
        "under_graded": sum(d < 0 for d in dist),
        "over_graded": sum(d > 0 for d in dist),
        "off_by_2_plus": sum(abs(d) >= 2 for d in dist),
    }


def error_type(gold: str, pred: str) -> str:
    """Priority class of an error for the manual error analysis (lower = look first)."""
    if gold == pred:
        return "ok"
    if pred not in PATIENT_GRADES:
        return "0_not_assigned"
    if gold != "none" and pred == "none":
        return "1_missed"
    d = abs(grade_rank(pred) - grade_rank(gold))
    if d >= 2:
        return "2_off_by_2_plus"
    if gold == "none":
        return "3_false_alarm"
    return "4_off_by_1"


def full_report(rows: list[dict]) -> dict:
    """``rows``: case_id, gold, pred, confidence_level, confidence_score, certainty_group,
    citation_matches (dict), usage (dict)."""
    gold = [r["gold"] for r in rows]
    pred = [r["pred"] for r in rows]
    strict_pred = [p if p in PATIENT_GRADES else "not_assigned" for p in pred]
    strict = classification_metrics(gold, strict_pred)
    covered = [(g, p) for g, p in zip(gold, pred) if p in PATIENT_GRADES]
    cov_metrics = classification_metrics([g for g, _ in covered], [p for _, p in covered]) if covered else None

    calib: dict[str, dict] = {}
    by_level: dict[str, list[bool]] = defaultdict(list)
    bins: dict[str, list[bool]] = defaultdict(list)
    for r in rows:
        if r.get("confidence_level"):
            by_level[r["confidence_level"]].append(r["gold"] == r["pred"])
        s = r.get("confidence_score")
        if s is not None:
            b = min(int(s * 5), 4)
            bins[f"{b / 5:.1f}-{(b + 1) / 5:.1f}"].append(r["gold"] == r["pred"])
    for k, v in by_level.items():
        calib[k] = {"n": len(v), "accuracy": round(sum(v) / len(v), 4)}
    calib_bins = {k: {"n": len(v), "accuracy": round(sum(v) / len(v), 4)} for k, v in sorted(bins.items())}

    groups: dict[str, list[bool]] = defaultdict(list)
    for r in rows:
        if r.get("certainty_group"):
            groups[r["certainty_group"]].append(r["gold"] == r["pred"])
    certainty = {k: {"n": len(v), "accuracy": round(sum(v) / len(v), 4)} for k, v in groups.items()}

    cit = Counter()
    for r in rows:
        cit.update(r.get("citation_matches") or {})
    total_cit = sum(cit.values())
    usage = Counter()
    for r in rows:
        usage.update(r.get("usage") or {})
    return {
        "n": len(rows),
        "accuracy": strict["accuracy"],
        "macro_f1": strict["macro_f1"],
        "per_class": strict["per_class"],
        "coverage": round(len(covered) / len(rows), 4) if rows else 0.0,
        "accuracy_on_covered": cov_metrics["accuracy"] if cov_metrics else None,
        "macro_f1_on_covered": cov_metrics["macro_f1"] if cov_metrics else None,
        "strict_accuracy": strict["accuracy"],
        "within_one_grade": within_one(gold, pred),
        **detection_and_distance(gold, pred),
        "calibration_by_level": calib,
        "calibration_by_score": calib_bins,
        "accuracy_by_certainty": certainty,
        "citation_validity": {
            k: {"n": v, "share": round(v / total_cit, 4)} for k, v in sorted(cit.items())
        }
        if total_cit
        else {},
        "usage": {
            "calls": usage.get("calls", 0),
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
            "latency_s_total": round(usage.get("latency_s", 0.0), 2),
            "per_case_tokens": round((usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0)) / len(rows), 1)
            if rows
            else 0,
        },
        "confusion_labels": PATIENT_GRADES + (["not_assigned"] if any(p == "not_assigned" for p in pred) else []),
    }
