"""WhatsApp sticker packs and export REST API."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.serializers import pack_to_response
from app.core.database import get_db
from app.models.entities import Sticker, StickerPack, StickerPackItem
from app.schemas.schemas import (
    PackAutoSplitRequest,
    PackCreate,
    PackResponse,
    PackUpdate,
    PackValidationResponse,
)
from app.services.pack_service import (
    auto_split_category_into_packs,
    export_metadata_csv,
    export_metadata_json,
    export_pack_zip,
    validate_pack,
)
from app.utils.image_utils import generate_tray_icon

router = APIRouter(tags=["packs"])


@router.get("/api/packs", response_model=list[PackResponse])
def list_packs(db: Session = Depends(get_db)):
    packs = db.query(StickerPack).order_by(StickerPack.updated_at.desc()).all()
    return [pack_to_response(p) for p in packs]


@router.post("/api/packs", response_model=PackResponse, status_code=status.HTTP_201_CREATED)
def create_pack(req: PackCreate, db: Session = Depends(get_db)):
    pack = StickerPack(
        name=req.name,
        author=req.author,
        description=req.description,
        is_animated=req.is_animated,
    )
    db.add(pack)
    db.flush()

    for pos, sid in enumerate(req.sticker_ids):
        st = db.query(Sticker).filter(Sticker.id == sid, Sticker.is_deleted.is_(False)).first()
        if st:
            db.add(StickerPackItem(pack_id=pack.id, sticker_id=st.id, position=pos, emojis="😀"))

    db.flush()
    validate_pack(db, pack)
    db.refresh(pack)
    return pack_to_response(pack)


@router.get("/api/packs/{pack_id}", response_model=PackResponse)
def get_pack(pack_id: str, db: Session = Depends(get_db)):
    pack = db.query(StickerPack).filter(StickerPack.id == pack_id).first()
    if not pack:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pack not found")
    return pack_to_response(pack)


@router.patch("/api/packs/{pack_id}", response_model=PackResponse)
def update_pack(pack_id: str, req: PackUpdate, db: Session = Depends(get_db)):
    pack = db.query(StickerPack).filter(StickerPack.id == pack_id).first()
    if not pack:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pack not found")

    if req.name is not None:
        pack.name = req.name
    if req.author is not None:
        pack.author = req.author
    if req.description is not None:
        pack.description = req.description
    if req.sticker_ids is not None:
        db.query(StickerPackItem).filter(StickerPackItem.pack_id == pack.id).delete()
        for pos, sid in enumerate(req.sticker_ids):
            st = db.query(Sticker).filter(Sticker.id == sid, Sticker.is_deleted.is_(False)).first()
            if st:
                db.add(StickerPackItem(pack_id=pack.id, sticker_id=st.id, position=pos, emojis="😀"))
        pack.version += 1

    db.flush()
    validate_pack(db, pack)
    db.refresh(pack)
    return pack_to_response(pack)


@router.delete("/api/packs/{pack_id}")
def delete_pack(pack_id: str, db: Session = Depends(get_db)):
    pack = db.query(StickerPack).filter(StickerPack.id == pack_id).first()
    if not pack:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pack not found")
    # Deleting a pack never deletes original stickers
    db.delete(pack)
    db.commit()
    return {"deleted": True}


class PackStickersRequest(BaseModel):
    sticker_ids: list[str]


@router.delete("/api/packs/{pack_id}/stickers/{sticker_id}", response_model=PackResponse)
def remove_sticker_from_pack(pack_id: str, sticker_id: str, db: Session = Depends(get_db)):
    pack = db.query(StickerPack).filter(StickerPack.id == pack_id).first()
    if not pack:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pack not found")
    deleted = (
        db.query(StickerPackItem)
        .filter(StickerPackItem.pack_id == pack.id, StickerPackItem.sticker_id == sticker_id)
        .delete(synchronize_session=False)
    )
    if deleted:
        remaining = (
            db.query(StickerPackItem)
            .filter(StickerPackItem.pack_id == pack.id)
            .order_by(StickerPackItem.position.asc())
            .all()
        )
        for pos, item in enumerate(remaining):
            item.position = pos
        pack.version += 1
    db.flush()
    validate_pack(db, pack)
    db.refresh(pack)
    return pack_to_response(pack)


@router.post("/api/packs/{pack_id}/remove-stickers", response_model=PackResponse)
def remove_stickers_from_pack(pack_id: str, req: PackStickersRequest, db: Session = Depends(get_db)):
    pack = db.query(StickerPack).filter(StickerPack.id == pack_id).first()
    if not pack:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pack not found")
    if req.sticker_ids:
        deleted = (
            db.query(StickerPackItem)
            .filter(StickerPackItem.pack_id == pack.id, StickerPackItem.sticker_id.in_(req.sticker_ids))
            .delete(synchronize_session=False)
        )
        if deleted:
            remaining = (
                db.query(StickerPackItem)
                .filter(StickerPackItem.pack_id == pack.id)
                .order_by(StickerPackItem.position.asc())
                .all()
            )
            for pos, item in enumerate(remaining):
                item.position = pos
            pack.version += 1
    db.flush()
    validate_pack(db, pack)
    db.refresh(pack)
    return pack_to_response(pack)


@router.post("/api/packs/{pack_id}/validate", response_model=PackValidationResponse)
def validate_pack_endpoint(pack_id: str, db: Session = Depends(get_db)):
    pack = db.query(StickerPack).filter(StickerPack.id == pack_id).first()
    if not pack:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pack not found")
    return validate_pack(db, pack)


@router.post("/api/packs/{pack_id}/export")
def export_pack_endpoint(pack_id: str, db: Session = Depends(get_db)):
    try:
        out_path, _warnings = export_pack_zip(db, pack_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return FileResponse(out_path, media_type="application/zip", filename=out_path.name)


@router.get("/api/packs/{pack_id}/tray")
def get_pack_tray_icon(pack_id: str, db: Session = Depends(get_db)):
    pack = db.query(StickerPack).filter(StickerPack.id == pack_id).first()
    if not pack or not pack.items:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tray icon not available")
    first_item = sorted(pack.items, key=lambda x: x.position)[0]
    raw = Path(first_item.sticker.file_path).read_bytes()
    tray_png = generate_tray_icon(raw)
    return Response(content=tray_png, media_type="image/png")


@router.post("/api/packs/auto-split", response_model=list[PackResponse])
def auto_split_packs(req: PackAutoSplitRequest, db: Session = Depends(get_db)):
    try:
        packs = auto_split_category_into_packs(
            db,
            req.category_id,
            pack_prefix=req.pack_prefix,
            author=req.author,
            is_animated=req.is_animated,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return [pack_to_response(p) for p in packs]


@router.get("/api/exports/json")
def download_json_export(db: Session = Depends(get_db)):
    out = export_metadata_json(db)
    return FileResponse(out, media_type="application/json", filename=out.name)


@router.get("/api/exports/csv")
def download_csv_export(db: Session = Depends(get_db)):
    out = export_metadata_csv(db)
    return FileResponse(out, media_type="text/csv", filename=out.name)
