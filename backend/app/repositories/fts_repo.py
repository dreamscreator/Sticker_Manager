"""Repository helper to keep SQLite FTS5 index synchronized with stickers."""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.entities import Sticker


def sync_sticker_fts(db: Session, sticker: Sticker) -> None:
    """Upsert a sticker's searchable text fields into stickers_fts."""
    tags_text = " ".join(link.tag.name for link in sticker.tag_links if link.tag)
    categories_text = " ".join(
        link.category.name for link in sticker.category_links if link.category
    )

    db.execute(
        text("DELETE FROM stickers_fts WHERE sticker_id = :sid"),
        {"sid": sticker.id},
    )
    db.execute(
        text(
            """
            INSERT INTO stickers_fts (
                sticker_id,
                original_name,
                custom_name,
                ocr_text,
                ocr_text_normalized,
                ai_description,
                tags_text,
                categories_text
            ) VALUES (
                :sid,
                :orig,
                :cust,
                :ocr,
                :ocr_norm,
                :desc,
                :tags,
                :cats
            )
            """
        ),
        {
            "sid": sticker.id,
            "orig": sticker.original_name or "",
            "cust": sticker.custom_name or "",
            "ocr": sticker.ocr_text or "",
            "ocr_norm": sticker.ocr_text_normalized or "",
            "desc": sticker.ai_description or "",
            "tags": tags_text,
            "cats": categories_text,
        },
    )


def delete_sticker_fts(db: Session, sticker_id: str) -> None:
    db.execute(
        text("DELETE FROM stickers_fts WHERE sticker_id = :sid"),
        {"sid": sticker_id},
    )
