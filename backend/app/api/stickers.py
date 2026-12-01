"""Stickers REST API: listing, import, search, bulk actions, editing, file serving."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, Response
from sqlalchemy import asc, desc, text
from sqlalchemy.orm import Session

from app.ai.engine import get_ai_engine
from app.api.serializers import sticker_to_response
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import compute_sha256
from app.models.entities import (
    Category,
    ClassificationFeedback,
    DuplicateGroupItem,
    Sticker,
    StickerCategory,
    StickerEmbedding,
    StickerMetadata,
    StickerPackItem,
    StickerTag,
    Tag,
)
from app.repositories.fts_repo import delete_sticker_fts, sync_sticker_fts
from app.schemas.schemas import (
    BulkDeleteRequest,
    BulkUpdateRequest,
    EditStickerRequest,
    ImportResponse,
    LocalFolderImportRequest,
    SearchRequest,
    StickerListResponse,
    StickerResponse,
    StickerUpdate,
)
from app.services.import_service import import_local_folder, import_uploaded_batch
from app.utils.image_utils import (
    apply_sticker_edits,
    generate_thumbnail_and_preview,
    inspect_image,
    optimize_for_whatsapp,
)
from app.utils.text_utils import normalize_text

router = APIRouter(prefix="/api/stickers", tags=["stickers"])


@router.get("", response_model=StickerListResponse)
def list_stickers(
    page: int = Query(1, ge=1),
    page_size: int = Query(60, ge=1, le=200),
    category_id: str | None = None,
    tag: str | None = None,
    format: str | None = None,
    is_animated: bool | None = None,
    is_favorite: bool | None = None,
    review_status: str | None = None,
    unclassified: bool = False,
    has_ocr_text: bool = False,
    has_duplicates: bool = False,
    pack_id: str | None = None,
    include_deleted: bool = False,
    only_deleted: bool = False,
    sort_by: str = "imported_at",
    sort_dir: str = "desc",
    db: Session = Depends(get_db),
):
    q = db.query(Sticker)
    if only_deleted:
        q = q.filter(Sticker.is_deleted.is_(True))
    elif not include_deleted:
        q = q.filter(Sticker.is_deleted.is_(False))

    if category_id:
        q = q.join(StickerCategory, StickerCategory.sticker_id == Sticker.id).filter(
            StickerCategory.category_id == category_id
        )
    if tag:
        q = q.join(StickerTag, StickerTag.sticker_id == Sticker.id).join(Tag, Tag.id == StickerTag.tag_id).filter(
            Tag.name == tag
        )
    if pack_id:
        q = q.join(StickerPackItem, StickerPackItem.sticker_id == Sticker.id).filter(
            StickerPackItem.pack_id == pack_id
        )
    if format:
        q = q.filter(Sticker.format == format.lower())
    if is_animated is not None:
        q = q.filter(Sticker.is_animated.is_(is_animated))
    if is_favorite is not None:
        q = q.filter(Sticker.is_favorite.is_(is_favorite))
    if review_status:
        q = q.filter(Sticker.review_status == review_status)
    if unclassified:
        q = q.filter(~Sticker.category_links.any())
    if has_ocr_text:
        q = q.filter(Sticker.ocr_text.isnot(None), Sticker.ocr_text != "")
    if has_duplicates:
        q = q.join(DuplicateGroupItem, DuplicateGroupItem.sticker_id == Sticker.id)

    total = q.count()
    if category_id and sort_by == "category_order":
        q = q.order_by(StickerCategory.position.asc(), StickerCategory.created_at.asc())
    else:
        sort_col = getattr(Sticker, sort_by, Sticker.imported_at)
        order_fn = asc if sort_dir.lower() == "asc" else desc
        q = q.order_by(order_fn(sort_col))
    items = (
        q.offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return StickerListResponse(
        items=[sticker_to_response(s) for s in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/import", response_model=ImportResponse)
async def import_stickers(
    request: Request,
    db: Session = Depends(get_db),
):
    settings = get_settings()
    max_files = settings.MAX_IMPORT_FILES
    async with request.form(max_files=max_files, max_fields=max_files) as form:
        uploaded = form.getlist("files")
        if not uploaded:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No files provided in 'files' form field.",
            )
        if len(uploaded) > max_files:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Maximum {max_files} files allowed per import.",
            )
        batch: list[tuple[str, bytes]] = []
        for f in uploaded:
            if hasattr(f, "read"):
                content = await f.read()
                batch.append((getattr(f, "filename", None) or "sticker.webp", content))
    return import_uploaded_batch(db, batch, source_type="files")


@router.post("/import-folder", response_model=ImportResponse)
def import_folder(req: LocalFolderImportRequest, db: Session = Depends(get_db)):
    try:
        return import_local_folder(db, req.folder_path, recursive=req.recursive)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/search", response_model=StickerListResponse)
def search_stickers(req: SearchRequest, db: Session = Depends(get_db)):
    """Hybrid FTS5 + semantic embedding search."""
    q = db.query(Sticker)
    if not req.include_deleted:
        q = q.filter(Sticker.is_deleted.is_(False))
    if req.category_id:
        q = q.join(StickerCategory, StickerCategory.sticker_id == Sticker.id).filter(
            StickerCategory.category_id == req.category_id
        )
    if req.tag:
        q = q.join(StickerTag, StickerTag.sticker_id == Sticker.id).join(Tag, Tag.id == StickerTag.tag_id).filter(
            Tag.name == req.tag
        )
    if req.pack_id:
        q = q.join(StickerPackItem, StickerPackItem.sticker_id == Sticker.id).filter(
            StickerPackItem.pack_id == req.pack_id
        )
    if req.format:
        q = q.filter(Sticker.format == req.format.lower())
    if req.is_animated is not None:
        q = q.filter(Sticker.is_animated.is_(req.is_animated))
    if req.is_favorite is not None:
        q = q.filter(Sticker.is_favorite.is_(req.is_favorite))
    if req.review_status:
        q = q.filter(Sticker.review_status == req.review_status)

    query_str = req.query.strip()
    if not query_str:
        total = q.count()
        sort_col = getattr(Sticker, req.sort_by, Sticker.imported_at)
        order_fn = asc if req.sort_dir.lower() == "asc" else desc
        rows = q.order_by(order_fn(sort_col)).offset((req.page - 1) * req.page_size).limit(req.page_size).all()
        return StickerListResponse(
            items=[sticker_to_response(s) for s in rows],
            total=total,
            page=req.page,
            page_size=req.page_size,
        )

    # 1. FTS5 lexical match
    norm_q = normalize_text(query_str)
    fts_terms = " OR ".join(f'"{t}"*' for t in norm_q.split() if t)
    fts_scores: dict[str, float] = {}
    if fts_terms:
        try:
            rows = db.execute(
                text(
                    "SELECT sticker_id, bm25(stickers_fts) AS rank FROM stickers_fts WHERE stickers_fts MATCH :m LIMIT 500"
                ),
                {"m": fts_terms},
            ).fetchall()
            for idx, r in enumerate(rows):
                fts_scores[r[0]] = max(0.2, 1.0 - idx * 0.01)
        except Exception:
            pass

    # 2. Semantic embedding cosine similarity
    sem_scores: dict[str, float] = {}
    if req.use_semantic:
        engine = get_ai_engine()
        qvec, _ = engine.compute_text_embedding(query_str)
        emb_rows = db.query(StickerEmbedding.sticker_id, StickerEmbedding.vector_blob).all()
        for sid, blob in emb_rows:
            vec = np.frombuffer(blob, dtype=np.float32)
            if vec.shape == qvec.shape:
                sim = float(np.dot(qvec, vec))
                if sim > 0.08:
                    sem_scores[sid] = sim

    candidates = q.all()
    scored: list[tuple[float, Sticker]] = []
    w_sem = req.semantic_weight
    w_fts = 1.0 - w_sem

    for st in candidates:
        f_sc = fts_scores.get(st.id, 0.0)
        s_sc = sem_scores.get(st.id, 0.0)
        # Direct substring fallback
        hay = normalize_text(
            f"{st.original_name} {st.custom_name or ''} {st.ocr_text or ''} {st.ai_description or ''}"
        )
        if norm_q and norm_q in hay:
            f_sc = max(f_sc, 0.95)
        total_score = w_fts * f_sc + w_sem * s_sc
        if total_score > 0.05:
            scored.append((total_score, st))

    scored.sort(key=lambda x: x[0], reverse=True)
    total = len(scored)
    start = (req.page - 1) * req.page_size
    page_items = [st for _, st in scored[start : start + req.page_size]]

    return StickerListResponse(
        items=[sticker_to_response(s) for s in page_items],
        total=total,
        page=req.page,
        page_size=req.page_size,
    )


@router.post("/bulk-update")
def bulk_update_stickers(req: BulkUpdateRequest, db: Session = Depends(get_db)):
    stickers = db.query(Sticker).filter(Sticker.id.in_(req.sticker_ids)).all()
    for st in stickers:
        if req.is_favorite is not None:
            st.is_favorite = req.is_favorite
        if req.review_status is not None:
            st.review_status = req.review_status

        if req.add_category_ids:
            existing = {l.category_id for l in st.category_links}
            for cid in req.add_category_ids:
                if cid not in existing:
                    db.add(StickerCategory(sticker_id=st.id, category_id=cid, source="manual", confidence=1.0))
                    db.add(ClassificationFeedback(sticker_id=st.id, category_id=cid, action="added"))

        if req.remove_category_ids:
            db.query(StickerCategory).filter(
                StickerCategory.sticker_id == st.id,
                StickerCategory.category_id.in_(req.remove_category_ids),
            ).delete(synchronize_session=False)

        if req.add_tags:
            existing_tags = {l.tag.name for l in st.tag_links if l.tag}
            for tname in req.add_tags:
                clean = tname.strip().lower()
                if not clean or clean in existing_tags:
                    continue
                tag = db.query(Tag).filter(Tag.name == clean).first()
                if not tag:
                    tag = Tag(name=clean)
                    db.add(tag)
                    db.flush()
                db.add(StickerTag(sticker_id=st.id, tag_id=tag.id))

        if req.remove_tags:
            tag_ids = [t.id for t in db.query(Tag).filter(Tag.name.in_(req.remove_tags)).all()]
            if tag_ids:
                db.query(StickerTag).filter(
                    StickerTag.sticker_id == st.id,
                    StickerTag.tag_id.in_(tag_ids),
                ).delete(synchronize_session=False)

        db.flush()
        sync_sticker_fts(db, st)

    db.commit()
    return {"updated": len(stickers)}


@router.post("/bulk-delete")
def bulk_delete_stickers(req: BulkDeleteRequest, db: Session = Depends(get_db)):
    stickers = db.query(Sticker).filter(Sticker.id.in_(req.sticker_ids)).all()
    now = datetime.now(timezone.utc)
    for st in stickers:
        if req.permanent:
            for p_str in (st.file_path, st.thumbnail_path, st.preview_path):
                if p_str and Path(p_str).exists():
                    Path(p_str).unlink(missing_ok=True)
            delete_sticker_fts(db, st.id)
            db.delete(st)
        else:
            st.is_deleted = True
            st.deleted_at = now
    db.commit()
    return {"deleted": len(stickers), "permanent": req.permanent}


@router.get("/{sticker_id}", response_model=StickerResponse)
def get_sticker(sticker_id: str, db: Session = Depends(get_db)):
    st = db.query(Sticker).filter(Sticker.id == sticker_id).first()
    if not st:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sticker not found")
    return sticker_to_response(st)


@router.patch("/{sticker_id}", response_model=StickerResponse)
def update_sticker(sticker_id: str, req: StickerUpdate, db: Session = Depends(get_db)):
    st = db.query(Sticker).filter(Sticker.id == sticker_id).first()
    if not st:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sticker not found")

    if req.custom_name is not None:
        st.custom_name = req.custom_name
    if req.is_favorite is not None:
        st.is_favorite = req.is_favorite
    if req.ocr_text is not None:
        st.ocr_text = req.ocr_text
        st.ocr_text_normalized = normalize_text(req.ocr_text)
    if req.ai_description is not None:
        st.ai_description = req.ai_description
    if req.review_status is not None:
        st.review_status = req.review_status

    if req.category_ids is not None:
        old_cids = {l.category_id for l in st.category_links}
        new_cids = set(req.category_ids)
        for added in new_cids - old_cids:
            db.add(StickerCategory(sticker_id=st.id, category_id=added, source="manual", confidence=1.0))
            db.add(ClassificationFeedback(sticker_id=st.id, category_id=added, action="added"))
        for removed in old_cids - new_cids:
            db.query(StickerCategory).filter(
                StickerCategory.sticker_id == st.id, StickerCategory.category_id == removed
            ).delete()
            db.add(ClassificationFeedback(sticker_id=st.id, category_id=removed, action="rejected"))

    if req.tag_names is not None:
        db.query(StickerTag).filter(StickerTag.sticker_id == st.id).delete()
        for tname in req.tag_names:
            clean = tname.strip().lower()
            if not clean:
                continue
            tag = db.query(Tag).filter(Tag.name == clean).first()
            if not tag:
                tag = Tag(name=clean)
                db.add(tag)
                db.flush()
            db.add(StickerTag(sticker_id=st.id, tag_id=tag.id))

    db.flush()
    sync_sticker_fts(db, st)
    db.commit()
    db.refresh(st)
    return sticker_to_response(st)


@router.post("/{sticker_id}/restore", response_model=StickerResponse)
def restore_sticker(sticker_id: str, db: Session = Depends(get_db)):
    st = db.query(Sticker).filter(Sticker.id == sticker_id).first()
    if not st:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sticker not found")
    st.is_deleted = False
    st.deleted_at = None
    db.commit()
    db.refresh(st)
    return sticker_to_response(st)


@router.delete("/{sticker_id}")
def delete_sticker(sticker_id: str, permanent: bool = False, db: Session = Depends(get_db)):
    st = db.query(Sticker).filter(Sticker.id == sticker_id).first()
    if not st:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sticker not found")
    if permanent:
        for p_str in (st.file_path, st.thumbnail_path, st.preview_path):
            if p_str and Path(p_str).exists():
                Path(p_str).unlink(missing_ok=True)
        delete_sticker_fts(db, st.id)
        db.delete(st)
    else:
        st.is_deleted = True
        st.deleted_at = datetime.now(timezone.utc)
    db.commit()
    return {"deleted": True, "permanent": permanent}


@router.post("/{sticker_id}/edit", response_model=StickerResponse)
def edit_sticker(sticker_id: str, req: EditStickerRequest, db: Session = Depends(get_db)):
    """Non-destructive sticker editor: creates a new edited sticker preserving original."""
    settings = get_settings()
    st = db.query(Sticker).filter(Sticker.id == sticker_id).first()
    if not st:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sticker not found")

    raw = Path(st.file_path).read_bytes()
    crop_box = None
    if req.crop_w and req.crop_h and req.crop_x is not None and req.crop_y is not None:
        crop_box = (req.crop_x, req.crop_y, req.crop_w, req.crop_h)

    edited_bytes, is_anim = apply_sticker_edits(
        raw,
        crop_box=crop_box,
        rotate_deg=req.rotate_deg,
        flip_horizontal=req.flip_horizontal,
        flip_vertical=req.flip_vertical,
        brightness=req.brightness,
        contrast=req.contrast,
        border_width=req.border_width,
        border_color=req.border_color,
        text_overlay=req.text_overlay,
        text_color=req.text_color,
        text_outline_color=req.text_outline_color,
        text_size=req.text_size,
        text_position=req.text_position,
    )

    sha256 = compute_sha256(edited_bytes)
    existing = db.query(Sticker).filter(Sticker.sha256 == sha256).first()
    if existing:
        return sticker_to_response(existing)

    info = inspect_image(edited_bytes, "webp")
    new_st = Sticker(
        original_name=req.new_name or f"edited_{st.original_name}",
        custom_name=req.new_name or (f"{st.custom_name} (editado)" if st.custom_name else None),
        file_path="",
        sha256=sha256,
        phash=info.phash,
        dhash=info.dhash,
        ahash=info.ahash,
        format="webp",
        file_size=len(edited_bytes),
        width=info.width,
        height=info.height,
        is_animated=is_anim,
        duration_ms=info.duration_ms,
        frame_count=info.frame_count,
        processing_status="completed",
        review_status="reviewed",
    )
    db.add(new_st)
    db.flush()

    orig_path = settings.originals_dir / f"{new_st.id}.webp"
    orig_path.write_bytes(edited_bytes)
    new_st.file_path = str(orig_path)
    thumb_path, prev_path = generate_thumbnail_and_preview(
        edited_bytes, new_st.id, settings.thumbnails_dir, settings.previews_dir, is_anim
    )
    new_st.thumbnail_path = thumb_path
    new_st.preview_path = prev_path

    db.add(StickerMetadata(sticker_id=new_st.id, has_transparency=info.has_transparency, color_mode=info.color_mode))
    db.flush()
    sync_sticker_fts(db, new_st)
    db.commit()
    db.refresh(new_st)
    return sticker_to_response(new_st)


@router.get("/{sticker_id}/thumbnail")
def get_thumbnail(sticker_id: str, db: Session = Depends(get_db)):
    st = db.query(Sticker).filter(Sticker.id == sticker_id).first()
    if not st or not st.thumbnail_path or not Path(st.thumbnail_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Thumbnail not found")
    return FileResponse(st.thumbnail_path, media_type="image/webp", headers={"Cache-Control": "public, max-age=86400"})


@router.get("/{sticker_id}/preview")
def get_preview(sticker_id: str, db: Session = Depends(get_db)):
    st = db.query(Sticker).filter(Sticker.id == sticker_id).first()
    if not st or not st.preview_path or not Path(st.preview_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Preview not found")
    return FileResponse(st.preview_path, media_type="image/webp", headers={"Cache-Control": "public, max-age=86400"})


@router.get("/{sticker_id}/original")
def get_original(sticker_id: str, db: Session = Depends(get_db)):
    st = db.query(Sticker).filter(Sticker.id == sticker_id).first()
    if not st or not st.file_path or not Path(st.file_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original file not found")
    return FileResponse(st.file_path, filename=st.original_name)


@router.get("/{sticker_id}/optimized")
def get_optimized(sticker_id: str, db: Session = Depends(get_db)):
    st = db.query(Sticker).filter(Sticker.id == sticker_id).first()
    if not st or not st.file_path or not Path(st.file_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original file not found")
    raw = Path(st.file_path).read_bytes()
    opt_bytes, _ = optimize_for_whatsapp(raw, is_animated=st.is_animated)
    return Response(
        content=opt_bytes,
        media_type="image/webp",
        headers={"Content-Disposition": f'attachment; filename="{Path(st.original_name).stem}_whatsapp.webp"'},
    )
