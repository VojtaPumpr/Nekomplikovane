"""Pick a well-spread sample of demo cases to analyse with the real model.

Only the **train** split is used (the test split stays clean for evaluation). Every
Clavien-Dindo grade is represented; severe grades are over-sampled so the demo has
something to show. Within a grade the cases are chosen greedily so that departments,
operators and operation years stay as even as possible. Deterministic (``--seed``).

    python scripts/select_demo_sample.py            # -> dataset_demo/vyber_analyzy.csv
    python scripts/select_demo_sample.py --size 100 --out dataset_demo/vyber_analyzy.csv
"""

from __future__ import annotations

import argparse
import csv
import random
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GRADES = ["0", "I", "II", "IIIa", "IIIb", "IVa", "IVb", "V"]
# share of the sample per grade (normalised); severe grades over-sampled vs. the data
WEIGHTS = {"0": 30, "I": 16, "II": 15, "IIIa": 12, "IIIb": 10, "IVa": 9, "IVb": 7, "V": 1}


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def quotas(size: int, available: dict[str, int]) -> dict[str, int]:
    """Grade quotas summing to ``size``: at least 1 per grade, capped by availability."""
    total = sum(WEIGHTS.values())
    q = {g: min(available.get(g, 0), max(1, round(size * WEIGHTS[g] / total))) for g in GRADES}
    # fix rounding / caps: add to (or take from) the most common grades first
    order = sorted(GRADES, key=lambda g: -available.get(g, 0))
    while sum(q.values()) != size:
        step = 1 if sum(q.values()) < size else -1
        for g in order:
            if step > 0 and q[g] < available.get(g, 0) or step < 0 and q[g] > 1:
                q[g] += step
                break
        else:
            break
    return q


def select(size: int, seed: int) -> list[dict]:
    labels = {r["pseudonym"]: r for r in read_csv(REPO / "dataset" / "labels.csv")}
    splits = {r["pseudonym"]: r["split"] for r in read_csv(REPO / "dataset" / "splits.csv")}
    ident = {r["case_id"]: r for r in read_csv(REPO / "dataset_demo" / "identities.csv")}

    pool: dict[str, list[dict]] = {g: [] for g in GRADES}
    for cid, lab in labels.items():
        if splits.get(cid) != "train" or cid not in ident:
            continue
        i = ident[cid]
        pool.setdefault(lab["grade"], []).append({
            "case_id": cid,
            "grade": lab["grade"],
            "oddeleni": i["oddeleni"],
            "operater": i["operater"],
            "rok": i["datum_operace"][:4],
            "pacient": f"{i['prijmeni']} {i['jmeno']}",
            "zemrel": "ano" if i.get("den_umrti") else "",
        })

    rng = random.Random(seed)
    q = quotas(size, {g: len(v) for g, v in pool.items()})
    seen: Counter = Counter()
    chosen: list[dict] = []
    # rarest grades first, so their few cases set the spread the others balance against
    for g in sorted(GRADES, key=lambda g: len(pool[g])):
        cands = sorted(pool[g], key=lambda r: r["case_id"])
        rng.shuffle(cands)
        for _ in range(q[g]):
            best = min(cands, key=lambda r: (seen["d", r["oddeleni"]] + seen["o", r["operater"]] + seen["y", r["rok"]]))
            cands.remove(best)
            chosen.append(best)
            seen["d", best["oddeleni"]] += 1
            seen["o", best["operater"]] += 1
            seen["y", best["rok"]] += 1
    return sorted(chosen, key=lambda r: (GRADES.index(r["grade"]), r["case_id"]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, default=100)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out", type=Path, default=REPO / "dataset_demo" / "vyber_analyzy.csv")
    args = ap.parse_args()

    rows = select(args.size, args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), delimiter=";")
        w.writeheader()
        w.writerows(rows)

    print(f"{len(rows)} případů -> {args.out.relative_to(REPO) if args.out.is_relative_to(REPO) else args.out}")
    for key, label in (("grade", "stupeň"), ("oddeleni", "oddělení"), ("rok", "rok")):
        c = Counter(r[key] for r in rows)
        items = [(g, c[g]) for g in GRADES if g in c] if key == "grade" else sorted(c.items())
        print(f"  {label}: " + ", ".join(f"{k} {v}" for k, v in items))
    ops = Counter(r["operater"] for r in rows)
    print(f"  operatérů: {len(ops)} (případů na operatéra {min(ops.values())}–{max(ops.values())})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
