"""Přehrání uložených odpovědí modelu z ``runs/llm_logs/calls.jsonl`` jako fixtures.

Umožní znovu vyhodnotit běh (např. ``runs/20261128_1145_dev_v1``) s novými PRAVIDLY,
OVĚŘOVÁNÍM CITACÍ nebo AGREGACÍ bez jediného volání LLM – za pár sekund a zdarma.
Změny PROMPTU se tím ověřit nedají (odpovědi modelu zůstávají stejné).

    python scripts/replay_fixtures.py --run runs/20261128_1145_dev_v1 --out runs/replay_dev_v1

Bere volání kroku ``extract`` od začátku běhu (čas z názvu složky ``YYYYMMDD_HHMM_…``)
do jeho konce (``versions.json`` → ``created``), jen pro případy z ``predictions.csv`` běhu.
Výstup ve formátu ``FakeLLMClient``: ``<out>/<případ>/extract_<run>.json``. Obsahuje
odpovědi modelu (citace z dokumentace) → ``runs/`` je v .gitignore, necommitovat.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="složka běhu, např. runs/20261128_1145_dev_v1")
    ap.add_argument("--out", required=True)
    ap.add_argument("--log", default=str(REPO / "runs" / "llm_logs" / "calls.jsonl"))
    ap.add_argument("--since", help="ISO čas začátku (výchozí: z názvu složky běhu)")
    args = ap.parse_args()

    run_dir = Path(args.run)
    m = re.match(r"(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})_", run_dir.name)
    since = args.since or (f"{m[1]}-{m[2]}-{m[3]}T{m[4]}:{m[5]}" if m else None)
    if not since:
        print("Nelze určit začátek běhu – zadej --since 2026-11-28T11:45", file=sys.stderr)
        return 2
    until = json.loads((run_dir / "versions.json").read_text(encoding="utf-8"))["created"]
    with (run_dir / "predictions.csv").open(encoding="utf-8", newline="") as fh:
        cases = {r["case_id"] for r in csv.DictReader(fh, delimiter=";")}

    calls: dict[tuple[str, int], dict[int, str]] = defaultdict(dict)
    for line in Path(args.log).open(encoding="utf-8"):
        rec = json.loads(line)
        ctx = rec.get("context") or {}
        if ctx.get("step") != "extract" or ctx.get("case_id") not in cases:
            continue
        if not (since <= rec["ts"] <= until) or rec.get("response") is None:
            continue
        calls[(ctx["case_id"], ctx["run"])][ctx.get("attempt", 1)] = rec["response"]

    out = Path(args.out)
    for (case_id, run), attempts in sorted(calls.items()):
        items = [{"raw": attempts[a]} for a in sorted(attempts)]
        data = {"_synthetic": False, "_replayed_from": str(run_dir), **({"attempts": items} if len(items) > 1 else items[0])}
        path = out / case_id / f"extract_{run}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    n_cases = len({c for c, _ in calls})
    print(f"{out}: {len(calls)} odpovědí pro {n_cases}/{len(cases)} případů (okno {since} – {until})")
    return 0 if n_cases == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
