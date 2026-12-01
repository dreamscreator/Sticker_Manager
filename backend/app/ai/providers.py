"""Modular AI provider interfaces and status reporting."""
from __future__ import annotations

import base64
import importlib.util
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import get_settings


@dataclass
class AIStatus:
    provider: str
    device: str
    openclip_available: bool
    rapidocr_available: bool
    torch_cuda_available: bool
    models_downloaded: list[str]
    estimated_download_mb: int


def get_ai_status() -> AIStatus:
    settings = get_settings()
    openclip_ok = importlib.util.find_spec("open_clip") is not None and importlib.util.find_spec("torch") is not None
    rapidocr_ok = importlib.util.find_spec("rapidocr_onnxruntime") is not None

    cuda_ok = False
    if openclip_ok:
        try:
            import torch  # type: ignore

            cuda_ok = bool(torch.cuda.is_available())
        except Exception:
            cuda_ok = False

    device = settings.AI_DEVICE
    if device == "auto":
        device = "cuda" if cuda_ok else "cpu"

    models_downloaded: list[str] = []
    if settings.models_dir.exists():
        for p in settings.models_dir.iterdir():
            if p.is_file() or p.is_dir():
                models_downloaded.append(p.name)

    return AIStatus(
        provider=settings.AI_PROVIDER,
        device=device,
        openclip_available=openclip_ok,
        rapidocr_available=rapidocr_ok,
        torch_cuda_available=cuda_ok,
        models_downloaded=models_downloaded,
        estimated_download_mb=350,
    )


async def classify_with_ollama(image_bytes: bytes, category_names: list[str]) -> dict[str, Any]:
    """Optional local multimodal classification via Ollama."""
    settings = get_settings()
    b64 = base64.b64encode(image_bytes).decode("ascii")
    prompt = (
        "Analyze this WhatsApp sticker. Return JSON with keys: "
        '"description" (short Spanish description), '
        '"emotions" (list of strings), '
        '"categories" (subset of: ' + ", ".join(category_names[:30]) + "), "
        '"tags" (list of 3-6 lowercase Spanish tags).'
    )
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/generate",
            json={
                "model": settings.OLLAMA_MODEL,
                "prompt": prompt,
                "images": [b64],
                "format": "json",
                "stream": False,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return {"raw": data.get("response", "{}")}


async def classify_with_openai(image_bytes: bytes, category_names: list[str]) -> dict[str, Any]:
    """Optional external multimodal classification via OpenAI API (requires explicit consent)."""
    settings = get_settings()
    if not settings.OPENAI_CONSENT_GIVEN:
        raise PermissionError("Explicit user consent is required before sending images to OpenAI.")
    if not settings.OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY is not configured.")

    b64 = base64.b64encode(image_bytes).decode("ascii")
    prompt = (
        "Analyze this WhatsApp sticker. Respond ONLY in valid JSON with keys: "
        '"description" (short Spanish description), '
        '"emotions" (list of 1-3 emotions), '
        '"categories" (matching from: ' + ", ".join(category_names[:35]) + "), "
        '"tags" (list of 3-6 Spanish tags).'
    )
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": settings.OPENAI_MODEL,
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {"url": f"data:image/webp;base64,{b64}"}},
                        ],
                    }
                ],
                "max_tokens": 300,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        return {"raw": content}
