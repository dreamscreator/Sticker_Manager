"""Pytest fixtures with isolated temporary SQLite database and storage."""
from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.core.config import get_settings


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    storage_dir = tmp_path / "storage"
    db_file = storage_dir / "test_sticker_manager.db"
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    get_settings.cache_clear()

    # Re-create engine & SessionLocal bound to test DB
    import app.core.database as db_mod
    import app.main as main_mod
    from sqlalchemy.orm import sessionmaker

    test_engine = db_mod.create_db_engine(f"sqlite:///{db_file.as_posix()}")
    db_mod.engine = test_engine
    db_mod.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    main_mod.engine = test_engine
    main_mod.SessionLocal = db_mod.SessionLocal

    def _override_get_db():
        db = db_mod.SessionLocal()
        try:
            yield db
        finally:
            db.close()

    test_app = main_mod.create_app()
    test_app.dependency_overrides[db_mod.get_db] = _override_get_db

    with TestClient(test_app) as c:
        yield c

    get_settings.cache_clear()


def make_synthetic_sticker(
    color: tuple[int, int, int, int] = (22, 140, 105, 255),
    fmt: str = "PNG",
    size: tuple[int, int] = (256, 256),
    animated: bool = False,
    label: str = "",
) -> bytes:
    """Generate a synthetic sticker image in memory (no external/private assets)."""
    buf = io.BytesIO()
    if animated:
        frames = []
        for i in range(4):
            img = Image.new("RGBA", size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            offset = i * 10
            draw.ellipse((32 + offset, 32, size[0] - 32, size[1] - 32), fill=color)
            frames.append(img)
        frames[0].save(
            buf,
            format="WEBP",
            save_all=True,
            append_images=frames[1:],
            duration=80,
            loop=0,
        )
        return buf.getvalue()

    img = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((20, 20, size[0] - 20, size[1] - 20), radius=32, fill=color)
    if label:
        draw.text((40, size[1] // 2), label, fill=(255, 255, 255, 255))
    img.save(buf, format=fmt)
    return buf.getvalue()
