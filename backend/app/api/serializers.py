"""ORM-to-Pydantic serialization helpers."""
from __future__ import annotations

import json

from app.models.entities import DuplicateGroup, ProcessingJob, Sticker, StickerPack
from app.schemas.schemas import (
    CategoryBrief,
    DuplicateGroupItemResponse,
    DuplicateGroupResponse,
    JobResponse,
    PackBrief,
    PackItemResponse,
    PackResponse,
    StickerResponse,
    TagBrief,
)


def sticker_to_response(s: Sticker) -> StickerResponse:
    emotions: list[str] = []
    if s.emotions_json:
        try:
            emotions = json.loads(s.emotions_json)
        except Exception:
            emotions = []

    categories = [
        CategoryBrief(
            id=link.category.id,
            name=link.category.name,
            slug=link.category.slug,
            group_name=link.category.group_name,
            icon=link.category.icon,
            color=link.category.color,
            source=link.source,
            confidence=link.confidence,
            reason=link.reason,
        )
        for link in s.category_links
        if link.category
    ]
    tags = [
        TagBrief(id=link.tag.id, name=link.tag.name, color=link.tag.color)
        for link in s.tag_links
        if link.tag
    ]
    packs = [
        PackBrief(id=pi.pack.id, name=pi.pack.name, is_animated=pi.pack.is_animated)
        for pi in s.pack_items
        if pi.pack
    ]

    return StickerResponse(
        id=s.id,
        original_name=s.original_name,
        custom_name=s.custom_name,
        format=s.format,
        file_size=s.file_size,
        width=s.width,
        height=s.height,
        is_animated=s.is_animated,
        duration_ms=s.duration_ms,
        frame_count=s.frame_count,
        imported_at=s.imported_at,
        original_created_at=s.original_created_at,
        ocr_text=s.ocr_text,
        ocr_text_normalized=s.ocr_text_normalized,
        ai_description=s.ai_description,
        emotions=emotions,
        ai_confidence=s.ai_confidence,
        processing_status=s.processing_status,
        review_status=s.review_status,
        is_favorite=s.is_favorite,
        is_deleted=s.is_deleted,
        sha256=s.sha256,
        phash=s.phash,
        thumbnail_url=f"/api/stickers/{s.id}/thumbnail",
        preview_url=f"/api/stickers/{s.id}/preview",
        original_url=f"/api/stickers/{s.id}/original",
        categories=categories,
        tags=tags,
        packs=packs,
    )


def pack_to_response(pack: StickerPack) -> PackResponse:
    errors: list[str] = []
    if pack.validation_errors_json:
        try:
            errors = json.loads(pack.validation_errors_json)
        except Exception:
            errors = []

    items = [
        PackItemResponse(
            sticker_id=pi.sticker_id,
            position=pi.position,
            emojis=pi.emojis,
            thumbnail_url=f"/api/stickers/{pi.sticker_id}/thumbnail",
            is_animated=pi.sticker.is_animated,
            format=pi.sticker.format,
            file_size=pi.sticker.file_size,
            width=pi.sticker.width,
            height=pi.sticker.height,
        )
        for pi in sorted(pack.items, key=lambda x: x.position)
        if pi.sticker and not pi.sticker.is_deleted
    ]

    return PackResponse(
        id=pack.id,
        name=pack.name,
        author=pack.author,
        description=pack.description,
        tray_icon_url=f"/api/packs/{pack.id}/tray" if items else None,
        is_animated=pack.is_animated,
        validation_status=pack.validation_status,
        validation_errors=errors,
        version=pack.version,
        item_count=len(items),
        created_at=pack.created_at,
        updated_at=pack.updated_at,
        items=items,
    )


def job_to_response(job: ProcessingJob) -> JobResponse:
    errors: list[str] = []
    if job.errors_json:
        try:
            errors = json.loads(job.errors_json)
        except Exception:
            errors = []
    return JobResponse(
        id=job.id,
        job_type=job.job_type,
        status=job.status,
        total_items=job.total_items,
        processed_items=job.processed_items,
        error_count=job.error_count,
        errors=errors,
        started_at=job.started_at,
        completed_at=job.completed_at,
        created_at=job.created_at,
    )


def dup_group_to_response(grp: DuplicateGroup) -> DuplicateGroupResponse:
    return DuplicateGroupResponse(
        id=grp.id,
        match_type=grp.match_type,
        similarity_score=grp.similarity_score,
        status=grp.status,
        items=[
            DuplicateGroupItemResponse(
                sticker=sticker_to_response(it.sticker),
                similarity_score=it.similarity_score,
                is_primary=it.is_primary,
            )
            for it in grp.items
            if it.sticker and not it.sticker.is_deleted
        ],
    )
