"""Sticker import service: files, folders, ZIP archives (with ZIP Slip & bomb protection)."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    ALLOWED_EXTENSIONS,
    compute_sha256,
    detect_real_image_format,
    sanitize_filename,
    validate_zip_member_path,
)
from app.models.entities import ImportSession, ProcessingJob, Sticker, StickerMetadata
from app.repositories.fts_repo import sync_sticker_fts
from app.schemas.schemas import ImportResponse, ImportResultItem
from app.utils.image_utils import generate_thumbnail_and_preview, inspect_image


def import_bytes_item(
    db: Session,
    data: bytes,
    filename: str,
    import_session_id: str | None = None,
    source_path: str | None = None,
) -> ImportResultItem:
    """Validate, deduplicate by SHA-256, store original, generate thumbs, and register sticker."""
    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(data) > max_bytes:
        return ImportResultItem(
            filename=filename,
            status="error",
            error=f"File exceeds max upload size ({settings.MAX_UPLOAD_SIZE_MB} MB).",
        )

    real_fmt = detect_real_image_format(data)
    if not real_fmt:
        return ImportResultItem(
            filename=filename,
            status="error",
            error="Unsupported or invalid image format (magic bytes mismatch).",
        )

    sha256 = compute_sha256(data)
    existing = db.query(Sticker).filter(Sticker.sha256 == sha256).first()
    if existing:
        # Restore if it was in trash
        if existing.is_deleted:
            existing.is_deleted = False
            existing.deleted_at = None
            db.commit()
        return ImportResultItem(
            filename=filename,
            status="duplicate",
            sticker_id=existing.id,
        )

    try:
        info = inspect_image(data, real_fmt)
    except Exception as exc:
        return ImportResultItem(
            filename=filename,
            status="error",
            error=f"Malformed or oversized image: {exc}",
        )

    safe_name = sanitize_filename(filename)
    sticker = Sticker(
        original_name=safe_name,
        file_path="",
        sha256=sha256,
        phash=info.phash,
        dhash=info.dhash,
        ahash=info.ahash,
        format=info.format,
        file_size=len(data),
        width=info.width,
        height=info.height,
        is_animated=info.is_animated,
        duration_ms=info.duration_ms,
        frame_count=info.frame_count,
        processing_status="pending",
        review_status="pending",
        import_session_id=import_session_id,
    )
    db.add(sticker)
    db.flush()

    ext = f".{info.format}" if info.format != "jpeg" else ".jpg"
    orig_path = settings.originals_dir / f"{sticker.id}{ext}"
    orig_path.write_bytes(data)
    sticker.file_path = str(orig_path)

    thumb_path, prev_path = generate_thumbnail_and_preview(
        data,
        sticker.id,
        settings.thumbnails_dir,
        settings.previews_dir,
        info.is_animated,
    )
    sticker.thumbnail_path = thumb_path
    sticker.preview_path = prev_path

    meta = StickerMetadata(
        sticker_id=sticker.id,
        has_transparency=info.has_transparency,
        color_mode=info.color_mode,
        source_path=source_path,
    )
    db.add(meta)
    db.flush()
    sync_sticker_fts(db, sticker)

    return ImportResultItem(filename=filename, status="imported", sticker_id=sticker.id)


def import_uploaded_batch(
    db: Session,
    files: list[tuple[str, bytes]],
    source_type: str = "files",
) -> ImportResponse:
    """Import a batch of uploaded files (including ZIP archives)."""
    settings = get_settings()
    session = ImportSession(source_type=source_type, total_files=0, status="running")
    db.add(session)
    db.flush()

    results: list[ImportResultItem] = []
    imported_ids: list[str] = []

    for fname, raw in files:
        lower = fname.lower()
        if lower.endswith(".zip"):
            zip_results = _import_zip_bytes(db, raw, fname, session.id, settings.MAX_ZIP_EXTRACT_SIZE_MB)
            results.extend(zip_results)
            imported_ids.extend(r.sticker_id for r in zip_results if r.status == "imported" and r.sticker_id)
        else:
            res = import_bytes_item(db, raw, fname, import_session_id=session.id)
            results.append(res)
            if res.status == "imported" and res.sticker_id:
                imported_ids.append(res.sticker_id)

    session.total_files = len(results)
    session.imported_count = sum(1 for r in results if r.status == "imported")
    session.duplicate_count = sum(1 for r in results if r.status == "duplicate")
    session.error_count = sum(1 for r in results if r.status == "error")
    session.status = "completed"

    job_id: str | None = None
    if imported_ids:
        job = ProcessingJob(
            job_type="ai_analyze",
            status="pending",
            total_items=len(imported_ids),
            processed_items=0,
            payload_json=json.dumps({"sticker_ids": imported_ids}),
        )
        db.add(job)
        db.flush()
        job_id = job.id

    db.commit()

    return ImportResponse(
        session_id=session.id,
        total_files=session.total_files,
        imported_count=session.imported_count,
        duplicate_count=session.duplicate_count,
        error_count=session.error_count,
        job_id=job_id,
        items=results,
    )


def _import_zip_bytes(
    db: Session,
    zip_bytes: bytes,
    zip_name: str,
    session_id: str,
    max_extract_mb: int,
) -> list[ImportResultItem]:
    """Safely extract images from a ZIP file with ZIP Slip and decompression bomb guards."""
    results: list[ImportResultItem] = []
    max_extract_bytes = max_extract_mb * 1024 * 1024
    total_extracted = 0
    temp_base = Path("/tmp_zip_check")

    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes), "r")
    except zipfile.BadZipFile:
        return [ImportResultItem(filename=zip_name, status="error", error="Invalid ZIP archive.")]

    with zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            try:
                validate_zip_member_path(temp_base, info.filename)
            except ValueError as exc:
                results.append(ImportResultItem(filename=info.filename, status="error", error=str(exc)))
                continue

            ext = Path(info.filename).suffix.lower()
            if ext not in ALLOWED_EXTENSIONS:
                continue

            total_extracted += info.file_size
            if total_extracted > max_extract_bytes:
                results.append(
                    ImportResultItem(
                        filename=info.filename,
                        status="error",
                        error=f"ZIP extraction limit exceeded ({max_extract_mb} MB).",
                    )
                )
                break

            member_data = zf.read(info.filename)
            res = import_bytes_item(
                db,
                member_data,
                Path(info.filename).name,
                import_session_id=session_id,
                source_path=f"{zip_name}!/{info.filename}",
            )
            results.append(res)

    return results


def import_local_folder(db: Session, folder_path: str, recursive: bool = True) -> ImportResponse:
    """Import stickers from a local folder (e.g. copied WhatsApp Stickers folder)."""
    root = Path(folder_path).resolve()
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Folder not found: {folder_path}")

    session = ImportSession(source_type="folder", total_files=0, status="running")
    db.add(session)
    db.flush()

    pattern = "**/*" if recursive else "*"
    results: list[ImportResultItem] = []
    imported_ids: list[str] = []

    for path in root.glob(pattern):
        if not path.is_file():
            continue
        if path.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue
        raw = path.read_bytes()
        res = import_bytes_item(
            db,
            raw,
            path.name,
            import_session_id=session.id,
            source_path=str(path),
        )
        results.append(res)
        if res.status == "imported" and res.sticker_id:
            imported_ids.append(res.sticker_id)

    session.total_files = len(results)
    session.imported_count = sum(1 for r in results if r.status == "imported")
    session.duplicate_count = sum(1 for r in results if r.status == "duplicate")
    session.error_count = sum(1 for r in results if r.status == "error")
    session.status = "completed"

    job_id: str | None = None
    if imported_ids:
        job = ProcessingJob(
            job_type="ai_analyze",
            status="pending",
            total_items=len(imported_ids),
            processed_items=0,
            payload_json=json.dumps({"sticker_ids": imported_ids}),
        )
        db.add(job)
        db.flush()
        job_id = job.id

    db.commit()

    return ImportResponse(
        session_id=session.id,
        total_files=session.total_files,
        imported_count=session.imported_count,
        duplicate_count=session.duplicate_count,
        error_count=session.error_count,
        job_id=job_id,
        items=results,
    )
