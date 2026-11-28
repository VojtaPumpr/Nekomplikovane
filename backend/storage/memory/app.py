from __future__ import annotations

import copy
import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _locked(fn):
    def wrapper(self, *a, **kw):
        with self._lock:
            return fn(self, *a, **kw)

    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    return wrapper


class InMemoryAppRepository:
    """Application tables kept in dicts; optional JSON persistence (``data/store/app.json``)."""

    TABLES = ("users", "favorites", "jobs", "results", "imports", "reviews", "extra")

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self._lock = threading.RLock()
        self.t: dict[str, Any] = {name: {} for name in self.TABLES}
        if self.path and self.path.exists():
            self.t.update(json.loads(self.path.read_text(encoding="utf-8")))

    def _flush(self) -> None:
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.t, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)

    # users
    @_locked
    def add_user(self, user: dict) -> dict:
        with self._lock:
            user = {"id": user.get("id") or f"u-{uuid.uuid4().hex[:8]}", **user}
            self.t["users"][user["id"]] = user
            self._flush()
            return copy.deepcopy(user)

    @_locked
    def get_user(self, user_id: str) -> dict | None:
        return copy.deepcopy(self.t["users"].get(user_id))

    @_locked
    def get_user_by_login(self, login: str) -> dict | None:
        return next((copy.deepcopy(u) for u in self.t["users"].values() if u["login"] == login), None)

    @_locked
    def list_users(self) -> list[dict]:
        return copy.deepcopy(list(self.t["users"].values()))

    # favorites
    @_locked
    def add_favorite(self, user_id: str, patient_id: str) -> None:
        with self._lock:
            favs = self.t["favorites"].setdefault(user_id, {})
            favs.setdefault(patient_id, now_iso())
            self._flush()

    @_locked
    def remove_favorite(self, user_id: str, patient_id: str) -> None:
        with self._lock:
            self.t["favorites"].get(user_id, {}).pop(patient_id, None)
            self._flush()

    @_locked
    def list_favorites(self, user_id: str) -> list[str]:
        favs = self.t["favorites"].get(user_id, {})
        return [pid for pid, _ in sorted(favs.items(), key=lambda kv: kv[1])]

    # jobs
    @_locked
    def save_job(self, job: dict) -> dict:
        with self._lock:
            self.t["jobs"][job["id"]] = copy.deepcopy(job)
            self._flush()
            return copy.deepcopy(job)

    @_locked
    def get_job(self, job_id: str) -> dict | None:
        return copy.deepcopy(self.t["jobs"].get(job_id))

    @_locked
    def list_jobs(self, encounter_id: str | None = None) -> list[dict]:
        jobs = [j for j in self.t["jobs"].values() if encounter_id is None or j["encounter_id"] == encounter_id]
        return copy.deepcopy(sorted(jobs, key=lambda j: j.get("created_at", "")))

    # results (versioned per encounter, never overwritten)
    @_locked
    def save_result(self, encounter_id: str, result: dict) -> int:
        with self._lock:
            versions = self.t["results"].setdefault(encounter_id, [])
            versions.append(copy.deepcopy(result))
            self._flush()
            return len(versions)

    @_locked
    def latest_result(self, encounter_id: str) -> dict | None:
        versions = self.t["results"].get(encounter_id) or []
        return copy.deepcopy(versions[-1]) if versions else None

    @_locked
    def list_results(self, encounter_id: str) -> list[dict]:
        return copy.deepcopy(self.t["results"].get(encounter_id) or [])

    @_locked
    def encounter_of_analysis(self, analysis_id: str) -> str | None:
        for eid, versions in self.t["results"].items():
            if any(v.get("analysis_id") == analysis_id for v in versions):
                return eid
        return None

    # imports
    @_locked
    def save_import(self, record: dict) -> dict:
        with self._lock:
            self.t["imports"][record["id"]] = copy.deepcopy(record)
            self._flush()
            return copy.deepcopy(record)

    @_locked
    def get_import(self, import_id: str) -> dict | None:
        return copy.deepcopy(self.t["imports"].get(import_id))

    # review actions
    @_locked
    def add_review_action(self, action: dict) -> dict:
        with self._lock:
            action = {"id": action.get("id") or f"ra-{uuid.uuid4().hex[:10]}", "created_at": now_iso(), **action}
            self.t["reviews"][action["id"]] = action
            self._flush()
            return copy.deepcopy(action)

    @_locked
    def list_review_actions(self, complication_id: str | None = None, encounter_id: str | None = None) -> list[dict]:
        out = [
            a
            for a in self.t["reviews"].values()
            if (complication_id is None or a["complication_id"] == complication_id)
            and (encounter_id is None or a.get("encounter_id") == encounter_id)
        ]
        return copy.deepcopy(sorted(out, key=lambda a: a["created_at"]))

    # visit notes (versioned; latest wins for the UI)
    @_locked
    def save_visit_note(self, encounter_id: str, date: str, text: str, user_id: str) -> dict:
        with self._lock:
            notes = self.t["extra"].setdefault("visit_notes", {}).setdefault(encounter_id, {}).setdefault(date, [])
            record = {"text": text, "at": now_iso(), "by": user_id}
            notes.append(record)
            self._flush()
            return copy.deepcopy(record)

    @_locked
    def latest_visit_note(self, encounter_id: str, date: str) -> dict | None:
        notes = self.t["extra"].get("visit_notes", {}).get(encounter_id, {}).get(date) or []
        return copy.deepcopy(notes[-1]) if notes else None

    @_locked
    def extra(self, kind: str) -> dict[str, Any]:
        return self.t["extra"].setdefault(kind, {})
