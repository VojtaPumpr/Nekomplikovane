"""Export finished analyses from the app store into one JSON file (no keys, no LLM logs).

Use it after a local run with your own LLM key; the file is then imported on the server
with ``scripts/import_analyses.py`` – the server needs no key just to show the results.

    STORAGE_BACKEND=iris python scripts/export_analyses.py --out runs/export/analyzy.json
    python scripts/export_analyses.py --cases dataset_demo/vyber_analyzy.csv

Each item carries the case pseudonym (encounters are matched by it on import) and a
SHA-256 fingerprint of every cited document, so the import can refuse results whose
citations would not point at the same text.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "backend"), str(REPO / "src"), str(REPO / "scripts")]

from app.settings import _load_dotenv  # noqa: E402

FORMAT = "mezi-radky-analyses/1"


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def export(container, wanted: list[str] | None = None) -> dict:
    from app.services.clinical import pseudonym

    items = []
    for patient in container.clinical.patients():
        for enc in container.clinical.encounters(patient["id"]):
            cid = pseudonym(enc) or pseudonym(patient)
            if wanted is not None and cid not in wanted:
                continue
            raw = container.app.latest_result(enc["id"])
            if raw is None:
                continue
            case = container.clinical.case(enc["id"])
            docs = {}
            for cit in raw.get("citations", []):
                ref = cit.get("document_reference_id")
                doc = case.document(ref) if case and ref else None
                if doc is not None and ref not in docs:
                    docs[ref] = fingerprint(doc.content)
            items.append({"case_id": cid, "encounter_id": enc["id"], "patient_id": patient["id"],
                          "documents": docs, "result": raw})
    items.sort(key=lambda i: i["case_id"] or "")
    models = sorted({(i["result"].get("version") or {}).get("model", "?") for i in items})
    return {"_format": FORMAT, "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "models": models,
            "count": len(items), "items": items}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=REPO / "runs" / "export" / "analyzy.json", help="Soubor, nebo - (stdout)")
    ap.add_argument("--cases", type=Path, help="Jen vybrané případy (stejný formát jako seed_test_analyses.py)")
    args = ap.parse_args()

    _load_dotenv()
    from app.container import Container
    from seed_test_analyses import read_case_ids

    container = Container()
    wanted = set(read_case_ids(args.cases)) if args.cases else None
    data = export(container, wanted)
    text = json.dumps(data, ensure_ascii=False)
    if str(args.out) == "-":
        sys.stdout.write(text)
        sys.stdout.flush()
        target = "stdout"
    else:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
        target = str(args.out)
    size = len(text.encode("utf-8")) / 1e6
    print(f"Exportováno analýz: {data['count']} (model: {', '.join(data['models']) or '–'}) -> {target} ({size:.1f} MB)",
          file=sys.stderr)
    if wanted is not None and data["count"] < len(wanted):
        print(f"Pozor: z {len(wanted)} vybraných případů má výsledek jen {data['count']}.", file=sys.stderr)
    return 0 if data["count"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
