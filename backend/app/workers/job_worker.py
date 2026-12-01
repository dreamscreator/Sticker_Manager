"""Persistent background job worker with WebSocket progress broadcasting."""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from fastapi import WebSocket

from app.ai.engine import get_ai_engine
from app.core.database import SessionLocal
from app.models.entities import (
    Category,
    ClassificationFeedback,
    ProcessingJob,
    Sticker,
    StickerCategory,
    StickerEmbedding,
    StickerTag,
    Tag,
)
from app.repositories.fts_repo import sync_sticker_fts
from app.services.duplicate_service import detect_visual_duplicates


class JobBroadcaster:
    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._connections.discard(ws)

    async def broadcast(self, message: dict) -> None:
        dead: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections.discard(ws)


broadcaster = JobBroadcaster()


class BackgroundJobRunner:
    def __init__(self) -> None:
        self._running = False
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        if not self._running:
            self._running = True
            self._recover_interrupted_jobs()
            self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    def _recover_interrupted_jobs(self) -> None:
        with SessionLocal() as db:
            interrupted = db.query(ProcessingJob).filter(ProcessingJob.status == "running").all()
            for job in interrupted:
                job.status = "pending"
            if interrupted:
                db.commit()

    async def _loop(self) -> None:
        while self._running:
            job_id = await asyncio.to_thread(self._fetch_next_pending_job_id)
            if job_id:
                await self._execute_job(job_id)
            else:
                await asyncio.sleep(1.0)

    def _fetch_next_pending_job_id(self) -> str | None:
        with SessionLocal() as db:
            job = (
                db.query(ProcessingJob)
                .filter(ProcessingJob.status == "pending")
                .order_by(ProcessingJob.created_at.asc())
                .first()
            )
            return job.id if job else None

    async def _execute_job(self, job_id: str) -> None:
        await asyncio.to_thread(self._process_job_sync, job_id)
        with SessionLocal() as db:
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if job:
                await broadcaster.broadcast(
                    {
                        "type": "job_update",
                        "job_id": job.id,
                        "job_type": job.job_type,
                        "status": job.status,
                        "processed_items": job.processed_items,
                        "total_items": job.total_items,
                        "error_count": job.error_count,
                    }
                )

    def _process_job_sync(self, job_id: str) -> None:
        engine = get_ai_engine()
        with SessionLocal() as db:
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if not job or job.status != "pending":
                return

            job.status = "running"
            job.started_at = datetime.now(timezone.utc)
            db.commit()

            payload = json.loads(job.payload_json or "{}")
            errors: list[str] = []

            try:
                if job.job_type in ("ai_analyze", "reprocess"):
                    sticker_ids: list[str] = payload.get("sticker_ids", [])
                    cats = db.query(Category).all()
                    cat_by_slug = {c.slug: c for c in cats}
                    avail_cats = [(c.slug, c.name) for c in cats]

                    # Gather user feedback examples for k-NN improvement
                    fb_rows = db.query(ClassificationFeedback).filter(ClassificationFeedback.action.in_(["accepted", "added"])).limit(300).all()
                    fb_examples: list[tuple[str, np.ndarray]] = []
                    cat_by_id = {c.id: c.slug for c in cats}
                    for fb in fb_rows:
                        emb_row = db.query(StickerEmbedding).filter(StickerEmbedding.sticker_id == fb.sticker_id).first()
                        if emb_row and fb.category_id in cat_by_id:
                            vec = np.frombuffer(emb_row.vector_blob, dtype=np.float32)
                            fb_examples.append((cat_by_id[fb.category_id], vec))

                    for sid in sticker_ids:
                        db.refresh(job)
                        if job.status == "cancelled":
                            break
                        sticker = db.query(Sticker).filter(Sticker.id == sid).first()
                        if not sticker or sticker.is_deleted:
                            job.processed_items += 1
                            continue
                        try:
                            raw = Path(sticker.file_path).read_bytes()
                            res = engine.analyze_sticker(
                                raw,
                                sticker.original_name,
                                sticker.is_animated,
                                avail_cats,
                                feedback_examples=fb_examples,
                            )
                            sticker.ocr_text = res.ocr_text or sticker.ocr_text
                            sticker.ocr_text_normalized = res.ocr_text_normalized or sticker.ocr_text_normalized
                            sticker.ai_description = res.description
                            sticker.emotions_json = json.dumps(res.emotions)
                            sticker.ai_confidence = res.suggestions[0].confidence if res.suggestions else 0.0
                            sticker.processing_status = "completed"

                            # Upsert embedding
                            emb_bytes = res.embedding.astype(np.float32).tobytes()
                            if sticker.embedding_rel:
                                sticker.embedding_rel.vector_blob = emb_bytes
                                sticker.embedding_rel.model_name = res.embedding_model
                                sticker.embedding_rel.dimension = len(res.embedding)
                            else:
                                db.add(
                                    StickerEmbedding(
                                        sticker_id=sticker.id,
                                        model_name=res.embedding_model,
                                        dimension=len(res.embedding),
                                        vector_blob=emb_bytes,
                                    )
                                )

                            # Apply category suggestions
                            existing_cids = {l.category_id for l in sticker.category_links}
                            for sug in res.suggestions:
                                cat = cat_by_slug.get(sug.category_slug)
                                if cat and cat.id not in existing_cids:
                                    db.add(
                                        StickerCategory(
                                            sticker_id=sticker.id,
                                            category_id=cat.id,
                                            source="ai_accepted" if sug.accepted else "ai_suggested",
                                            confidence=sug.confidence,
                                            reason=sug.reason,
                                        )
                                    )
                                    existing_cids.add(cat.id)

                            # Apply tags
                            existing_tids = {l.tag_id for l in sticker.tag_links}
                            for tname in res.tags:
                                tag = db.query(Tag).filter(Tag.name == tname).first()
                                if not tag:
                                    tag = Tag(name=tname)
                                    db.add(tag)
                                    db.flush()
                                if tag.id not in existing_tids:
                                    db.add(StickerTag(sticker_id=sticker.id, tag_id=tag.id))
                                    existing_tids.add(tag.id)

                            db.flush()
                            sync_sticker_fts(db, sticker)
                        except Exception as exc:
                            job.error_count += 1
                            errors.append(f"{sid}: {exc}")
                        job.processed_items += 1
                        if job.processed_items % 5 == 0:
                            db.commit()

                elif job.job_type == "duplicate_scan":
                    detect_visual_duplicates(db)
                    job.processed_items = job.total_items

                if job.status != "cancelled":
                    job.status = "completed"
            except Exception as exc:
                job.status = "failed"
                job.error_count += 1
                errors.append(str(exc))

            job.errors_json = json.dumps(errors)
            job.completed_at = datetime.now(timezone.utc)
            db.commit()


job_runner = BackgroundJobRunner()
