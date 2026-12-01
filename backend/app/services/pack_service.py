"""WhatsApp sticker pack management, validation, auto-splitting, and ZIP export."""
from __future__ import annotations

import csv
import io
import json
import zipfile
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import WhatsAppConstraints, get_settings
from app.core.security import sanitize_filename
from app.models.entities import Category, ExportSession, Sticker, StickerCategory, StickerPack, StickerPackItem
from app.schemas.schemas import PackValidationResponse
from app.utils.image_utils import generate_tray_icon, optimize_for_whatsapp


def validate_pack(db: Session, pack: StickerPack) -> PackValidationResponse:
    """Validate a pack against official WhatsApp constraints."""
    errors: list[str] = []
    warnings: list[str] = []

    items = sorted(pack.items, key=lambda i: i.position)
    count = len(items)

    if count < WhatsAppConstraints.MIN_STICKERS_PER_PACK:
        errors.append(
            f"El paquete tiene {count} stickers; el mínimo exigido por WhatsApp es {WhatsAppConstraints.MIN_STICKERS_PER_PACK}."
        )
    if count > WhatsAppConstraints.MAX_STICKERS_PER_PACK:
        errors.append(
            f"El paquete tiene {count} stickers; el máximo permitido por WhatsApp es {WhatsAppConstraints.MAX_STICKERS_PER_PACK}."
        )

    for idx, item in enumerate(items, start=1):
        st = item.sticker
        if st.is_deleted:
            errors.append(f"Sticker #{idx} ({st.original_name}) está en la papelera.")
            continue
        if st.is_animated != pack.is_animated:
            expected = "animado" if pack.is_animated else "estático"
            errors.append(f"Sticker #{idx} ({st.original_name}) no coincide con el tipo del paquete ({expected}).")
        if st.format != "webp":
            warnings.append(f"Sticker #{idx} ({st.original_name}) está en {st.format.upper()}; se convertirá a WEBP al exportar.")
        if st.width != WhatsAppConstraints.STICKER_WIDTH or st.height != WhatsAppConstraints.STICKER_HEIGHT:
            warnings.append(f"Sticker #{idx} ({st.original_name}) mide {st.width}x{st.height}; se ajustará a 512x512 al exportar.")
        limit = (
            WhatsAppConstraints.ANIMATED_MAX_SIZE_BYTES
            if st.is_animated
            else WhatsAppConstraints.STATIC_MAX_SIZE_BYTES
        )
        if st.file_size >= limit:
            warnings.append(
                f"Sticker #{idx} ({st.original_name}) pesa {st.file_size // 1024} KB; se optimizará por debajo de {limit // 1024} KB al exportar."
            )

    pack.validation_status = "valid" if not errors else "invalid"
    pack.validation_errors_json = json.dumps(errors)
    db.commit()

    return PackValidationResponse(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        sticker_count=count,
        is_animated=pack.is_animated,
    )


def auto_split_category_into_packs(
    db: Session,
    category_id: str,
    pack_prefix: str | None = None,
    author: str = "Sticker Manager",
    is_animated: bool | None = None,
) -> list[StickerPack]:
    """Split a category's stickers into valid 3-30 WhatsApp packs, redistributing small remainders."""
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise ValueError("Category not found.")

    prefix = pack_prefix or cat.name
    links = (
        db.query(StickerCategory)
        .join(Sticker, Sticker.id == StickerCategory.sticker_id)
        .filter(StickerCategory.category_id == category_id, Sticker.is_deleted.is_(False))
        .order_by(StickerCategory.position.asc(), StickerCategory.created_at.asc())
        .all()
    )
    stickers = [l.sticker for l in links]

    groups: list[tuple[bool, list[Sticker]]] = []
    if is_animated is None:
        static_list = [s for s in stickers if not s.is_animated]
        anim_list = [s for s in stickers if s.is_animated]
        if static_list:
            groups.append((False, static_list))
        if anim_list:
            groups.append((True, anim_list))
    else:
        filtered = [s for s in stickers if s.is_animated == is_animated]
        if filtered:
            groups.append((is_animated, filtered))

    max_sz = WhatsAppConstraints.MAX_STICKERS_PER_PACK
    min_sz = WhatsAppConstraints.MIN_STICKERS_PER_PACK
    created_packs: list[StickerPack] = []

    for anim_flag, st_list in groups:
        chunks = [st_list[i : i + max_sz] for i in range(0, len(st_list), max_sz)]
        # Redistribute if last chunk < min_sz and there is a previous chunk with spare capacity
        if len(chunks) > 1 and len(chunks[-1]) < min_sz:
            needed = min_sz - len(chunks[-1])
            if len(chunks[-2]) - needed >= min_sz:
                moved = chunks[-2][-needed:]
                chunks[-2] = chunks[-2][:-needed]
                chunks[-1] = moved + chunks[-1]

        suffix = " (Anim)" if anim_flag and len(groups) > 1 else ""
        for idx, chunk in enumerate(chunks, start=1):
            pack_name = f"{prefix}{suffix} {idx:02d}"
            pack = StickerPack(
                name=pack_name,
                author=author,
                description=f"Generado desde categoría {cat.name}",
                is_animated=anim_flag,
            )
            db.add(pack)
            db.flush()
            for pos, st in enumerate(chunk):
                db.add(StickerPackItem(pack_id=pack.id, sticker_id=st.id, position=pos, emojis="😀"))
            db.flush()
            validate_pack(db, pack)
            created_packs.append(pack)

    db.commit()
    return created_packs


def export_pack_zip(db: Session, pack_id: str) -> tuple[Path, list[str]]:
    """Export a StickerPack as a versioned exchange ZIP with manifest.json, tray_icon.png, and optimized WebPs."""
    settings = get_settings()
    pack = db.query(StickerPack).filter(StickerPack.id == pack_id).first()
    if not pack:
        raise ValueError("Pack not found.")

    validation = validate_pack(db, pack)
    if not validation.is_valid:
        raise ValueError("; ".join(validation.errors))

    items = sorted(pack.items, key=lambda i: i.position)
    slug_name = sanitize_filename(pack.name.lower().replace(" ", "-"), fallback=f"pack-{pack.id[:8]}")
    out_path = settings.exports_dir / f"{slug_name}-v{pack.version}.zip"

    warnings: list[str] = []
    manifest_stickers: list[dict] = []

    first_raw = Path(items[0].sticker.file_path).read_bytes()
    tray_bytes = generate_tray_icon(first_raw)

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("tray_icon.png", tray_bytes)
        for idx, item in enumerate(items, start=1):
            raw = Path(item.sticker.file_path).read_bytes()
            opt_bytes, item_warnings = optimize_for_whatsapp(raw, is_animated=pack.is_animated)
            warnings.extend(item_warnings)
            rel_name = f"stickers/sticker_{idx:03d}.webp"
            zf.writestr(rel_name, opt_bytes)
            emojis = [e.strip() for e in item.emojis.split(",") if e.strip()] or ["😀"]
            manifest_stickers.append(
                {
                    "image_file": f"sticker_{idx:03d}.webp",
                    "emojis": emojis[:3],
                    "size_bytes": len(opt_bytes),
                }
            )

        manifest = {
            "format_version": "1.0",
            "pack_id": pack.id,
            "identifier": f"sm_{pack.id.replace('-', '')[:24]}",
            "name": pack.name,
            "publisher": pack.author,
            "tray_image_file": "tray_icon.png",
            "animated_sticker_pack": pack.is_animated,
            "image_data_version": str(pack.version),
            "avoid_cache": False,
            "stickers": manifest_stickers,
        }
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

    db.add(
        ExportSession(
            export_type="pack_zip",
            file_path=str(out_path),
            file_size=out_path.stat().st_size,
            item_count=len(items),
        )
    )
    db.commit()
    return out_path, warnings


def export_metadata_json(db: Session) -> Path:
    settings = get_settings()
    stickers = db.query(Sticker).filter(Sticker.is_deleted.is_(False)).all()
    payload = [
        {
            "id": s.id,
            "original_name": s.original_name,
            "custom_name": s.custom_name,
            "format": s.format,
            "file_size": s.file_size,
            "width": s.width,
            "height": s.height,
            "is_animated": s.is_animated,
            "ocr_text": s.ocr_text,
            "ai_description": s.ai_description,
            "is_favorite": s.is_favorite,
            "categories": [l.category.name for l in s.category_links if l.category],
            "tags": [l.tag.name for l in s.tag_links if l.tag],
        }
        for s in stickers
    ]
    out_path = settings.exports_dir / "stickers_metadata.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


def export_metadata_csv(db: Session) -> Path:
    settings = get_settings()
    stickers = db.query(Sticker).filter(Sticker.is_deleted.is_(False)).all()
    out_path = settings.exports_dir / "stickers_metadata.csv"
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["id", "original_name", "custom_name", "format", "file_size", "width", "height", "is_animated", "ocr_text", "categories", "tags"]
    )
    for s in stickers:
        writer.writerow(
            [
                s.id,
                s.original_name,
                s.custom_name or "",
                s.format,
                s.file_size,
                s.width,
                s.height,
                s.is_animated,
                s.ocr_text or "",
                ";".join(l.category.name for l in s.category_links if l.category),
                ";".join(l.tag.name for l in s.tag_links if l.tag),
            ]
        )
    out_path.write_text(buf.getvalue(), encoding="utf-8-sig")
    return out_path
