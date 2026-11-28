"""Write the pseudonyms of one split (``dataset/splits.csv``) to a file, one per line.

    python scripts/cases_for_split.py --split test --out out/test_cases.txt
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--splits", default=str(REPO / "dataset" / "splits.csv"))
    ap.add_argument("--split", default="test")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    with Path(args.splits).open(encoding="utf-8-sig", newline="") as handle:
        cases = [
            row["pseudonym"].strip()
            for row in csv.DictReader(handle, delimiter=";")
            if (row.get("split") or "").strip() == args.split
        ]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(cases) + ("\n" if cases else ""), encoding="utf-8")
    print(f"{args.split}: {len(cases)} případů -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
