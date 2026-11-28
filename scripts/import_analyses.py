"""Import analyses exported by ``scripts/export_analyses.py`` (e.g. on the server).

Every result is stored the same way a finished analysis job stores it (app store +
FHIR mirror) and gets a ``done`` job, so the app shows the patient as analysed and the
management statistics pick it up. No LLM key is needed.

    STORAGE_BACKEND=iris python scripts/import_analyses.py runs/export/analyzy.json
    python scripts/import_analyses.py analyzy.json --dry-run

Safety checks per item (a failed item is skipped, the rest is imported):

* the hospitalization is found by encounter ID, or by the case pseudonym when the
  target database assigned different IDs (IDs in the result are then rewritten);
* every cited document must exist with exactly the same text (SHA-256) – otherwise the
  citations would point at wrong spans (rule 2 in AGENTS.md);
* a result with the same ``analysis_id`` is not imported twice (re-running is safe).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "backend"), str(REPO / "src")]

from app.settings import _load_dotenv  # noqa: E402

FORMAT = "mezi-radky-analyses/1"


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def encounter_index(container) -> dict[str, str]:
    from app.services.clinical import pseudonym

    out: dict[str, str] = {}
    for patient in container.clinical.patients():
        for enc in container.clinical.encounters(patient["id"]):
            cid = pseudonym(enc) or pseudonym(patient)
            if cid:
                out.setdefault(cid, enc["id"])
    return out


def import_items(container, data: dict, dry_run: bool = False) -> dict[str, list[str]]:
    """Returns ``{"imported": [...], "skipped": [...], "failed": [...]}`` (case IDs / reasons)."""
    from cdc_harness.models import AnalysisResult
    from storage.memory.app import now_iso

    if data.get("_format") != FORMAT:
        raise ValueError(f"Neznámý formát souboru: {data.get('_format')!r} (čekám {FORMAT})")
    report: dict[str, list[str]] = {"imported": [], "skipped": [], "failed": []}
    by_case: dict[str, str] | None = None

    for item in data.get("items", []):
        cid = item.get("case_id") or "?"
        eid = item.get("encounter_id")
        if not eid or container.clinical.encounter(eid) is None:
            by_case = by_case if by_case is not None else encounter_index(container)
            eid = by_case.get(cid)
        if not eid:
            report["failed"].append(f"{cid}: hospitalizace není v databázi")
            continue
        case = container.clinical.case(eid)
        if case is None:
            report["failed"].append(f"{cid}: hospitalizaci nejde načíst")
            continue
        if case.case_id and cid != "?" and case.case_id != cid:
            report["failed"].append(f"{cid}: ID {eid} patří jinému případu ({case.case_id})")
            continue
        bad = []
        for ref, digest in (item.get("documents") or {}).items():
            doc = case.document(ref)
            if doc is None or fingerprint(doc.content) != digest:
                bad.append(ref)
        if bad:
            report["failed"].append(f"{cid}: text {len(bad)} citovaných dokumentů nesedí (jiná verze dat?)")
            continue

        raw = dict(item["result"])
        if any(r.get("analysis_id") == raw.get("analysis_id") for r in container.app.list_results(eid)):
            report["skipped"].append(f"{cid}: už naimportováno")
            continue
        raw["encounter_id"] = case.encounter_id
        raw["patient_id"] = case.patient_id
        try:
            result = AnalysisResult.model_validate(raw)
        except Exception as exc:  # noqa: BLE001 - report and continue with the rest
            report["failed"].append(f"{cid}: neplatný výsledek ({type(exc).__name__})")
            continue
        if not dry_run:
            container.jobs.store_result(eid, result)
            now = now_iso()
            container.app.save_job({
                "id": f"job-imp-{uuid.uuid4().hex[:8]}", "encounter_id": eid, "status": "done",
                "created_at": now, "started_at": now, "finished_at": now, "error": None,
                "result_ref": result.analysis_id, "imported": True,
            })
        report["imported"].append(cid)

    if not dry_run and report["imported"]:
        container.clinical.invalidate()
        stats = getattr(container, "stats", None)
        if stats is not None:
            stats.invalidate()
    return report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("file", type=Path, help="JSON z export_analyses.py, nebo - (stdin)")
    ap.add_argument("--dry-run", action="store_true", help="Jen zkontrolovat, nic neukládat")
    args = ap.parse_args()

    _load_dotenv()
    from app.container import Container

    raw = sys.stdin.read() if str(args.file) == "-" else args.file.read_text(encoding="utf-8")
    data = json.loads(raw)
    container = Container()
    report = import_items(container, data, dry_run=args.dry_run)
    verb = "Zkontrolováno (dry-run)" if args.dry_run else "Naimportováno"
    print(f"{verb}: {len(report['imported'])}, přeskočeno: {len(report['skipped'])}, chyby: {len(report['failed'])}")
    for line in report["failed"][:20]:
        print(f"  CHYBA {line}")
    if len(report["failed"]) > 20:
        print(f"  … a dalších {len(report['failed']) - 20}")
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
