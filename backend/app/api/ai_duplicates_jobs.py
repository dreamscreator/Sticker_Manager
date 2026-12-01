"""AI analysis, duplicate detection, and background jobs REST API."""
from __future__ import annotations

import json
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.providers import get_ai_status
from app.api.serializers import dup_group_to_response, job_to_response
from app.core.database import get_db
from app.models.entities import DuplicateGroup, ProcessingJob, Sticker
from app.schemas.schemas import DuplicateGroupResponse, DuplicateMergeRequest, JobResponse
from app.services.duplicate_service import detect_visual_duplicates, merge_duplicate_group

router = APIRouter(tags=["ai-duplicates-jobs"])


class StickerIdsRequest(BaseModel):
    sticker_ids: list[str] | None = None


@router.get("/api/ai/status")
def ai_status():
    return asdict(get_ai_status())


def _enqueue_ai_job(db: Session, job_type: str, sticker_ids: list[str] | None) -> JobResponse:
    if sticker_ids is None:
        sticker_ids = [
            row[0] for row in db.query(Sticker.id).filter(Sticker.is_deleted.is_(False)).all()
        ]
    job = ProcessingJob(
        job_type=job_type,
        status="pending",
        total_items=len(sticker_ids),
        processed_items=0,
        payload_json=json.dumps({"sticker_ids": sticker_ids}),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job_to_response(job)


@router.post("/api/ai/classify", response_model=JobResponse)
def enqueue_classify(req: StickerIdsRequest, db: Session = Depends(get_db)):
    return _enqueue_ai_job(db, "ai_analyze", req.sticker_ids)


@router.post("/api/ai/ocr", response_model=JobResponse)
def enqueue_ocr(req: StickerIdsRequest, db: Session = Depends(get_db)):
    return _enqueue_ai_job(db, "ai_analyze", req.sticker_ids)


@router.post("/api/ai/embeddings", response_model=JobResponse)
def enqueue_embeddings(req: StickerIdsRequest, db: Session = Depends(get_db)):
    return _enqueue_ai_job(db, "ai_analyze", req.sticker_ids)


@router.post("/api/ai/reprocess-all", response_model=JobResponse)
def reprocess_all(db: Session = Depends(get_db)):
    return _enqueue_ai_job(db, "reprocess", None)


@router.get("/api/duplicates", response_model=list[DuplicateGroupResponse])
def list_duplicates(status_filter: str = "open", db: Session = Depends(get_db)):
    groups = (
        db.query(DuplicateGroup)
        .filter(DuplicateGroup.status == status_filter)
        .order_by(DuplicateGroup.similarity_score.desc())
        .all()
    )
    return [dup_group_to_response(g) for g in groups if len(g.items) > 1]


@router.post("/api/duplicates/scan", response_model=list[DuplicateGroupResponse])
def scan_duplicates(db: Session = Depends(get_db)):
    groups = detect_visual_duplicates(db)
    return [dup_group_to_response(g) for g in groups]


@router.post("/api/duplicates/merge")
def merge_duplicates(req: DuplicateMergeRequest, db: Session = Depends(get_db)):
    try:
        merge_duplicate_group(db, req.group_id, req.keep_sticker_id, req.delete_sticker_ids)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return {"merged": True}


@router.post("/api/duplicates/{group_id}/ignore")
def ignore_duplicate_group(group_id: str, db: Session = Depends(get_db)):
    grp = db.query(DuplicateGroup).filter(DuplicateGroup.id == group_id).first()
    if not grp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")
    grp.status = "ignored"
    db.commit()
    return {"ignored": True}


@router.get("/api/jobs", response_model=list[JobResponse])
def list_jobs(db: Session = Depends(get_db)):
    jobs = db.query(ProcessingJob).order_by(ProcessingJob.created_at.desc()).limit(50).all()
    return [job_to_response(j) for j in jobs]


@router.post("/api/jobs/{job_id}/cancel", response_model=JobResponse)
def cancel_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if job.status in ("pending", "running"):
        job.status = "cancelled"
        db.commit()
        db.refresh(job)
    return job_to_response(job)


@router.post("/api/jobs/{job_id}/retry", response_model=JobResponse)
def retry_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    job.status = "pending"
    job.processed_items = 0
    job.error_count = 0
    job.errors_json = "[]"
    db.commit()
    db.refresh(job)
    return job_to_response(job)
