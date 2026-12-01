"""SQLAlchemy ORM models for Sticker Manager."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class Sticker(Base):
    __tablename__ = "stickers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    custom_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    thumbnail_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    preview_path: Mapped[str | None] = mapped_column(String(512), nullable=True)

    sha256: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    phash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    dhash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    ahash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    format: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    is_animated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    frame_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    original_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    ocr_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ocr_text_normalized: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    emotions_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    processing_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    review_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    import_session_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("import_sessions.id", ondelete="SET NULL"), nullable=True
    )

    metadata_rel: Mapped[StickerMetadata | None] = relationship(
        back_populates="sticker", uselist=False, cascade="all, delete-orphan"
    )
    embedding_rel: Mapped[StickerEmbedding | None] = relationship(
        back_populates="sticker", uselist=False, cascade="all, delete-orphan"
    )
    category_links: Mapped[list[StickerCategory]] = relationship(
        back_populates="sticker", cascade="all, delete-orphan"
    )
    tag_links: Mapped[list[StickerTag]] = relationship(
        back_populates="sticker", cascade="all, delete-orphan"
    )
    pack_items: Mapped[list[StickerPackItem]] = relationship(
        back_populates="sticker", cascade="all, delete-orphan"
    )
    duplicate_items: Mapped[list[DuplicateGroupItem]] = relationship(
        back_populates="sticker", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_stickers_active_imported", "is_deleted", "imported_at"),
        Index("ix_stickers_active_fav", "is_deleted", "is_favorite"),
        Index("ix_stickers_active_review", "is_deleted", "review_status"),
    )


class StickerMetadata(Base):
    __tablename__ = "sticker_metadata"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    sticker_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("stickers.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    has_transparency: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    color_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    dominant_colors_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_reasoning_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    extra_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    sticker: Mapped[Sticker] = relationship(back_populates="metadata_rel")


class StickerEmbedding(Base):
    __tablename__ = "sticker_embeddings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    sticker_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("stickers.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    vector_blob: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    sticker: Mapped[Sticker] = relationship(back_populates="embedding_rel")


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False, unique=True, index=True)
    group_name: Mapped[str] = mapped_column(String(80), default="Otros", nullable=False)
    parent_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    icon: Mapped[str | None] = mapped_column(String(32), nullable=True)
    color: Mapped[str | None] = mapped_column(String(16), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    sticker_links: Mapped[list[StickerCategory]] = relationship(
        back_populates="category", cascade="all, delete-orphan"
    )


class StickerCategory(Base):
    __tablename__ = "sticker_categories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    sticker_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("stickers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("categories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source: Mapped[str] = mapped_column(String(16), default="manual", nullable=False)  # manual | ai_accepted | ai_suggested
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    sticker: Mapped[Sticker] = relationship(back_populates="category_links")
    category: Mapped[Category] = relationship(back_populates="sticker_links")

    __table_args__ = (UniqueConstraint("sticker_id", "category_id", name="uq_sticker_category"),)


class Tag(Base):
    __tablename__ = "tags"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    color: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    sticker_links: Mapped[list[StickerTag]] = relationship(
        back_populates="tag", cascade="all, delete-orphan"
    )


class StickerTag(Base):
    __tablename__ = "sticker_tags"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    sticker_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("stickers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tag_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tags.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    sticker: Mapped[Sticker] = relationship(back_populates="tag_links")
    tag: Mapped[Tag] = relationship(back_populates="sticker_links")

    __table_args__ = (UniqueConstraint("sticker_id", "tag_id", name="uq_sticker_tag"),)


class StickerPack(Base):
    __tablename__ = "sticker_packs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    author: Mapped[str] = mapped_column(String(128), default="Sticker Manager", nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    tray_icon_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_animated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    validation_errors_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    items: Mapped[list[StickerPackItem]] = relationship(
        back_populates="pack", cascade="all, delete-orphan", order_by="StickerPackItem.position"
    )


class StickerPackItem(Base):
    __tablename__ = "sticker_pack_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    pack_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("sticker_packs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sticker_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("stickers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    emojis: Mapped[str] = mapped_column(String(64), default="😀", nullable=False)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    pack: Mapped[StickerPack] = relationship(back_populates="items")
    sticker: Mapped[Sticker] = relationship(back_populates="pack_items")

    __table_args__ = (UniqueConstraint("pack_id", "sticker_id", name="uq_pack_sticker"),)


class SmartCollection(Base):
    __tablename__ = "smart_collections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    icon: Mapped[str | None] = mapped_column(String(32), nullable=True)
    rules_json: Mapped[str] = mapped_column(Text, nullable=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ImportSession(Base):
    __tablename__ = "import_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)  # files | folder | zip | pack | watch
    total_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    imported_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)
    errors_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    job_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    total_items: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    processed_items: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    errors_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DuplicateGroup(Base):
    __tablename__ = "duplicate_groups"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    match_type: Mapped[str] = mapped_column(String(32), nullable=False)  # exact | visual | variant
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False, index=True)  # open | resolved | ignored
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    items: Mapped[list[DuplicateGroupItem]] = relationship(
        back_populates="group", cascade="all, delete-orphan"
    )


class DuplicateGroupItem(Base):
    __tablename__ = "duplicate_group_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("duplicate_groups.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sticker_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("stickers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    similarity_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    group: Mapped[DuplicateGroup] = relationship(back_populates="items")
    sticker: Mapped[Sticker] = relationship(back_populates="duplicate_items")

    __table_args__ = (UniqueConstraint("group_id", "sticker_id", name="uq_dup_group_sticker"),)


class ClassificationFeedback(Base):
    __tablename__ = "classification_feedback"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    sticker_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("stickers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("categories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(16), nullable=False)  # accepted | rejected | added
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ApplicationSetting(Base):
    __tablename__ = "application_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value_json: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ExportSession(Base):
    __tablename__ = "export_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    export_type: Mapped[str] = mapped_column(String(32), nullable=False)  # pack_zip | collection_zip | json | csv | backup
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    item_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class TransferToken(Base):
    __tablename__ = "transfer_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    token: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    pack_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("sticker_packs.id", ondelete="CASCADE"), nullable=False
    )
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
