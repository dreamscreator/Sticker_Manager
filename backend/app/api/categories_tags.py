"""Categories, tags, and smart collections REST API."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.seed import slugify
from app.models.entities import Category, SmartCollection, Sticker, StickerCategory, StickerTag, Tag
from app.schemas.schemas import (
    CategoryCreate,
    CategoryMergeRequest,
    CategoryResponse,
    CategoryUpdate,
    SmartCollectionCreate,
    TagCreate,
    TagResponse,
)

router = APIRouter(tags=["categories-tags"])


@router.get("/api/categories", response_model=list[CategoryResponse])
def list_categories(db: Session = Depends(get_db)):
    cats = db.query(Category).order_by(Category.sort_order.asc(), Category.name.asc()).all()
    counts = dict(
        db.query(StickerCategory.category_id, func.count(StickerCategory.id))
        .join(Sticker, Sticker.id == StickerCategory.sticker_id)
        .filter(Sticker.is_deleted.is_(False))
        .group_by(StickerCategory.category_id)
        .all()
    )
    return [
        CategoryResponse(
            id=c.id,
            name=c.name,
            slug=c.slug,
            group_name=c.group_name,
            parent_id=c.parent_id,
            icon=c.icon,
            color=c.color,
            sort_order=c.sort_order,
            is_system=c.is_system,
            sticker_count=counts.get(c.id, 0),
        )
        for c in cats
    ]


@router.post("/api/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(req: CategoryCreate, db: Session = Depends(get_db)):
    slug = slugify(req.name)
    if db.query(Category).filter(Category.slug == slug).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Category already exists")
    max_order = db.query(func.max(Category.sort_order)).scalar() or 0
    cat = Category(
        name=req.name,
        slug=slug,
        group_name=req.group_name,
        parent_id=req.parent_id,
        icon=req.icon or "🏷️",
        color=req.color or "#168C69",
        sort_order=max_order + 1,
        is_system=False,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return CategoryResponse(
        id=cat.id,
        name=cat.name,
        slug=cat.slug,
        group_name=cat.group_name,
        parent_id=cat.parent_id,
        icon=cat.icon,
        color=cat.color,
        sort_order=cat.sort_order,
        is_system=cat.is_system,
        sticker_count=0,
    )


@router.patch("/api/categories/{category_id}", response_model=CategoryResponse)
def update_category(category_id: str, req: CategoryUpdate, db: Session = Depends(get_db)):
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    if req.name is not None:
        cat.name = req.name
    if req.group_name is not None:
        cat.group_name = req.group_name
    if req.parent_id is not None:
        cat.parent_id = req.parent_id
    if req.icon is not None:
        cat.icon = req.icon
    if req.color is not None:
        cat.color = req.color
    if req.sort_order is not None:
        cat.sort_order = req.sort_order
    db.commit()
    db.refresh(cat)
    count = (
        db.query(StickerCategory)
        .join(Sticker, Sticker.id == StickerCategory.sticker_id)
        .filter(StickerCategory.category_id == cat.id, Sticker.is_deleted.is_(False))
        .count()
    )
    return CategoryResponse(
        id=cat.id,
        name=cat.name,
        slug=cat.slug,
        group_name=cat.group_name,
        parent_id=cat.parent_id,
        icon=cat.icon,
        color=cat.color,
        sort_order=cat.sort_order,
        is_system=cat.is_system,
        sticker_count=count,
    )


@router.delete("/api/categories/{category_id}")
def delete_category(category_id: str, db: Session = Depends(get_db)):
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    # Deleting a category never deletes the original stickers
    db.delete(cat)
    db.commit()
    return {"deleted": True}


@router.post("/api/categories/merge")
def merge_categories(req: CategoryMergeRequest, db: Session = Depends(get_db)):
    src = db.query(Category).filter(Category.id == req.source_category_id).first()
    dst = db.query(Category).filter(Category.id == req.target_category_id).first()
    if not src or not dst or src.id == dst.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid categories to merge")

    existing_target = {
        row[0]
        for row in db.query(StickerCategory.sticker_id).filter(StickerCategory.category_id == dst.id).all()
    }
    src_links = db.query(StickerCategory).filter(StickerCategory.category_id == src.id).all()
    for link in src_links:
        if link.sticker_id not in existing_target:
            db.add(
                StickerCategory(
                    sticker_id=link.sticker_id,
                    category_id=dst.id,
                    source=link.source,
                    confidence=link.confidence,
                    reason=link.reason,
                )
            )
    db.delete(src)
    db.commit()
    return {"merged": True, "target_id": dst.id}


class CategoryReorderRequest(BaseModel):
    sticker_ids: list[str]


@router.post("/api/categories/{category_id}/reorder")
def reorder_category_stickers(category_id: str, req: CategoryReorderRequest, db: Session = Depends(get_db)):
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

    links = (
        db.query(StickerCategory)
        .filter(StickerCategory.category_id == category_id)
        .order_by(StickerCategory.position.asc(), StickerCategory.created_at.asc())
        .all()
    )
    by_sid = {l.sticker_id: l for l in links}

    pos = 0
    seen: set[str] = set()
    for sid in req.sticker_ids:
        link = by_sid.get(sid)
        if link and sid not in seen:
            link.position = pos
            pos += 1
            seen.add(sid)

    for link in links:
        if link.sticker_id not in seen:
            link.position = pos
            pos += 1

    db.commit()
    return {"reordered": True, "count": pos}


@router.get("/api/tags", response_model=list[TagResponse])
def list_tags(q: str = "", db: Session = Depends(get_db)):
    query = db.query(Tag)
    if q.strip():
        query = query.filter(Tag.name.ilike(f"%{q.strip()}%"))
    tags = query.order_by(Tag.name.asc()).all()
    counts = dict(
        db.query(StickerTag.tag_id, func.count(StickerTag.id))
        .join(Sticker, Sticker.id == StickerTag.sticker_id)
        .filter(Sticker.is_deleted.is_(False))
        .group_by(StickerTag.tag_id)
        .all()
    )
    return [TagResponse(id=t.id, name=t.name, color=t.color, sticker_count=counts.get(t.id, 0)) for t in tags]


@router.post("/api/tags", response_model=TagResponse, status_code=status.HTTP_201_CREATED)
def create_tag(req: TagCreate, db: Session = Depends(get_db)):
    clean = req.name.strip().lower()
    existing = db.query(Tag).filter(Tag.name == clean).first()
    if existing:
        return TagResponse(id=existing.id, name=existing.name, color=existing.color, sticker_count=0)
    tag = Tag(name=clean, color=req.color)
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return TagResponse(id=tag.id, name=tag.name, color=tag.color, sticker_count=0)


@router.get("/api/smart-collections")
def list_smart_collections(db: Session = Depends(get_db)):
    items = db.query(SmartCollection).order_by(SmartCollection.is_system.desc(), SmartCollection.name.asc()).all()
    return [
        {
            "id": sc.id,
            "name": sc.name,
            "icon": sc.icon,
            "rules": json.loads(sc.rules_json),
            "is_system": sc.is_system,
        }
        for sc in items
    ]


@router.post("/api/smart-collections", status_code=status.HTTP_201_CREATED)
def create_smart_collection(req: SmartCollectionCreate, db: Session = Depends(get_db)):
    sc = SmartCollection(
        name=req.name,
        icon=req.icon,
        rules_json=json.dumps(req.rules),
        is_system=False,
    )
    db.add(sc)
    db.commit()
    db.refresh(sc)
    return {"id": sc.id, "name": sc.name, "icon": sc.icon, "rules": req.rules, "is_system": False}
