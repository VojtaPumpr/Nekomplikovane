"""In-process job queue (asyncio-free: ThreadPoolExecutor, max parallelism from config)."""

from __future__ import annotations

import logging
import shutil
import traceback
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from cdc_harness.case import PSEUDONYM_SYSTEM, parse_xml
from cdc_harness.fhir_out import annotate_procedure, result_to_fhir
from cdc_harness.pipeline import analyze_case
from storage.memory.app import now_iso

log = logging.getLogger(__name__)


class JobQueue:
    def __init__(self, container, workers: int = 2):
        self.c = container
        self._pool = ThreadPoolExecutor(max_workers=max(1, workers), thread_name_prefix="analysis")
        self.futures: dict[str, Future] = {}

    # ---- analysis
    def submit_analysis(self, encounter_id: str, mode: str | None = None) -> dict:
        job = {"id": f"job-{uuid.uuid4().hex[:10]}", "encounter_id": encounter_id, "status": "queued",
               "created_at": now_iso(), "started_at": None, "finished_at": None, "error": None, "result_ref": None}
        self.c.app.save_job(job)
        self.futures[job["id"]] = self._pool.submit(self._run_analysis, job, mode or self.c.settings.analysis_mode)
        return job

    def _run_analysis(self, job: dict, mode: str) -> None:
        job.update(status="running", started_at=now_iso())
        self.c.app.save_job(job)
        try:
            eid = job["encounter_id"]
            case = self.c.clinical.case(eid)
            if case is None:
                raise RuntimeError("Hospitalizace nenalezena.")
            client = self.c.llm_client()
            result = analyze_case(case, self.c.cfg, client, retriever=self.c.retriever(), mode=mode)
            self.store_result(eid, result)
            job.update(status="done", finished_at=now_iso(), result_ref=result.analysis_id)
        except Exception as exc:
            log.exception("analysis failed")
            job.update(status="failed", finished_at=now_iso(), error=f"{type(exc).__name__}: {exc}"[:500])
            if not isinstance(exc, RuntimeError):
                log.debug(traceback.format_exc())
        self.c.app.save_job(job)

    def store_result(self, eid: str, result) -> None:
        self.c.app.save_result(eid, result.model_dump(mode="json"))
        case = self.c.clinical.case(eid)
        try:
            self.c.fhir.put_bundle(result_to_fhir(result, case.procedure_id if case else None))
            if case and case.procedure_id:
                proc = self.c.fhir.get(*case.procedure_id.split("/", 1))
                if proc:
                    self.c.fhir.put(annotate_procedure(proc, result))
        except Exception:  # FHIR mirror must not lose the result
            log.exception("writing result to FHIR failed")

    # ---- import
    def submit_import(self, filename: str, data: bytes) -> dict:
        iid = f"imp-{uuid.uuid4().hex[:10]}"
        # imports/<import id>/<original file name>: the parser takes the case pseudonym
        # from the file name, so the name is kept
        target_dir = self.c.settings.data_dir / "imports" / iid
        target_dir.mkdir(parents=True, exist_ok=True)
        safe = Path(filename).name.replace(" ", "_")
        path = target_dir / safe
        path.write_bytes(data)  # original is kept and never modified
        rec = {"id": iid, "filename": safe, "status": "queued", "error": None, "created_at": now_iso(),
               "encounter_ids": [], "job_ids": [], "path": str(path)}
        self.c.app.save_import(rec)
        self.futures[iid] = self._pool.submit(self._run_import, rec)
        return rec

    def _run_import(self, rec: dict) -> None:
        rec.update(status="running")
        self.c.app.save_import(rec)
        try:
            bundle = parse_xml(rec["path"])
            resources = [e["resource"] for e in bundle["entry"]]
            patient = next(r for r in resources if r["resourceType"] == "Patient")
            cid = next((i["value"] for i in patient.get("identifier", []) if i.get("system") == PSEUDONYM_SYSTEM), None)
            for r in resources:
                if r["resourceType"] == "Encounter" and cid:
                    r.setdefault("identifier", []).append({"system": PSEUDONYM_SYSTEM, "value": cid})
            self.c.fhir.put_bundle(bundle)
            encs = [r["id"] for r in resources if r["resourceType"] == "Encounter"]
            for eid in encs:
                self.c.clinical.invalidate(eid)
            jobs = [self.submit_analysis(eid)["id"] for eid in encs]
            rec.update(status="done", encounter_ids=encs, job_ids=jobs)
        except Exception as exc:
            rec.update(status="failed", error=f"{type(exc).__name__}: {exc}"[:500])
        self.c.app.save_import(rec)

    def wait(self, timeout: float = 60) -> None:
        """Wait for all submitted work (tests, seed)."""
        for f in list(self.futures.values()):
            f.result(timeout=timeout)
        # imports may have queued analyses
        for f in list(self.futures.values()):
            f.result(timeout=timeout)


def copy_tree(src: Path, dst: Path) -> None:
    shutil.copytree(src, dst, dirs_exist_ok=True)
