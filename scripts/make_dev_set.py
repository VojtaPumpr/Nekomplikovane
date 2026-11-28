"""Dev sada pro ladění: pevný výběr případů z TRAIN splitu (test zůstává held-out).

Výběr je stratifikovaný podle stupně a záměrně nadvzorkuje vzácné stupně (III–IV), aby
se na nich dalo ladit; V (1 případ v trainu) zůstává jen pro few-shot. Deterministické
(seed 42) – stejné vstupy dávají vždy stejnou sadu.

    python scripts/make_dev_set.py            # zapíše eval/dev_cases.txt (pokud neexistuje)
    python scripts/make_dev_set.py --force    # přepíše
"""

from __future__ import annotations

import argparse
import csv
import random
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
NUMERIC = {"0": "none", "1": "I", "2": "II", "3": "IIIa", "4": "IIIb", "5": "IVa", "6": "IVb", "7": "V"}
# počet dev případů na stupeň (celkem 50)
QUOTA = {"none": 20, "I": 8, "II": 7, "IIIa": 5, "IIIb": 5, "IVa": 3, "IVb": 2, "V": 0}


def norm(g: str) -> str:
    g = (g or "").strip()
    return NUMERIC.get(g, g)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(REPO / "eval" / "dev_cases.txt"))
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    out = Path(args.out)
    if out.exists() and not args.force:
        print(f"{out} už existuje (dev sada se nemá měnit). Přepsat: --force")
        return 0

    with (REPO / "dataset" / "splits.csv").open(encoding="utf-8", newline="") as fh:
        split = {r["pseudonym"]: r["split"] for r in csv.DictReader(fh, delimiter=";")}
    with (REPO / "dataset" / "labels.csv").open(encoding="utf-8-sig", newline="") as fh:
        grade = {r["pseudonym"]: norm(r["grade"]) for r in csv.DictReader(fh, delimiter=";")}

    by_grade: dict[str, list[str]] = {}
    for cid, g in sorted(grade.items()):
        if split.get(cid) == "train":
            by_grade.setdefault(g, []).append(cid)

    rng = random.Random(args.seed)
    chosen: list[tuple[str, str]] = []
    for g, k in QUOTA.items():
        pool = by_grade.get(g, [])
        if k > len(pool) - 1 and k:  # aspoň 1 případ stupně nechat mimo dev (few-shot)
            k = max(0, len(pool) - 1)
        chosen += [(cid, g) for cid in sorted(rng.sample(pool, k))]

    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Dev sada pro ladění (z train splitu; test se při ladění NESPOUŠTÍ).",
        f"# Generováno scripts/make_dev_set.py, seed {args.seed}. Neměnit – výsledky by přestaly být srovnatelné.",
        "# Vzácné stupně jsou nadvzorkované: rozložení NEodpovídá testu, srovnávejte hlavně macro-F1.",
    ] + [f"{cid}  # {g}" for cid, g in chosen]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    dist = Counter(g for _, g in chosen)
    print(f"{out}: {len(chosen)} případů – " + ", ".join(f"{g} {dist[g]}" for g in QUOTA if dist[g]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
