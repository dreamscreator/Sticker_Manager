"""FastAPI application entrypoint for Sticker Manager."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    ai_duplicates_jobs,
    categories_tags,
    packs,
    settings_transfers_backups,
    stickers,
)
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine, init_fts5
from app.core.seed import seed_defaults
from app.workers.job_worker import broadcaster, job_runner


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.ensure_storage_dirs()
    Base.metadata.create_all(bind=engine)
    init_fts5(engine)
    with SessionLocal() as db:
        seed_defaults(db)
    job_runner.start()
    yield
    await job_runner.stop()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description="Local-first WhatsApp Sticker Manager API",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(stickers.router)
    app.include_router(categories_tags.router)
    app.include_router(packs.router)
    app.include_router(ai_duplicates_jobs.router)
    app.include_router(settings_transfers_backups.router)

    @app.get("/api/health")
    def health():
        return {"status": "ok", "app": settings.APP_NAME, "version": "1.0.0"}

    @app.websocket("/ws/jobs")
    async def ws_jobs(websocket: WebSocket):
        await broadcaster.connect(websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            broadcaster.disconnect(websocket)

    from pathlib import Path
    from fastapi.staticfiles import StaticFiles

    dist_dir = Path(__file__).resolve().parents[2] / "frontend" / "dist" / "sticker-manager" / "browser"
    if dist_dir.exists():
        app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="frontend")

    return app


app = create_app()
