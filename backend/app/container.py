"""Wiring of repositories and services (one instance per app)."""

from __future__ import annotations

import threading

import logging

from cdc_harness.config import load_config
from cdc_harness.llm_client import FakeLLMClient, LLMError, make_client
from storage.factory import make_app_repository, make_fhir_repository, make_vector_index

from .jobs.queue import JobQueue
from .services.clinical import ClinicalService
from .services.results import ResultsService
from .services.review import ReviewService
from .services.daily_record import DailyRecordService
from .services.stats import StatsService
from .settings import Settings

log = logging.getLogger(__name__)


class Container:
    def __init__(self, settings: Settings | None = None, fhir=None, app_repo=None, vector=None, cfg=None):
        self.settings = settings or Settings.from_env()
        self.cfg = cfg or load_config()
        self.fhir = fhir if fhir is not None else make_fhir_repository()
        self.app = app_repo if app_repo is not None else make_app_repository()
        self._vector = vector
        self._vector_lock = threading.Lock()  # lazily one IRIS connection per process
        self._embedder = None  # loaded once (e5-large ~2 GB), shared by all analysis jobs
        self._embedder_lock = threading.Lock()
        self.clinical = ClinicalService(self.fhir)
        self.results = ResultsService(self.app, self.clinical, self.settings.undo_window_minutes)
        self.review = ReviewService(self.app, self.fhir, self.results)
        self.stats = StatsService(self.fhir, self.clinical, self.results)
        self.daily = DailyRecordService(self.fhir, self.clinical, self.app, self.results, self.stats)
        self.jobs = JobQueue(self, self.settings.analysis_workers)

    def llm_client(self):
        import os

        mode = self.settings.llm_mode
        if mode == "fake" or (mode == "auto" and not os.environ.get(self.cfg.section("llm").get("api_key_env", "LLM_API_KEY"))):
            return FakeLLMClient(self.settings.llm_fixtures, model="fixtures (bez LLM)")
        try:
            return make_client(self.cfg)
        except LLMError as exc:
            raise RuntimeError(str(exc)) from exc

    def retriever(self):
        if not self.cfg.section("few_shot").get("enabled"):
            return None
        try:
            if self._vector is None:
                with self._vector_lock:
                    if self._vector is None:
                        self._vector = make_vector_index()
            index = self._vector
            if index.count() == 0:
                return None
            from cdc_harness.fewshot.embedder import make_embedder
            from cdc_harness.fewshot.retrieval import FewShotRetriever

            with self._embedder_lock:
                if self._embedder is None:
                    self._embedder = make_embedder(self.cfg)
            return FewShotRetriever(index, self._embedder, self.cfg)
        except Exception as exc:  # e.g. few-shot index never built (make index-train) -> no table
            log.warning("few-shot retriever unavailable, continuing without few-shot (%s)", str(exc).splitlines()[0][:200])
            return None
