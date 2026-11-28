from __future__ import annotations

import json

from ..memory.app import InMemoryAppRepository
from .connection import DB_LOCK, connect


class IrisAppRepository(InMemoryAppRepository):
    """Application data persisted in IRIS SQL (schema ``app``).

    Simplification (see DECISIONS.md): the same logic as the in-memory repository, the
    tables are stored as JSON documents in ``app.Store(Name, Json)``. The relational
    schema of project spec 8.3 can replace it later behind the same interface.

    Each process keeps its own copy loaded at start, so a flush writes only the tables
    this process changed – a batch script (analyses → ``results``/``jobs``) and the running
    backend (reviews, notes) then do not overwrite each other's tables. The backend sees
    rows written by another process after a restart.
    """

    def __init__(self, conn=None):
        self.conn = conn or connect()
        super().__init__(None)
        with DB_LOCK:
            cur = self.conn.cursor()
            try:
                cur.execute("CREATE TABLE app.Store (Name VARCHAR(64) PRIMARY KEY, Json LONGVARCHAR)")
            except Exception:
                pass
            cur.execute("SELECT Name, Json FROM app.Store")
            self._saved: dict[str, str] = {}
            for name, data in cur.fetchall():
                self.t[name] = json.loads(data)
                self._saved[name] = json.dumps(self.t[name], ensure_ascii=False)

    def _flush(self) -> None:
        with DB_LOCK:
            self._flush_unlocked()

    def _flush_unlocked(self) -> None:
        cur = self.conn.cursor()
        for name, table in self.t.items():
            data = json.dumps(table, ensure_ascii=False)
            if self._saved.get(name) == data:
                continue  # unchanged here – keep what is in IRIS (possibly newer, from another process)
            cur.execute("DELETE FROM app.Store WHERE Name = ?", [name])
            cur.execute("INSERT INTO app.Store (Name, Json) VALUES (?, ?)", [name, data])
            self._saved[name] = data
