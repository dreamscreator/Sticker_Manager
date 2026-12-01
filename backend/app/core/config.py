"""Application configuration and centralized WhatsApp sticker constraints."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class WhatsAppConstraints:
    """Official WhatsApp sticker pack constraints (https://github.com/WhatsApp/stickers)."""

    MIN_STICKERS_PER_PACK: int = 3
    MAX_STICKERS_PER_PACK: int = 30
    STICKER_WIDTH: int = 512
    STICKER_HEIGHT: int = 512
    STATIC_MAX_SIZE_BYTES: int = 100 * 1024  # 100 KB strictly (< 100 KB)
    ANIMATED_MAX_SIZE_BYTES: int = 500 * 1024  # 500 KB strictly (< 500 KB)
    ANIMATED_MAX_DURATION_MS: int = 10_000  # 10 seconds
    ANIMATED_MIN_FRAME_DURATION_MS: int = 8
    TRAY_ICON_WIDTH: int = 96
    TRAY_ICON_HEIGHT: int = 96
    TRAY_ICON_MAX_SIZE_BYTES: int = 50 * 1024  # 50 KB
    RECOMMENDED_MARGIN_PX: int = 16
    ALLOW_MIXED_STATIC_ANIMATED: bool = False


class Settings(BaseSettings):
    """Runtime settings loaded from environment / .env file."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Sticker Manager"
    APP_ENV: str = "development"
    DEBUG: bool = False

    HOST: str = "127.0.0.1"
    PORT: int = 8000
    ALLOW_LAN_ACCESS: bool = False
    ALLOWED_ORIGINS: str = "http://localhost:4200,http://127.0.0.1:4200,http://localhost:8000,http://127.0.0.1:8000"

    STORAGE_DIR: Path = Path("./storage")
    DATABASE_URL: str = "sqlite:///./storage/sticker_manager.db"

    PERFORMANCE_MODE: Literal["low_power", "balanced", "max_performance"] = "balanced"
    MAX_UPLOAD_SIZE_MB: int = 50
    MAX_IMPORT_FILES: int = 10_000
    MAX_ZIP_EXTRACT_SIZE_MB: int = 2048
    MAX_IMAGE_PIXELS: int = 25_000_000
    MAX_CONCURRENT_JOBS: int = 2
    TRANSFER_TOKEN_TTL_SECONDS: int = 600

    # AI Configuration
    AI_PROVIDER: Literal["local", "ollama", "openai"] = "local"
    AI_DEVICE: Literal["auto", "cpu", "cuda"] = "auto"
    AI_CLASSIFICATION_THRESHOLD: float = Field(default=0.22, ge=0.0, le=1.0)
    AI_DUPLICATE_PHASH_THRESHOLD: int = Field(default=8, ge=0, le=64)
    AI_EMBEDDING_SIMILARITY_THRESHOLD: float = Field(default=0.92, ge=0.0, le=1.0)
    OCR_LANGUAGES: str = "es,en,ca"
    AUTO_CLASSIFY_ON_IMPORT: bool = True
    AUTO_DETECT_DUPLICATES: bool = True
    AUTO_GENERATE_DESCRIPTIONS: bool = True

    # Optional OpenAI (never exposed to frontend)
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_MAX_REQUESTS: int = 100
    OPENAI_CONSENT_GIVEN: bool = False

    # Optional Ollama
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "llava"

    # Optional Watched Folder
    WATCH_FOLDER_PATH: str = ""
    WATCH_FOLDER_ENABLED: bool = False

    @property
    def origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def ocr_languages_list(self) -> list[str]:
        return [lang.strip() for lang in self.OCR_LANGUAGES.split(",") if lang.strip()]

    @property
    def originals_dir(self) -> Path:
        return self.STORAGE_DIR / "originals"

    @property
    def thumbnails_dir(self) -> Path:
        return self.STORAGE_DIR / "thumbnails"

    @property
    def previews_dir(self) -> Path:
        return self.STORAGE_DIR / "previews"

    @property
    def exports_dir(self) -> Path:
        return self.STORAGE_DIR / "exports"

    @property
    def models_dir(self) -> Path:
        return self.STORAGE_DIR / "models"

    @property
    def backups_dir(self) -> Path:
        return self.STORAGE_DIR / "backups"

    def ensure_storage_dirs(self) -> None:
        for d in (
            self.STORAGE_DIR,
            self.originals_dir,
            self.thumbnails_dir,
            self.previews_dir,
            self.exports_dir,
            self.models_dir,
            self.backups_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_storage_dirs()
    return settings
