from __future__ import annotations

from ..interfaces import FewShotRecord
from .connection import DB_LOCK, connect

DDL = """CREATE TABLE cdc.FewShotCase (
  CaseId VARCHAR(64) PRIMARY KEY, Split VARCHAR(16), Grade VARCHAR(16),
  Excerpt VARCHAR(32000), Rationale VARCHAR(4000), Embedding VECTOR(DOUBLE, {dim}))"""


def _serialized(fn):
    def wrapper(*a, **kw):
        with DB_LOCK:
            return fn(*a, **kw)

    wrapper.__name__ = fn.__name__
    return wrapper


class IrisVectorIndex:
    """Few-shot index in IRIS SQL with ``VECTOR`` + ``VECTOR_COSINE`` (tech. spec 5.1)."""

    def __init__(self, conn, dim: int = 1024):
        self.conn = conn
        self.dim = dim
        self._ensure()

    @classmethod
    def from_env(cls, dim: int | None = None) -> "IrisVectorIndex":
        import os

        return cls(connect(), dim or int(os.environ.get("EMBEDDING_DIM", "1024")))

    @_serialized
    def _ensure(self) -> None:
        cur = self.conn.cursor()
        try:
            cur.execute(DDL.format(dim=self.dim))
        except Exception:
            pass  # table exists

    @staticmethod
    def _vec(v: list[float]) -> str:
        return ",".join(f"{x:.8f}" for x in v)

    @_serialized
    def upsert(self, record: FewShotRecord) -> None:
        cur = self.conn.cursor()
        cur.execute("DELETE FROM cdc.FewShotCase WHERE CaseId = ?", [record.case_id])
        cur.execute(
            "INSERT INTO cdc.FewShotCase (CaseId, Split, Grade, Excerpt, Rationale, Embedding) "
            "VALUES (?, ?, ?, ?, ?, TO_VECTOR(?, DOUBLE))",
            [record.case_id, record.split, record.grade, record.excerpt, record.rationale, self._vec(record.embedding)],
        )

    @_serialized
    def query(self, vector, k=1, grade=None, exclude=None):
        exclude = sorted(exclude or set())
        where = []
        params: list = [self._vec(vector)]
        if grade is not None:
            where.append("Grade = ?")
            params.append(grade)
        if exclude:
            where.append("CaseId NOT IN (" + ",".join("?" * len(exclude)) + ")")
            params += exclude
        sql = (
            f"SELECT TOP {int(k)} CaseId, Split, Grade, Excerpt, Rationale, "
            "VECTOR_COSINE(Embedding, TO_VECTOR(?, DOUBLE)) AS Score FROM cdc.FewShotCase"
            + (" WHERE " + " AND ".join(where) if where else "")
            + " ORDER BY Score DESC"
        )
        cur = self.conn.cursor()
        cur.execute(sql, params)
        return [FewShotRecord(r[0], r[1], r[2], r[3], r[4], [], float(r[5])) for r in cur.fetchall()]

    @_serialized
    def count(self) -> int:
        cur = self.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM cdc.FewShotCase")
        return int(cur.fetchone()[0])

    @_serialized
    def clear(self) -> None:
        self.conn.cursor().execute("DELETE FROM cdc.FewShotCase")
