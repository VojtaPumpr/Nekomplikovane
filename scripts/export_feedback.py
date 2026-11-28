"""Export zpětné vazby lékařů (human in the loop) pro ladění promptu, pravidel a evaluaci.

Pro každou komplikaci, ke které lékař něco udělal, zapíše jeden JSON řádek:
návrh AI (stupně, jistá/suspektní, verze modelu/promptu/pravidel), konečné rozhodnutí lékaře
(potvrzeno / změna stupně / zamítnuto + důvod) a citace, které lékař odebral jako nerelevantní.

    python scripts/export_feedback.py                       # runs/feedback/feedback_<datum>.jsonl
    STORAGE_BACKEND=iris python scripts/export_feedback.py  # nad IRIS

Výstup obsahuje citace z dokumentace → patří do runs/ (v .gitignore), ne do gitu.
Jak se s exportem pracuje: documentation/zpetna_vazba.md.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "backend"), str(REPO / "src")]

from app.settings import _load_dotenv  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(REPO / "runs" / "feedback" / f"feedback_{datetime.now():%Y%m%d_%H%M}.jsonl"))
    args = ap.parse_args()
    _load_dotenv()

    from app.container import Container
    from app.services.results import CITATION_ACTIONS, split_key

    c = Container()
    actions = c.app.list_review_actions()
    by_comp: dict[str, list[dict]] = {}
    for a in actions:
        by_comp.setdefault(a["complication_id"], []).append(a)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    stats: Counter = Counter()
    with out.open("w", encoding="utf-8") as fh:
        for key, acts in sorted(by_comp.items()):
            analysis_id, comp_id = split_key(key)
            eid = acts[0].get("encounter_id") or c.app.encounter_of_analysis(analysis_id)
            res = next((r for r in c.app.list_results(eid) if r.get("analysis_id") == analysis_id), None) if eid else None
            if res is None:
                stats["skipped_missing_result"] += 1
                continue
            from cdc_harness.models import AnalysisResult

            result = AnalysisResult.model_validate(res)
            comp = next((x for x in result.complications if x.id == comp_id), None)
            case = c.clinical.case(eid)
            if comp is None or case is None:
                stats["skipped_missing_complication"] += 1
                continue
            view = c.results.complication_view(result, comp, case)
            decisions = [a for a in acts if a["action"] not in CITATION_ACTIONS and a["action"] != "undo"]
            rec = {
                "case_id": case.case_id,
                "encounter_id": eid,
                "analysis_id": analysis_id,
                "complication_id": comp_id,
                "day": comp.onset_day,
                "description": comp.description,
                "ai": {
                    "grade_candidates": comp.grade_candidates,
                    "certainty": comp.certainty,
                    "support": comp.support,
                    "model": result.version.model,
                    "prompt": result.version.prompt,
                    "rules": result.version.rules,
                },
                "physician": {
                    "status": view.status,  # current state after undos
                    "grade": view.grade,
                    "reasons": [
                        {"action": a["action"], "reason_code": a.get("reason_code"), "reason_text": a.get("reason_text")}
                        for a in decisions if a.get("reason_code") or a.get("reason_text")
                    ],
                },
                "removed_citations": [
                    {"text": q.text, "document_type": q.document_type, "relative_time": q.relative_time}
                    for q in view.removed_quotes
                ],
                "kept_citations": [q.text for q in view.complication_quotes + view.intervention_quotes],
                "actions": [{"at": a["created_at"], "action": a["action"]} for a in acts],
            }
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            stats[f"status_{view.status}"] += 1
            stats["removed_citations"] += len(view.removed_quotes)
            if view.status == "regraded":
                stats["regraded"] += 1
    print(f"{out}: " + ", ".join(f"{k} {v}" for k, v in sorted(stats.items())) if stats else f"{out}: žádná zpětná vazba")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
