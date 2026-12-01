"""Security utilities: path traversal, ZIP slip, magic-byte validation, tokens."""
from __future__ import annotations

import hashlib
import secrets
from pathlib import Path

from fastapi import HTTPException, status

ALLOWED_EXTENSIONS = {".webp", ".png", ".jpg", ".jpeg", ".gif"}

# Magic byte signatures for supported image formats
MAGIC_SIGNATURES: list[tuple[bytes, str]] = [
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpeg"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
]


def detect_real_image_format(data: bytes) -> str | None:
    """Detect real image format from magic bytes, independent of filename extension."""
    if len(data) < 12:
        return None
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    for sig, fmt in MAGIC_SIGNATURES:
        if data.startswith(sig):
            return fmt
    return None


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_resolve_path(base_dir: Path, target_path: str | Path) -> Path:
    """Prevent path traversal outside base_dir."""
    base_resolved = base_dir.resolve()
    candidate = (base_resolved / target_path).resolve()
    if candidate != base_resolved and base_resolved not in candidate.parents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid path: path traversal detected.",
        )
    return candidate


def validate_zip_member_path(dest_dir: Path, member_name: str) -> Path:
    """Prevent ZIP Slip attacks when extracting archive members."""
    # Reject absolute paths or backslashes escaping
    normalized = member_name.replace("\\", "/")
    if normalized.startswith("/") or ":" in normalized:
        raise ValueError(f"Unsafe ZIP member path: {member_name}")
    dest_resolved = dest_dir.resolve()
    target = (dest_resolved / normalized).resolve()
    if target != dest_resolved and dest_resolved not in target.parents:
        raise ValueError(f"ZIP Slip detected in member: {member_name}")
    return target


def generate_secure_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def sanitize_filename(name: str, fallback: str = "sticker") -> str:
    """Strip unsafe characters from a user-supplied filename."""
    keep = "".join(c for c in Path(name).name if c.isalnum() or c in ("-", "_", ".", " "))
    keep = keep.strip(". ")
    return keep or fallback
