"""Spustí analýzu pro všechny hospitalizace nahrané v IRIS FHIR.

Používá se po ``make build-test && make load``: data obsahují jen test split, takže
vzniknou analýzy s citacemi přesně pro testovací případy. Bez LLM klíče se použijí
syntetické fixtures z ``backend/tests/fixtures/llm_test`` (``LLM_MODE=fake``).

    LLM_MODE=fake STORAGE_BACKEND=iris python scripts/seed_test_analyses.py

Jen vybrané případy (CSV/TXT se sloupcem ``case_id`` nebo jedním pseudonymem na řádek)::

    python scripts/seed_test_analyses.py --real-llm --cases dataset_demo/vyber_analyzy.csv --limit 5
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from concurrent.futures import FIRST_COMPLETED, wait
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "backend"), str(REPO / "src")]

from app.settings import _load_dotenv  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeout", type=float, default=1800, help="Max. čekání na analýzy (s)")
    ap.add_argument("--skip-existing", action="store_true", help="Přeskočit hospitalizace, které už mají výsledek")
    ap.add_argument(
        "--real-llm",
        action="store_true",
        help="Analyzovat skutečným modelem (LLM_API_KEY). Bez přepínače vždy jen syntetické fixtures – "
        "jinak by jedno spuštění poslalo na model stovky případů.",
    )
    ap.add_argument("--cases", type=Path, help="Soubor s vybranými případy (sloupec case_id, nebo pseudonym na řádek)")
    ap.add_argument("--require-few-shot", action="store_true",
                    help="Skončit, když few-shot index není dostupný (jinak se analyzuje bez few-shot)")
    ap.add_argument("--limit", type=int, help="Analyzovat nejvýš N hospitalizací (po vynechání hotových)")
    args = ap.parse_args()

    _load_dotenv()
    if args.real_llm:
        os.environ["LLM_MODE"] = "real"
    else:
        # .env typically contains LLM_MODE=auto -> with an exported key it would call the real model
        os.environ["LLM_MODE"] = "fake"
    print(f"LLM_MODE={os.environ['LLM_MODE']}", flush=True)

    from app.container import Container

    container = Container()
    if args.require_few_shot and container.cfg.section("few_shot").get("enabled"):
        retriever = container.retriever()
        if retriever is None:
            print("Few-shot není dostupný: chybí index (make index-train-iris) "
                  "nebo balík sentence-transformers (pip install sentence-transformers).", file=sys.stderr)
            return 2
        print(f"Few-shot: index {retriever.index.count()} případů (IRIS vector search)", flush=True)
    backend = container.settings.storage_backend
    if backend != "iris":
        print(f"Pozor: STORAGE_BACKEND={backend!r}, očekávám 'iris'.", file=sys.stderr)

    from app.services.clinical import pseudonym

    wanted = read_case_ids(args.cases) if args.cases else None
    encounters: list[str] = []
    by_case: dict[str, str] = {}
    patients = container.clinical.patients()
    for patient in patients:
        for encounter in container.clinical.encounters(patient["id"]):
            encounters.append(encounter["id"])
            cid = pseudonym(encounter) or pseudonym(patient)
            if cid:
                by_case.setdefault(cid, encounter["id"])
    if wanted is not None:
        missing = [cid for cid in wanted if cid not in by_case]
        if missing:
            print(f"Pozor: {len(missing)} vybraných případů není v IRIS: {', '.join(missing[:10])}", file=sys.stderr)
        encounters = [by_case[cid] for cid in wanted if cid in by_case]

    if args.skip_existing:
        done = {job["encounter_id"] for job in container.app.list_jobs() if job.get("status") == "done"}
        encounters = [eid for eid in encounters if eid not in done]

    if args.limit is not None:
        encounters = encounters[: args.limit]

    print(f"Pacientů: {len(patients)}, hospitalizací k analýze: {len(encounters)}")
    if not encounters:
        return 0

    jobs = [container.jobs.submit_analysis(eid)["id"] for eid in encounters]
    pending = set(container.jobs.futures.values())
    total = len(pending)
    print(f"Spuštěno analýz: {total}", flush=True)
    if args.real_llm:
        print("Jeden pacient = několik volání modelu, první výsledek typicky za 2–5 min; průběh každou minutu.",
              flush=True)
    started = time.monotonic()
    deadline = started + args.timeout
    last_beat = started
    done = 0
    while pending:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(f"Analýzy nedoběhly do {args.timeout:.0f}s ({done}/{total})")
        finished, pending = wait(
            pending, timeout=min(10, remaining), return_when=FIRST_COMPLETED
        )
        for future in finished:
            future.result()
        now = time.monotonic()
        if finished:
            done += len(finished)
            print(f"  hotovo {done}/{total} ({(now - started) / 60:.0f} min)", flush=True)
            last_beat = now
        elif now - last_beat >= 60:
            print(f"  běží… hotovo {done}/{total} ({(now - started) / 60:.0f} min)", flush=True)
            last_beat = now

    finished = {job["id"]: job for job in container.app.list_jobs()}
    selected = [finished[jid] for jid in jobs if jid in finished]
    failed = [job for job in selected if job.get("status") != "done"]
    print(f"Analýz: {len(selected)}, hotovo: {len(selected) - len(failed)}, selhalo: {len(failed)}")
    for job in failed[:15]:
        print(f"  {job['encounter_id']}: {job.get('error')}")
    return 1 if failed else 0


def read_case_ids(path: Path) -> list[str]:
    """Case IDs in file order: a ``;``/``,`` CSV with a ``case_id`` column, or one ID per line.

    ``-`` reads standard input (``make analyze-demo`` pipes the file in, because bind mounts
    of the developer's files are not readable in the container on every Docker setup)."""
    text = sys.stdin.read() if str(path) == "-" else path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if lines and "case_id" in lines[0]:
        delim = ";" if ";" in lines[0] else ","
        ids = [row["case_id"].strip() for row in csv.DictReader(lines, delimiter=delim)]
    else:
        ids = [ln.strip() for ln in lines if ln.strip() and not ln.startswith("#")]
    return list(dict.fromkeys(i for i in ids if i))


if __name__ == "__main__":
    raise SystemExit(main())
