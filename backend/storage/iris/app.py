from __future__ import annotations

import json

from ..memory.app import InMemoryAppRepository
from .connection import connect


class IrisAppRepository(InMemoryAppRepository):
    """Application data persisted in IRIS SQL (schema ``app``).

    Simplification (see DECISIONS.md): the same logic as the in-memory repository, the
    tables are stored as JSON documents in ``app.Store(Name, Json)``. The relational
    schema of project spec 8.3 can replace it later behind the same interface.
    """

    def __init__(self, conn=None):
        self.conn = conn or connect()
        cur = self.conn.cursor()
        try:
            cur.execute("CREATE TABLE app.Store (Name VARCHAR(64) PRIMARY KEY, Json LONGVARCHAR)")
        except Exception:
            pass
        super().__init__(None)
        cur.execute("SELECT Name, Json FROM app.Store")
        for name, data in cur.fetchall():
            self.t[name] = json.loads(data)

    def _flush(self) -> None:
        cur = self.conn.cursor()
        for name, table in self.t.items():
            cur.execute("DELETE FROM app.Store WHERE Name = ?", [name])
            cur.execute("INSERT INTO app.Store (Name, Json) VALUES (?, ?)", [name, json.dumps(table, ensure_ascii=False)])
