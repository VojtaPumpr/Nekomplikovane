"""FastAPI application (``uvicorn app.main:app``)."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router
from .container import Container


def create_app(container: Container | None = None) -> FastAPI:
    logging.basicConfig(level=logging.INFO)
    app = FastAPI(
        title="Komplikace mezi řádky – API",
        version="0.1.0",
        description="Pooperační komplikace (Clavien–Dindo) z hospitalizační dokumentace. Odpovědi filtrované podle role.",
    )
    app.state.container = container or Container()
    app.add_middleware(
        CORSMiddleware, allow_origins=app.state.container.settings.cors_origins, allow_methods=["*"], allow_headers=["*"]
    )
    app.include_router(router)

    @app.get("/api/health", tags=["meta"])
    def health():
        return {"status": "ok", "storage": app.state.container.settings.storage_backend}

    return app



