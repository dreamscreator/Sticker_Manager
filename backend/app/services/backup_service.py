"""Consistent SQLite + storage backup and restore service (excludes secrets)."""
from __future__ import annotations

import json
import shutil
import sqlite3
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import get_settings
from app.core.security import validate_zip_member_path


def create_full_backup() -> Path:
    """Create a consistent SQLite + originals + thumbnails backup ZIP without API keys."""
    settings = get_settings()
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_path = settings.backups_dir / f"sticker_manager_backup_{ts}.zip"
    temp_db = settings.backups_dir / f"_temp_db_{ts}.sqlite"

    db_file = Path(settings.DATABASE_URL.replace("sqlite:///", "", 1))
    if db_file.exists():
        src_conn = sqlite3.connect(str(db_file))
        dst_conn = sqlite3.connect(str(temp_db))
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
            src_conn.close()

    with zipfile.ZipFile(backup_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if temp_db.exists():
            zf.write(temp_db, arcname="database/sticker_manager.db")
        for folder_name, folder_path in (
            ("originals", settings.originals_dir),
            ("thumbnails", settings.thumbnails_dir),
            ("previews", settings.previews_dir),
        ):
            if folder_path.exists():
                for file in folder_path.iterdir():
                    if file.is_file():
                        zf.write(file, arcname=f"storage/{folder_name}/{file.name}")

        manifest = {
            "version": "1.0",
            "created_at": ts,
            "excludes_secrets": True,
        }
        zf.writestr("backup_manifest.json", json.dumps(manifest, indent=2))

    if temp_db.exists():
        temp_db.unlink()

    return backup_path


def restore_full_backup(zip_bytes: bytes) -> dict[str, int]:
    """Validate and restore a backup ZIP safely (with ZIP Slip protection)."""
    settings = get_settings()
    import io

    restored_files = 0
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        names = zf.namelist()
        if "backup_manifest.json" not in names:
            raise ValueError("Invalid backup archive: missing backup_manifest.json")

        for info in zf.infolist():
            if info.is_dir():
                continue
            target = validate_zip_member_path(settings.STORAGE_DIR, info.filename)
            if info.filename == "database/sticker_manager.db":
                db_file = Path(settings.DATABASE_URL.replace("sqlite:///", "", 1))
                db_file.parent.mkdir(parents=True, exist_ok=True)
                db_file.write_bytes(zf.read(info.filename))
                restored_files += 1
            elif info.filename.startswith("storage/"):
                rel = Path(info.filename).relative_to("storage")
                dest = validate_zip_member_path(settings.STORAGE_DIR, str(rel))
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(zf.read(info.filename))
                restored_files += 1

    return {"restored_files": restored_files}
