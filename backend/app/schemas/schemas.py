"""Pydantic request and response schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CategoryBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    slug: str
    group_name: str
    icon: str | None = None
    color: str | None = None
    source: str = "manual"
    confidence: float | None = None
    reason: str | None = None


class TagBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    color: str | None = None


class PackBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    is_animated: bool


class StickerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    original_name: str
    custom_name: str | None = None
    format: str
    file_size: int
    width: int
    height: int
    is_animated: bool
    duration_ms: int | None = None
    frame_count: int
    imported_at: datetime
    original_created_at: datetime | None = None
    ocr_text: str | None = None
    ocr_text_normalized: str | None = None
    ai_description: str | None = None
    emotions: list[str] = Field(default_factory=list)
    ai_confidence: float | None = None
    processing_status: str
    review_status: str
    is_favorite: bool
    is_deleted: bool
    sha256: str
    phash: str | None = None
    thumbnail_url: str
    preview_url: str
    original_url: str
    categories: list[CategoryBrief] = Field(default_factory=list)
    tags: list[TagBrief] = Field(default_factory=list)
    packs: list[PackBrief] = Field(default_factory=list)


class StickerListResponse(BaseModel):
    items: list[StickerResponse]
    total: int
    page: int
    page_size: int


class StickerUpdate(BaseModel):
    custom_name: str | None = None
    is_favorite: bool | None = None
    ocr_text: str | None = None
    ai_description: str | None = None
    review_status: str | None = None
    category_ids: list[str] | None = None
    tag_names: list[str] | None = None


class BulkUpdateRequest(BaseModel):
    sticker_ids: list[str]
    add_category_ids: list[str] = Field(default_factory=list)
    remove_category_ids: list[str] = Field(default_factory=list)
    add_tags: list[str] = Field(default_factory=list)
    remove_tags: list[str] = Field(default_factory=list)
    is_favorite: bool | None = None
    review_status: str | None = None


class BulkDeleteRequest(BaseModel):
    sticker_ids: list[str]
    permanent: bool = False


class SearchRequest(BaseModel):
    query: str = ""
    category_id: str | None = None
    tag: str | None = None
    format: str | None = None
    is_animated: bool | None = None
    is_favorite: bool | None = None
    review_status: str | None = None
    pack_id: str | None = None
    has_duplicates: bool | None = None
    include_deleted: bool = False
    use_semantic: bool = True
    semantic_weight: float = Field(default=0.45, ge=0.0, le=1.0)
    sort_by: str = "imported_at"
    sort_dir: str = "desc"
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=60, ge=1, le=200)


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    group_name: str = "Otros"
    parent_id: str | None = None
    icon: str | None = None
    color: str | None = None


class CategoryUpdate(BaseModel):
    name: str | None = None
    group_name: str | None = None
    parent_id: str | None = None
    icon: str | None = None
    color: str | None = None
    sort_order: int | None = None


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    slug: str
    group_name: str
    parent_id: str | None = None
    icon: str | None = None
    color: str | None = None
    sort_order: int
    is_system: bool
    sticker_count: int = 0


class CategoryMergeRequest(BaseModel):
    source_category_id: str
    target_category_id: str


class TagCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    color: str | None = None


class TagResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    color: str | None = None
    sticker_count: int = 0


class PackCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    author: str = "Sticker Manager"
    description: str | None = None
    is_animated: bool = False
    sticker_ids: list[str] = Field(default_factory=list)


class PackUpdate(BaseModel):
    name: str | None = None
    author: str | None = None
    description: str | None = None
    sticker_ids: list[str] | None = None


class PackItemResponse(BaseModel):
    sticker_id: str
    position: int
    emojis: str
    thumbnail_url: str
    is_animated: bool
    format: str
    file_size: int
    width: int
    height: int


class PackValidationResponse(BaseModel):
    is_valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    sticker_count: int
    is_animated: bool


class PackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    author: str
    description: str | None = None
    tray_icon_url: str | None = None
    is_animated: bool
    validation_status: str
    validation_errors: list[str] = Field(default_factory=list)
    version: int
    item_count: int
    created_at: datetime
    updated_at: datetime
    items: list[PackItemResponse] = Field(default_factory=list)


class PackAutoSplitRequest(BaseModel):
    category_id: str
    pack_prefix: str | None = None
    author: str = "Sticker Manager"
    is_animated: bool | None = None


class ImportResultItem(BaseModel):
    filename: str
    status: str  # imported | duplicate | error
    sticker_id: str | None = None
    error: str | None = None


class ImportResponse(BaseModel):
    session_id: str
    total_files: int
    imported_count: int
    duplicate_count: int
    error_count: int
    job_id: str | None = None
    items: list[ImportResultItem] = Field(default_factory=list)


class LocalFolderImportRequest(BaseModel):
    folder_path: str
    recursive: bool = True


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    job_type: str
    status: str
    total_items: int
    processed_items: int
    error_count: int
    errors: list[str] = Field(default_factory=list)
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class DuplicateGroupItemResponse(BaseModel):
    sticker: StickerResponse
    similarity_score: float
    is_primary: bool


class DuplicateGroupResponse(BaseModel):
    id: str
    match_type: str
    similarity_score: float
    status: str
    items: list[DuplicateGroupItemResponse]


class DuplicateMergeRequest(BaseModel):
    group_id: str
    keep_sticker_id: str
    delete_sticker_ids: list[str] = Field(default_factory=list)


class TransferCreateRequest(BaseModel):
    pack_id: str


class TransferCreateResponse(BaseModel):
    token: str
    download_url: str
    qr_image_base64: str
    expires_at: datetime
    sha256: str
    lan_enabled: bool
    warning: str | None = None


class EditStickerRequest(BaseModel):
    crop_x: int | None = None
    crop_y: int | None = None
    crop_w: int | None = None
    crop_h: int | None = None
    rotate_deg: int = 0
    flip_horizontal: bool = False
    flip_vertical: bool = False
    brightness: float = 1.0
    contrast: float = 1.0
    border_width: int = 0
    border_color: str = "#FFFFFF"
    text_overlay: str | None = None
    text_color: str = "#FFFFFF"
    text_outline_color: str = "#000000"
    text_size: int = 36
    text_position: str = "bottom"  # top | center | bottom
    save_as_new: bool = True
    new_name: str | None = None


class SettingsUpdateRequest(BaseModel):
    values: dict[str, Any]


class SmartCollectionCreate(BaseModel):
    name: str
    icon: str | None = "sparkles"
    rules: dict[str, Any]
