"""Image inspection, perceptual hashing, thumbnailing, and WhatsApp WebP optimization."""
from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

import imagehash
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps, ImageSequence

from app.core.config import WhatsAppConstraints, get_settings

# Guard against decompression bombs
Image.MAX_IMAGE_PIXELS = get_settings().MAX_IMAGE_PIXELS


@dataclass
class ImageInfo:
    format: str
    width: int
    height: int
    is_animated: bool
    frame_count: int
    duration_ms: int | None
    has_transparency: bool
    color_mode: str
    phash: str
    dhash: str
    ahash: str


def inspect_image(data: bytes, detected_format: str) -> ImageInfo:
    """Inspect image metadata, animation properties, and perceptual hashes."""
    with Image.open(io.BytesIO(data)) as img:
        width, height = img.size
        frame_count = getattr(img, "n_frames", 1)
        is_animated = frame_count > 1

        duration_ms: int | None = None
        if is_animated:
            total_dur = 0
            for frame in ImageSequence.Iterator(img):
                total_dur += int(frame.info.get("duration", 100))
            duration_ms = total_dur

        img.seek(0)
        rgba = img.convert("RGBA")
        has_transparency = _has_alpha_transparency(rgba)
        color_mode = img.mode

        ph = str(imagehash.phash(rgba))
        dh = str(imagehash.dhash(rgba))
        ah = str(imagehash.average_hash(rgba))

    return ImageInfo(
        format=detected_format,
        width=width,
        height=height,
        is_animated=is_animated,
        frame_count=frame_count,
        duration_ms=duration_ms,
        has_transparency=has_transparency,
        color_mode=color_mode,
        phash=ph,
        dhash=dh,
        ahash=ah,
    )


def _has_alpha_transparency(rgba_img: Image.Image) -> bool:
    alpha = rgba_img.getchannel("A")
    extrema = alpha.getextrema()
    return extrema[0] < 255


def generate_thumbnail_and_preview(
    data: bytes,
    sticker_id: str,
    thumb_dir: Path,
    preview_dir: Path,
    is_animated: bool,
) -> tuple[str, str]:
    """Generate a fast 256x256 WebP thumbnail and a 512x512 WebP preview without modifying original."""
    thumb_path = thumb_dir / f"{sticker_id}.webp"
    preview_path = preview_dir / f"{sticker_id}.webp"

    with Image.open(io.BytesIO(data)) as img:
        if is_animated:
            frames_thumb = []
            frames_prev = []
            durations = []
            for idx, frame in enumerate(ImageSequence.Iterator(img)):
                if idx >= 60:
                    break
                rgba = frame.convert("RGBA")
                durations.append(max(int(frame.info.get("duration", 80)), 20))
                t = rgba.copy()
                t.thumbnail((256, 256), Image.Resampling.LANCZOS)
                frames_thumb.append(t)
                p = rgba.copy()
                p.thumbnail((512, 512), Image.Resampling.LANCZOS)
                frames_prev.append(p)

            if frames_thumb:
                frames_thumb[0].save(
                    thumb_path,
                    format="WEBP",
                    save_all=True,
                    append_images=frames_thumb[1:],
                    duration=durations,
                    loop=0,
                    quality=75,
                    method=4,
                )
                frames_prev[0].save(
                    preview_path,
                    format="WEBP",
                    save_all=True,
                    append_images=frames_prev[1:],
                    duration=durations,
                    loop=0,
                    quality=82,
                    method=4,
                )
        else:
            rgba = img.convert("RGBA")
            thumb = rgba.copy()
            thumb.thumbnail((256, 256), Image.Resampling.LANCZOS)
            thumb.save(thumb_path, format="WEBP", quality=80, method=4)

            prev = rgba.copy()
            prev.thumbnail((512, 512), Image.Resampling.LANCZOS)
            prev.save(preview_path, format="WEBP", quality=85, method=4)

    return str(thumb_path), str(preview_path)


def fit_on_transparent_canvas(img: Image.Image, size: int = 512, margin: int = 16) -> Image.Image:
    """Resize image preserving aspect ratio inside a transparent square canvas."""
    rgba = img.convert("RGBA")
    inner_size = max(size - 2 * margin, 64)
    rgba.thumbnail((inner_size, inner_size), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    offset_x = (size - rgba.width) // 2
    offset_y = (size - rgba.height) // 2
    canvas.paste(rgba, (offset_x, offset_y), rgba)
    return canvas


def optimize_for_whatsapp(data: bytes, is_animated: bool) -> tuple[bytes, list[str]]:
    """Convert and compress sticker to meet official WhatsApp WebP requirements."""
    warnings: list[str] = []
    size = WhatsAppConstraints.STICKER_WIDTH
    margin = WhatsAppConstraints.RECOMMENDED_MARGIN_PX

    with Image.open(io.BytesIO(data)) as img:
        if not is_animated:
            canvas = fit_on_transparent_canvas(img, size=size, margin=margin)
            for quality in (90, 80, 70, 60, 50, 40, 30):
                buf = io.BytesIO()
                canvas.save(buf, format="WEBP", quality=quality, method=6)
                out = buf.getvalue()
                if len(out) < WhatsAppConstraints.STATIC_MAX_SIZE_BYTES:
                    return out, warnings
            warnings.append("Static sticker compressed aggressively to approach <100KB limit.")
            return out, warnings

        # Animated WebP optimization
        raw_frames = list(ImageSequence.Iterator(img))
        durations = [max(int(f.info.get("duration", 80)), 20) for f in raw_frames]
        total_ms = sum(durations)
        if total_ms > WhatsAppConstraints.ANIMATED_MAX_DURATION_MS:
            scale = WhatsAppConstraints.ANIMATED_MAX_DURATION_MS / total_ms
            step = max(1, int(round(1 / scale)))
            raw_frames = raw_frames[::step]
            durations = [max(int(f.info.get("duration", 80) * step), 20) for f in raw_frames]
            warnings.append("Animation trimmed/subsampled to fit 10s WhatsApp limit.")

        canvases = [fit_on_transparent_canvas(f, size=size, margin=margin) for f in raw_frames]
        for quality in (80, 65, 50, 38, 28):
            buf = io.BytesIO()
            canvases[0].save(
                buf,
                format="WEBP",
                save_all=True,
                append_images=canvases[1:],
                duration=durations,
                loop=0,
                quality=quality,
                method=4,
            )
            out = buf.getvalue()
            if len(out) < WhatsAppConstraints.ANIMATED_MAX_SIZE_BYTES:
                return out, warnings

        # Subsample frames if still > 500KB
        if len(canvases) > 6:
            canvases = canvases[::2]
            durations = [d * 2 for d in durations[::2]]
            buf = io.BytesIO()
            canvases[0].save(
                buf,
                format="WEBP",
                save_all=True,
                append_images=canvases[1:],
                duration=durations,
                loop=0,
                quality=30,
                method=4,
            )
            out = buf.getvalue()
            warnings.append("Animated sticker frame rate reduced to meet <500KB WhatsApp limit.")
            return out, warnings

        warnings.append("Animated sticker may exceed 500KB limit despite compression.")
        return out, warnings


def generate_tray_icon(data: bytes) -> bytes:
    """Generate a 96x96 PNG tray icon < 50KB."""
    with Image.open(io.BytesIO(data)) as img:
        img.seek(0)
        canvas = fit_on_transparent_canvas(
            img, size=WhatsAppConstraints.TRAY_ICON_WIDTH, margin=4
        )
        buf = io.BytesIO()
        canvas.save(buf, format="PNG", optimize=True)
        return buf.getvalue()


def apply_sticker_edits(
    data: bytes,
    *,
    crop_box: tuple[int, int, int, int] | None = None,
    rotate_deg: int = 0,
    flip_horizontal: bool = False,
    flip_vertical: bool = False,
    brightness: float = 1.0,
    contrast: float = 1.0,
    border_width: int = 0,
    border_color: str = "#FFFFFF",
    text_overlay: str | None = None,
    text_color: str = "#FFFFFF",
    text_outline_color: str = "#000000",
    text_size: int = 36,
    text_position: str = "bottom",
) -> tuple[bytes, bool]:
    """Apply non-destructive edits, preserving animation when input is animated."""
    with Image.open(io.BytesIO(data)) as img:
        frame_count = getattr(img, "n_frames", 1)
        is_animated = frame_count > 1
        frames_out: list[Image.Image] = []
        durations: list[int] = []

        for frame in ImageSequence.Iterator(img):
            durations.append(max(int(frame.info.get("duration", 80)), 20))
            rgba = frame.convert("RGBA")
            if crop_box:
                x, y, w, h = crop_box
                x2 = min(rgba.width, max(x + w, x + 1))
                y2 = min(rgba.height, max(y + h, y + 1))
                rgba = rgba.crop((max(0, x), max(0, y), x2, y2))
            if rotate_deg:
                rgba = rgba.rotate(-rotate_deg, expand=True, resample=Image.Resampling.BICUBIC)
            if flip_horizontal:
                rgba = ImageOps.mirror(rgba)
            if flip_vertical:
                rgba = ImageOps.flip(rgba)
            if abs(brightness - 1.0) > 0.01:
                rgba = ImageEnhance.Brightness(rgba).enhance(brightness)
            if abs(contrast - 1.0) > 0.01:
                rgba = ImageEnhance.Contrast(rgba).enhance(contrast)
            if border_width > 0:
                rgba = ImageOps.expand(rgba, border=border_width, fill=border_color)
            rgba = fit_on_transparent_canvas(rgba, size=512, margin=8)
            if text_overlay:
                _draw_text_overlay(
                    rgba,
                    text_overlay,
                    text_color=text_color,
                    outline_color=text_outline_color,
                    font_size=text_size,
                    position=text_position,
                )
            frames_out.append(rgba)

        buf = io.BytesIO()
        if is_animated and len(frames_out) > 1:
            frames_out[0].save(
                buf,
                format="WEBP",
                save_all=True,
                append_images=frames_out[1:],
                duration=durations,
                loop=0,
                quality=82,
            )
            return buf.getvalue(), True
        frames_out[0].save(buf, format="WEBP", quality=90)
        return buf.getvalue(), False


def _draw_text_overlay(
    img: Image.Image,
    text: str,
    *,
    text_color: str,
    outline_color: str,
    font_size: int,
    position: str,
) -> None:
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arialbd.ttf", font_size)
    except OSError:
        try:
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", font_size)
        except OSError:
            font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = max(12, (img.width - tw) // 2)
    if position == "top":
        y = 24
    elif position == "center":
        y = (img.height - th) // 2
    else:
        y = img.height - th - 28

    draw.text(
        (x, y),
        text,
        font=font,
        fill=text_color,
        stroke_width=max(2, font_size // 12),
        stroke_fill=outline_color,
    )
