"""Three-level duplicate detection (exact, visual, variant) and safe merging."""
from __future__ import annotations

from datetime import datetime, timezone

import imagehash
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import (
    DuplicateGroup,
    DuplicateGroupItem,
    Sticker,
    StickerCategory,
    StickerPackItem,
    StickerTag,
)
from app.repositories.fts_repo import sync_sticker_fts
from app.utils.text_utils import normalize_text


def detect_visual_duplicates(db: Session, phash_threshold: int | None = None) -> list[DuplicateGroup]:
    """Scan active stickers for visual duplicates and text-variant pairs using pHash/dHash."""
    settings = get_settings()
    thresh = phash_threshold if phash_threshold is not None else settings.AI_DUPLICATE_PHASH_THRESHOLD

    stickers = (
        db.query(Sticker)
        .filter(Sticker.is_deleted.is_(False), Sticker.phash.isnot(None))
        .order_by(Sticker.imported_at.asc())
        .all()
    )
    if len(stickers) < 2:
        return []

    parsed_hashes = []
    for s in stickers:
        try:
            ph = imagehash.hex_to_hash(s.phash)
            dh = imagehash.hex_to_hash(s.dhash) if s.dhash else ph
            parsed_hashes.append((s, ph, dh))
        except Exception:
            continue

    existing_pairs: set[tuple[str, str]] = set()
    for grp in db.query(DuplicateGroup).filter(DuplicateGroup.status == "open").all():
        ids = sorted(item.sticker_id for item in grp.items)
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                existing_pairs.add((ids[i], ids[j]))

    created_groups: list[DuplicateGroup] = []
    visited: set[str] = set()

    for i in range(len(parsed_hashes)):
        s1, ph1, dh1 = parsed_hashes[i]
        if s1.id in visited:
            continue
        cluster: list[tuple[Sticker, float]] = [(s1, 1.0)]
        match_type = "visual"

        for j in range(i + 1, len(parsed_hashes)):
            s2, ph2, dh2 = parsed_hashes[j]
            if s2.id in visited:
                continue
            pair = tuple(sorted((s1.id, s2.id)))
            if pair in existing_pairs:
                continue

            p_dist = ph1 - ph2
            d_dist = dh1 - dh2
            avg_dist = (p_dist + d_dist) / 2.0
            if avg_dist <= thresh:
                sim = max(0.0, round(1.0 - (avg_dist / 64.0), 4))
                # Check if OCR text differs -> variant
                t1 = normalize_text(s1.ocr_text)
                t2 = normalize_text(s2.ocr_text)
                if t1 and t2 and t1 != t2:
                    match_type = "variant"
                cluster.append((s2, sim))
                visited.add(s2.id)

        if len(cluster) > 1:
            visited.add(s1.id)
            avg_sim = sum(c[1] for c in cluster[1:]) / (len(cluster) - 1)
            group = DuplicateGroup(
                match_type=match_type,
                similarity_score=round(avg_sim, 4),
                status="open",
            )
            db.add(group)
            db.flush()

            # Pick best resolution / file quality as primary suggestion
            best_id = max(cluster, key=lambda c: (c[0].width * c[0].height, c[0].file_size))[0].id
            for st, sim in cluster:
                db.add(
                    DuplicateGroupItem(
                        group_id=group.id,
                        sticker_id=st.id,
                        similarity_score=sim,
                        is_primary=(st.id == best_id),
                    )
                )
            created_groups.append(group)

    db.commit()
    return created_groups


def merge_duplicate_group(
    db: Session,
    group_id: str,
    keep_sticker_id: str,
    delete_sticker_ids: list[str],
) -> None:
    """Merge categories, tags, and pack references onto keep_sticker_id, then soft-delete others."""
    group = db.query(DuplicateGroup).filter(DuplicateGroup.id == group_id).first()
    if not group:
        raise ValueError("Duplicate group not found.")

    keeper = db.query(Sticker).filter(Sticker.id == keep_sticker_id).first()
    if not keeper:
        raise ValueError("Target sticker to keep not found.")

    existing_cat_ids = {link.category_id for link in keeper.category_links}
    existing_tag_ids = {link.tag_id for link in keeper.tag_links}
    existing_pack_ids = {item.pack_id for item in keeper.pack_items}

    now = datetime.now(timezone.utc)
    for del_id in delete_sticker_ids:
        if del_id == keep_sticker_id:
            continue
        victim = db.query(Sticker).filter(Sticker.id == del_id).first()
        if not victim:
            continue

        for cl in victim.category_links:
            if cl.category_id not in existing_cat_ids:
                db.add(
                    StickerCategory(
                        sticker_id=keeper.id,
                        category_id=cl.category_id,
                        source=cl.source,
                        confidence=cl.confidence,
                        reason="Fusionado desde duplicado",
                    )
                )
                existing_cat_ids.add(cl.category_id)

        for tl in victim.tag_links:
            if tl.tag_id not in existing_tag_ids:
                db.add(StickerTag(sticker_id=keeper.id, tag_id=tl.tag_id))
                existing_tag_ids.add(tl.tag_id)

        for pi in victim.pack_items:
            if pi.pack_id not in existing_pack_ids:
                db.add(
                    StickerPackItem(
                        pack_id=pi.pack_id,
                        sticker_id=keeper.id,
                        position=pi.position,
                        emojis=pi.emojis,
                    )
                )
                existing_pack_ids.add(pi.pack_id)

        victim.is_deleted = True
        victim.deleted_at = now

    group.status = "resolved"
    db.flush()
    sync_sticker_fts(db, keeper)
    db.commit()
