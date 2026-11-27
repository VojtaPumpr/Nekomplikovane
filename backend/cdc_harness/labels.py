"""Labels loader (isolated: FN Brno labels may come in another format) and splits."""

from __future__ import annotations

import csv
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from .models import PATIENT_GRADES

_NUMERIC = {"0": "none", "1": "I", "2": "II", "3": "IIIa", "4": "IIIb", "5": "IVa", "6": "IVb", "7": "V"}
_ALIASES = {
    "none": "none", "0": "none", "bez": "none", "bezkomplikaci": "none",
    "i": "I", "1": "I", "ii": "II", "2": "II",
    "iiia": "IIIa", "3a": "IIIa", "iiib": "IIIb", "3b": "IIIb",
    "iva": "IVa", "4a": "IVa", "ivb": "IVb", "4b": "IVb", "v": "V", "5": "V",
}


def normalize_grade(value: str | None, none_value: str = "0") -> str | None:
    """Normalize grade notations ("3a", "IIIA", "0", "none" …) to I…V / none; None if unknown."""
    if value is None:
        return None
    v = value.strip()
    if v == none_value:
        return "none"
    key = re.sub(r"[\s\-_.]", "", v).lower()
    key = key.replace("komplikací", "komplikaci")
    return _ALIASES.get(key)


@dataclass(slots=True)
class Label:
    case_id: str
    grade: str
    raw: str | None
    split: str | None = None


@dataclass(slots=True)
class LabelSet:
    labels: dict[str, Label]
    problems: list[str]

    def by_split(self, split: str | None) -> list[Label]:
        if split in (None, "all"):
            return list(self.labels.values())
        return [lab for lab in self.labels.values() if lab.split == split]


def load_labels(cfg: dict, base_path=None) -> LabelSet:
    lc = cfg["labels"]
    path = Path(base_path(lc["path"])) if base_path else Path(lc["path"])
    problems: list[str] = []
    labels: dict[str, Label] = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh, delimiter=lc.get("delimiter", ";")):
            cid = (row.get(lc["id_column"]) or "").strip()
            grade = normalize_grade(row.get(lc["grade_column"]), str(lc.get("none_value", "0")))
            if grade is None and row.get("dindo_clavien") is not None:
                grade = _NUMERIC.get(row["dindo_clavien"].strip())
            if not cid:
                problems.append(f"řádek bez ID: {row}")
                continue
            if grade is None:
                problems.append(f"{cid}: neznámá hodnota stupně {row.get(lc['grade_column'])!r}")
                continue
            if cid in labels:
                problems.append(f"{cid}: duplicitní label")
            labels[cid] = Label(cid, grade, row.get(lc.get("raw_column", "")))
    splits_path = Path(base_path(lc["splits_path"])) if base_path else Path(lc["splits_path"])
    if splits_path.exists():
        with splits_path.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh, delimiter=";"):
                lab = labels.get(row["pseudonym"])
                if lab is None:
                    problems.append(f"{row['pseudonym']}: split bez labelu")
                else:
                    lab.split = row["split"]
    return LabelSet(labels, problems)


def make_splits(labels: dict[str, Label], train: float, seed: int) -> dict[str, str]:
    """Deterministic stratified split by grade; every class with >= 2 cases is in both splits."""
    rng = random.Random(seed)
    by_grade: dict[str, list[str]] = defaultdict(list)
    for lab in labels.values():
        by_grade[lab.grade].append(lab.case_id)
    out: dict[str, str] = {}
    for grade in sorted(by_grade):
        ids = sorted(by_grade[grade])
        rng.shuffle(ids)
        n_train = round(len(ids) * train)
        if len(ids) >= 2:
            n_train = min(max(n_train, 1), len(ids) - 1)
        for i, cid in enumerate(ids):
            out[cid] = "train" if i < n_train else "test"
    return dict(sorted(out.items()))


def write_splits(splits: dict[str, str], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write("pseudonym;split\n")
        for cid, split in splits.items():
            fh.write(f"{cid};{split}\n")


def stats(label_set: LabelSet) -> dict[str, Counter]:
    out: dict[str, Counter] = defaultdict(Counter)
    for lab in label_set.labels.values():
        out[lab.split or "unassigned"][lab.grade] += 1
        out["all"][lab.grade] += 1
    return out


def format_stats(st: dict[str, Counter]) -> str:
    splits = [s for s in ("train", "test", "unassigned", "all") if s in st]
    lines = ["| stupeň | " + " | ".join(splits) + " |", "|---|" + "---|" * len(splits)]
    for g in PATIENT_GRADES:
        cells = []
        for s in splits:
            total = sum(st[s].values()) or 1
            cells.append(f"{st[s][g]} ({100 * st[s][g] / total:.1f} %)")
        lines.append(f"| {g} | " + " | ".join(cells) + " |")
    lines.append("| celkem | " + " | ".join(str(sum(st[s].values())) for s in splits) + " |")
    for s in splits:
        if st[s]:
            g, n = st[s].most_common(1)[0]
            lines.append(f"- {s}: triviální baseline (vždy „{g}“) = accuracy {n / sum(st[s].values()):.3f}")
    return "\n".join(lines)
