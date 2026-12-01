"""Local-first AI engine: embeddings, OCR, zero-shot classification, and feedback learning."""
from __future__ import annotations

import hashlib
import io
import json
from dataclasses import dataclass
from typing import Sequence

import numpy as np
from PIL import Image, ImageSequence

from app.core.config import get_settings
from app.utils.text_utils import normalize_text


@dataclass
class ClassificationSuggestion:
    category_slug: str
    confidence: float
    reason: str
    accepted: bool


@dataclass
class AIAnalysisResult:
    ocr_text: str
    ocr_text_normalized: str
    description: str
    emotions: list[str]
    tags: list[str]
    suggestions: list[ClassificationSuggestion]
    embedding: np.ndarray
    embedding_model: str


# Keyword rules for multilingual sticker classification (Spanish, English, Catalan/Valencian)
CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "risas": ["jaja", "haha", "jeje", "lol", "lmao", "xd", "risa", "carcajada", "rofl", "meparto"],
    "alegria": ["feliz", "happy", "alegria", "genial", "bieen", "bieeen", "ole", "viva"],
    "tristeza": ["triste", "sad", "llorar", "cry", "pena", "bajon", "depresion"],
    "enfado": ["enfado", "rabia", "angry", "odio", "cabreo", "mierda", "joder", "wtf"],
    "sorpresa": ["sorpresa", "wow", "omg", "increible", "no me lo puedo creer", "queee", "flipo"],
    "miedo": ["miedo", "susto", "scared", "terror", "panico", "socorro"],
    "carino": ["amor", "love", "te quiero", "beso", "abrazo", "corazon", "muak", "tkm"],
    "confusion": ["confuso", "que", "eh", "como", "no entiendo", "wat", "???"],
    "aprobacion": ["bien", "perfecto", "genial", "bravo", "crack", "top", "ole"],
    "desaprobacion": ["mal", "fatal", "cringe", "asco", "no me gusta", "puaj"],
    "incredulidad": ["en serio", "no me lo puedo creer", "claro que si", "ya claro", "enserio"],
    "sarcasmo": ["claro", "si hombre", "seguro", "por supuesto", "aja", "wow que sorpresa"],
    "si": ["si", "yes", "sep", "sip", "claro", "dale", "por supuesto"],
    "no": ["no", "nope", "nunca", "jamas", "ni hablar"],
    "ok": ["ok", "vale", "okey", "oka", "va", "hecho", "de acuerdo"],
    "gracias": ["gracias", "thanks", "thx", "ty", "gracies", "merci"],
    "hola": ["hola", "hello", "hi", "buenas", "ey", "holi", "saludos"],
    "adios": ["adios", "bye", "chao", "hasta luego", "nos vemos", "adeu"],
    "buenos-dias": ["buenos dias", "bon dia", "good morning", "cafecito", "despertar"],
    "buenas-noches": ["buenas noches", "bona nit", "good night", "a dormir", "suenos"],
    "perdon": ["perdon", "lo siento", "sorry", "disculpa", "perdoname"],
    "felicidades": ["felicidades", "enhorabuena", "cumpleanos", "happy birthday", "bravo"],
    "memes": ["meme", "bruh", "stonks", "sus", "chad", "cheems", "doge"],
    "gatos": ["gato", "gata", "michi", "cat", "kitty", "miau", "meow"],
    "perros": ["perro", "perra", "perrete", "dog", "doggo", "guau", "woof"],
    "futbol": ["futbol", "gol", "goal", "barca", "madrid", "champions", "penalti"],
    "blood-bowl": ["blood bowl", "nuffle", "touchdown", "blitz", "skaven", "orc", "dwarf"],
    "videojuegos": ["gaming", "game", "gg", "ez", "noob", "respawn", "boss", "gamer"],
    "anime": ["anime", "senpai", "kawaii", "otaku", "uwu", "owo", "sugoi", "nani"],
    "trabajo": ["trabajo", "curro", "lunes", "reunion", "jefe", "oficina", "viernes"],
    "navidad": ["navidad", "feliz navidad", "merry christmas", "papanoel", "reyes", "regalo"],
    "comida": ["comida", "hambre", "pizza", "cerveza", "cafe", "taco", "comer"],
}

EMOTION_MAP: dict[str, str] = {
    "risas": "Risa / Diversión",
    "alegria": "Alegría",
    "tristeza": "Tristeza",
    "enfado": "Enfado",
    "sorpresa": "Sorpresa",
    "miedo": "Miedo",
    "carino": "Cariño",
    "confusion": "Confusión",
    "sarcasmo": "Sarcasmo",
}


class LocalAIEngine:
    """Lazy-loaded local AI engine with lightweight fallback so startup is never blocked."""

    def __init__(self) -> None:
        self._ocr_reader = None
        self._clip_model = None
        self._clip_preprocess = None
        self._clip_tokenizer = None
        self._clip_device = "cpu"
        self._text_prompt_cache: dict[str, np.ndarray] = {}

    def _ensure_ocr(self):
        if self._ocr_reader is not None:
            return self._ocr_reader
        try:
            from rapidocr_onnxruntime import RapidOCR  # type: ignore

            self._ocr_reader = RapidOCR()
        except Exception:
            self._ocr_reader = False
        return self._ocr_reader

    def _ensure_clip(self):
        if self._clip_model is not None:
            return self._clip_model
        try:
            import open_clip  # type: ignore
            import torch  # type: ignore

            settings = get_settings()
            device = settings.AI_DEVICE
            if device == "auto":
                device = "cuda" if torch.cuda.is_available() else "cpu"
            model, _, preprocess = open_clip.create_model_and_transforms(
                "ViT-B-32",
                pretrained="laion2b_s34b_b79k",
                cache_dir=str(settings.models_dir),
            )
            model = model.to(device).eval()
            tokenizer = open_clip.get_tokenizer("ViT-B-32")
            self._clip_model = model
            self._clip_preprocess = preprocess
            self._clip_tokenizer = tokenizer
            self._clip_device = device
        except Exception:
            self._clip_model = False
        return self._clip_model

    def extract_ocr(self, image_bytes: bytes, is_animated: bool = False) -> str:
        """Extract text from static or animated sticker frames using RapidOCR if available."""
        reader = self._ensure_ocr()
        if not reader:
            return ""

        texts: list[str] = []
        seen: set[str] = set()
        with Image.open(io.BytesIO(image_bytes)) as img:
            frames = list(ImageSequence.Iterator(img)) if is_animated else [img]
            # Sample up to 4 representative frames for animated stickers
            if len(frames) > 4:
                indices = [0, len(frames) // 3, (2 * len(frames)) // 3, len(frames) - 1]
                frames = [frames[i] for i in indices]

            for frame in frames:
                rgb = frame.convert("RGB")
                arr = np.array(rgb)
                try:
                    result, _ = reader(arr)
                except Exception:
                    result = None
                if result:
                    for item in result:
                        line = str(item[1]).strip()
                        norm = normalize_text(line)
                        if line and norm and norm not in seen:
                            seen.add(norm)
                            texts.append(line)
        return " ".join(texts).strip()

    def compute_image_embedding(self, image_bytes: bytes, ocr_text: str = "") -> tuple[np.ndarray, str]:
        """Compute L2-normalized 512-dim embedding (OpenCLIP if available, else lightweight descriptor)."""
        clip_model = self._ensure_clip()
        if clip_model:
            try:
                import torch  # type: ignore

                with Image.open(io.BytesIO(image_bytes)) as img:
                    img.seek(0)
                    tensor = self._clip_preprocess(img.convert("RGB")).unsqueeze(0).to(self._clip_device)
                with torch.no_grad():
                    feat = clip_model.encode_image(tensor)
                    feat = feat / feat.norm(dim=-1, keepdim=True)
                    vec = feat.squeeze(0).cpu().numpy().astype(np.float32)
                return vec, "openclip-vit-b-32"
            except Exception:
                pass

        # Lightweight deterministic 512-dim fallback embedding (color + spatial + text n-grams)
        vec = self._lightweight_embedding(image_bytes, ocr_text)
        return vec, "lightweight-hybrid-512"

    def compute_text_embedding(self, query_text: str) -> tuple[np.ndarray, str]:
        """Compute L2-normalized 512-dim text embedding compatible with stored image embeddings."""
        clip_model = self._ensure_clip()
        if clip_model:
            try:
                import torch  # type: ignore

                tokens = self._clip_tokenizer([query_text]).to(self._clip_device)
                with torch.no_grad():
                    feat = clip_model.encode_text(tokens)
                    feat = feat / feat.norm(dim=-1, keepdim=True)
                    vec = feat.squeeze(0).cpu().numpy().astype(np.float32)
                return vec, "openclip-vit-b-32"
            except Exception:
                pass

        vec = self._lightweight_text_embedding(query_text)
        return vec, "lightweight-hybrid-512"

    def _lightweight_embedding(self, image_bytes: bytes, ocr_text: str = "") -> np.ndarray:
        vec = np.zeros(512, dtype=np.float32)
        with Image.open(io.BytesIO(image_bytes)) as img:
            img.seek(0)
            small = img.convert("RGB").resize((32, 32), Image.Resampling.BILINEAR)
            arr = np.asarray(small, dtype=np.float32) / 255.0
            # 192 dims: spatial 4x4 grid mean RGB + std RGB
            idx = 0
            for gy in range(4):
                for gx in range(4):
                    patch = arr[gy * 8 : (gy + 1) * 8, gx * 8 : (gx + 1) * 8]
                    vec[idx : idx + 3] = patch.mean(axis=(0, 1))
                    vec[idx + 3 : idx + 6] = patch.std(axis=(0, 1))
                    idx += 6
            # 128 dims: color histogram
            hist_r, _ = np.histogram(arr[:, :, 0], bins=32, range=(0.0, 1.0))
            hist_g, _ = np.histogram(arr[:, :, 1], bins=32, range=(0.0, 1.0))
            hist_b, _ = np.histogram(arr[:, :, 2], bins=32, range=(0.0, 1.0))
            vec[96:128] = hist_r
            vec[128:160] = hist_g
            vec[160:192] = hist_b

        if ocr_text:
            text_vec = self._lightweight_text_embedding(ocr_text)
            vec[256:] = text_vec[256:] * 2.0

        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec

    def _lightweight_text_embedding(self, text: str) -> np.ndarray:
        vec = np.zeros(512, dtype=np.float32)
        norm_text = normalize_text(text)
        if not norm_text:
            return vec
        words = norm_text.split()
        tokens = list(words)
        for w in words:
            if len(w) >= 3:
                for i in range(len(w) - 2):
                    tokens.append(w[i : i + 3])
        for tok in tokens:
            h = int(hashlib.md5(tok.encode("utf-8")).hexdigest()[:8], 16)
            slot = 256 + (h % 256)
            vec[slot] += 1.0
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec

    def analyze_sticker(
        self,
        image_bytes: bytes,
        filename: str,
        is_animated: bool,
        available_categories: Sequence[tuple[str, str]],
        feedback_examples: Sequence[tuple[str, np.ndarray]] = (),
        threshold: float | None = None,
    ) -> AIAnalysisResult:
        """Run OCR, embedding extraction, zero-shot + keyword + feedback classification."""
        settings = get_settings()
        thresh = threshold if threshold is not None else settings.AI_CLASSIFICATION_THRESHOLD

        ocr_text = self.extract_ocr(image_bytes, is_animated=is_animated)
        ocr_norm = normalize_text(ocr_text)
        combined_text = f"{normalize_text(filename)} {ocr_norm}".strip()

        embedding, model_name = self.compute_image_embedding(image_bytes, ocr_text=ocr_text)

        suggestions: list[ClassificationSuggestion] = []
        seen_slugs: set[str] = set()

        # 1. Keyword & OCR rule matching
        for slug, keywords in CATEGORY_KEYWORDS.items():
            matched = [kw for kw in keywords if kw in combined_text]
            if matched:
                conf = min(0.85, 0.55 + 0.1 * len(matched))
                suggestions.append(
                    ClassificationSuggestion(
                        category_slug=slug,
                        confidence=round(conf, 3),
                        reason=f"Texto/nombre coincide con: {', '.join(matched[:3])}",
                        accepted=conf >= thresh,
                    )
                )
                seen_slugs.add(slug)

        # 2. Structural categories
        if is_animated:
            suggestions.append(
                ClassificationSuggestion(
                    category_slug="stickers-animados",
                    confidence=0.99,
                    reason="Formato animado detectado",
                    accepted=True,
                )
            )
            seen_slugs.add("stickers-animados")
        if ocr_text:
            suggestions.append(
                ClassificationSuggestion(
                    category_slug="stickers-con-texto",
                    confidence=0.95,
                    reason=f"Texto OCR detectado: '{ocr_text[:40]}'",
                    accepted=True,
                )
            )
            seen_slugs.add("stickers-con-texto")

        # 3. User-feedback k-NN similarity learning
        if feedback_examples:
            scores_by_slug: dict[str, list[float]] = {}
            for fb_slug, fb_vec in feedback_examples:
                if fb_vec.shape == embedding.shape:
                    sim = float(np.dot(embedding, fb_vec))
                    if sim > 0.72:
                        scores_by_slug.setdefault(fb_slug, []).append(sim)
            for fb_slug, sims in scores_by_slug.items():
                if fb_slug not in seen_slugs:
                    avg_sim = float(sum(sims) / len(sims))
                    suggestions.append(
                        ClassificationSuggestion(
                            category_slug=fb_slug,
                            confidence=round(avg_sim, 3),
                            reason=f"Similar a {len(sims)} sticker(s) clasificados manualmente",
                            accepted=avg_sim >= thresh,
                        )
                    )
                    seen_slugs.add(fb_slug)

        # 4. OpenCLIP zero-shot if CLIP is active
        if model_name.startswith("openclip") and available_categories:
            for slug, name in available_categories:
                if slug in seen_slugs or slug in ("sin-clasificar", "pendientes-de-revision"):
                    continue
                if slug not in self._text_prompt_cache:
                    tvec, _ = self.compute_text_embedding(f"a whatsapp sticker representing {name}")
                    self._text_prompt_cache[slug] = tvec
                sim = float(np.dot(embedding, self._text_prompt_cache[slug]))
                if sim >= thresh * 0.85:
                    suggestions.append(
                        ClassificationSuggestion(
                            category_slug=slug,
                            confidence=round(sim, 3),
                            reason=f"Similitud visual OpenCLIP ({sim:.2f})",
                            accepted=sim >= thresh,
                        )
                    )
                    seen_slugs.add(slug)

        suggestions.sort(key=lambda s: s.confidence, reverse=True)
        suggestions = suggestions[:6]

        emotions = [EMOTION_MAP[s.category_slug] for s in suggestions if s.category_slug in EMOTION_MAP]
        tags = sorted({s.category_slug.replace("-", " ") for s in suggestions[:4]})

        desc_parts = []
        if is_animated:
            desc_parts.append("Sticker animado")
        else:
            desc_parts.append("Sticker estático")
        if emotions:
            desc_parts.append(f"con tono {', '.join(emotions[:2]).lower()}")
        if ocr_text:
            desc_parts.append(f"con texto «{ocr_text[:60]}»")
        description = " ".join(desc_parts)

        return AIAnalysisResult(
            ocr_text=ocr_text,
            ocr_text_normalized=ocr_norm,
            description=description,
            emotions=emotions,
            tags=tags,
            suggestions=suggestions,
            embedding=embedding,
            embedding_model=model_name,
        )


_engine_instance: LocalAIEngine | None = None


def get_ai_engine() -> LocalAIEngine:
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = LocalAIEngine()
    return _engine_instance
