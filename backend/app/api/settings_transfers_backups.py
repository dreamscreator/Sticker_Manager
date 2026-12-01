"""Settings, LAN QR transfers, and backup/restore REST API."""
from __future__ import annotations

import base64
import io
import json
import socket
from datetime import datetime, timedelta, timezone
from pathlib import Path

import qrcode
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import compute_sha256, generate_secure_token
from app.models.entities import ApplicationSetting, TransferToken
from app.schemas.schemas import SettingsUpdateRequest, TransferCreateRequest, TransferCreateResponse
from app.services.backup_service import create_full_backup, restore_full_backup
from app.services.pack_service import export_pack_zip

router = APIRouter(tags=["settings-transfers-backups"])


def _get_local_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


@router.get("/api/settings")
def get_app_settings(db: Session = Depends(get_db)):
    settings = get_settings()
    stored = {row.key: json.loads(row.value_json) for row in db.query(ApplicationSetting).all()}
    return {
        "performance_mode": stored.get("performance_mode", settings.PERFORMANCE_MODE),
        "allow_lan_access": stored.get("allow_lan_access", settings.ALLOW_LAN_ACCESS),
        "ai_provider": stored.get("ai_provider", settings.AI_PROVIDER),
        "ai_device": stored.get("ai_device", settings.AI_DEVICE),
        "classification_threshold": stored.get("classification_threshold", settings.AI_CLASSIFICATION_THRESHOLD),
        "duplicate_phash_threshold": stored.get("duplicate_phash_threshold", settings.AI_DUPLICATE_PHASH_THRESHOLD),
        "ocr_languages": stored.get("ocr_languages", settings.OCR_LANGUAGES),
        "auto_classify_on_import": stored.get("auto_classify_on_import", settings.AUTO_CLASSIFY_ON_IMPORT),
        "auto_detect_duplicates": stored.get("auto_detect_duplicates", settings.AUTO_DETECT_DUPLICATES),
        "openai_configured": bool(settings.OPENAI_API_KEY),
        "openai_consent_given": stored.get("openai_consent_given", settings.OPENAI_CONSENT_GIVEN),
        "ollama_base_url": stored.get("ollama_base_url", settings.OLLAMA_BASE_URL),
        "ollama_model": stored.get("ollama_model", settings.OLLAMA_MODEL),
        "language": stored.get("language", "es"),
        "theme": stored.get("theme", "dark"),
    }


@router.patch("/api/settings")
def update_app_settings(req: SettingsUpdateRequest, db: Session = Depends(get_db)):
    # Never allow reading/exposing secrets; only store safe non-secret preferences in DB
    for key, val in req.values.items():
        if key == "openai_api_key":
            continue
        row = db.query(ApplicationSetting).filter(ApplicationSetting.key == key).first()
        serialized = json.dumps(val)
        if row:
            row.value_json = serialized
        else:
            db.add(ApplicationSetting(key=key, value_json=serialized))
    db.commit()
    return get_app_settings(db)


@router.post("/api/transfers", response_model=TransferCreateResponse)
def create_transfer_token(req: TransferCreateRequest, request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    try:
        zip_path, _ = export_pack_zip(db, req.pack_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    raw = zip_path.read_bytes()
    sha256 = compute_sha256(raw)
    token_str = generate_secure_token(24)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=settings.TRANSFER_TOKEN_TTL_SECONDS)

    tt = TransferToken(
        token=token_str,
        pack_id=req.pack_id,
        file_path=str(zip_path),
        sha256=sha256,
        expires_at=expires_at,
    )
    db.add(tt)
    db.commit()

    lan_row = db.query(ApplicationSetting).filter(ApplicationSetting.key == "allow_lan_access").first()
    lan_enabled = bool(json.loads(lan_row.value_json)) if lan_row else settings.ALLOW_LAN_ACCESS

    host_ip = _get_local_lan_ip() if lan_enabled else "127.0.0.1"
    port = request.url.port or settings.PORT
    download_url = f"http://{host_ip}:{port}/api/transfers/{token_str}"

    qr_payload = json.dumps({"url": download_url, "sha256": sha256, "pack_id": req.pack_id})
    qr_img = qrcode.make(qr_payload)
    buf = io.BytesIO()
    qr_img.save(buf, format="PNG")
    qr_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    warning = None
    if not lan_enabled:
        warning = "El acceso por red local (LAN) está desactivado. Actívalo en Configuración si deseas descargar desde tu móvil."

    return TransferCreateResponse(
        token=token_str,
        download_url=download_url,
        qr_image_base64=f"data:image/png;base64,{qr_b64}",
        expires_at=expires_at,
        sha256=sha256,
        lan_enabled=lan_enabled,
        warning=warning,
    )


@router.get("/api/transfers/{token}")
def redeem_transfer_token(token: str, db: Session = Depends(get_db)):
    tt = db.query(TransferToken).filter(TransferToken.token == token).first()
    if not tt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid transfer token")
    if tt.used_at is not None:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Transfer token already used")
    now = datetime.now(timezone.utc)
    exp = tt.expires_at if tt.expires_at.tzinfo else tt.expires_at.replace(tzinfo=timezone.utc)
    if now > exp:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Transfer token expired")

    file_path = Path(tt.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Export file missing")

    tt.used_at = now
    db.commit()
    return FileResponse(
        file_path,
        media_type="application/zip",
        filename=file_path.name,
        headers={"X-Content-SHA256": tt.sha256},
    )


@router.post("/api/backups/create")
def create_backup_endpoint():
    out = create_full_backup()
    return FileResponse(out, media_type="application/zip", filename=out.name)


@router.post("/api/backups/restore")
async def restore_backup_endpoint(file: UploadFile = File(...)):
    data = await file.read()
    try:
        result = restore_full_backup(data)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return result
