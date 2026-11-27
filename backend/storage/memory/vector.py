from __future__ import annotations

import json
import math
from pathlib import Path

from ..interfaces import FewShotRecord


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


class InMemoryVectorIndex:
    """Brute-force cosine index; optionally persisted to a JSON file."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self._records: dict[str, FewShotRecord] = {}
        if self.path and self.path.exists():
            for rec in json.loads(self.path.read_text(encoding="utf-8")):
                self._records[rec["case_id"]] = FewShotRecord(**rec)

    def _save(self) -> None:
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            data = [
                {k: getattr(r, k) for k in ("case_id", "split", "grade", "excerpt", "rationale", "embedding")}
                for r in self._records.values()
            ]
            self.path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def upsert(self, record: FewShotRecord) -> None:
        self._records[record.case_id] = record
        self._save()

    def upsert_many(self, records: list[FewShotRecord]) -> None:
        for r in records:
            self._records[r.case_id] = r
        self._save()

    def query(self, vector, k=1, grade=None, exclude=None):
        exclude = exclude or set()
        scored = []
        for r in self._records.values():
            if r.case_id in exclude or (grade is not None and r.grade != grade):
                continue
            scored.append((cosine(vector, r.embedding), r))
        scored.sort(key=lambda x: (-x[0], x[1].case_id))
        out = []
        for score, r in scored[:k]:
            out.append(FewShotRecord(r.case_id, r.split, r.grade, r.excerpt, r.rationale, r.embedding, score))
        return out

    def count(self) -> int:
        return len(self._records)

    def clear(self) -> None:
        self._records.clear()
        self._save()
