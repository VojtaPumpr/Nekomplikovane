"""IRIS check (project spec 10): write + read a test Patient over FHIR REST and create
and query a table with a VECTOR column. Prints the result for documentation/PROGRESS.md.

    STORAGE_BACKEND=iris python scripts/iris_check.py
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "backend"), str(REPO / "src")]

from storage.iris.connection import connect  # noqa: E402
from storage.iris.fhir import IrisFhirRepository  # noqa: E402


def main() -> int:
    ok = True
    fhir = IrisFhirRepository.from_env()
    try:
        fhir.put({"resourceType": "Patient", "id": "iris-check", "gender": "unknown", "name": [{"text": "IRIS check (test)"}]})
        p = fhir.get("Patient", "iris-check")
        print("FHIR REST write/read:", "OK" if p and p["id"] == "iris-check" else "FAILED")
        ok &= bool(p)
    except Exception as exc:
        print("FHIR REST: FAILED", exc)
        ok = False
    try:
        conn = connect()
        cur = conn.cursor()
        try:
            cur.execute("CREATE TABLE cdc.IrisCheck (Id INT, Emb VECTOR(DOUBLE, 3))")
        except Exception:
            cur.execute("DELETE FROM cdc.IrisCheck")
        cur.execute("INSERT INTO cdc.IrisCheck (Id, Emb) VALUES (1, TO_VECTOR('1,0,0', DOUBLE))")
        cur.execute("INSERT INTO cdc.IrisCheck (Id, Emb) VALUES (2, TO_VECTOR('0,1,0', DOUBLE))")
        cur.execute("SELECT TOP 1 Id FROM cdc.IrisCheck ORDER BY VECTOR_COSINE(Emb, TO_VECTOR('0.9,0.1,0', DOUBLE)) DESC")
        top = cur.fetchone()[0]
        print("SQL VECTOR + VECTOR_COSINE:", "OK" if top == 1 else f"FAILED (top={top})")
        ok &= top == 1
    except Exception as exc:
        print("SQL VECTOR: FAILED", exc)
        ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
