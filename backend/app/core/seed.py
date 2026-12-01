"""Seed default categories and smart collections."""
from __future__ import annotations

import json
import re
import unicodedata

from sqlalchemy.orm import Session

from app.models.entities import Category, SmartCollection


def slugify(value: str) -> str:
    norm = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", norm.lower()).strip("-")
    return slug or "cat"


DEFAULT_CATEGORIES: list[tuple[str, list[tuple[str, str, str]]]] = [
    (
        "Emociones",
        [
            ("Alegría", "😄", "#168C69"),
            ("Risas", "😂", "#168C69"),
            ("Tristeza", "😢", "#4A7C9B"),
            ("Enfado", "🤬", "#DC4848"),
            ("Sorpresa", "😲", "#F4A261"),
            ("Miedo", "😱", "#6B5B95"),
            ("Vergüenza", "😳", "#E07A5F"),
            ("Asco", "🤢", "#6B8E23"),
            ("Cariño", "❤️", "#E63946"),
            ("Confusión", "😕", "#8D99AE"),
        ],
    ),
    (
        "Reacciones",
        [
            ("Aprobación", "👍", "#168C69"),
            ("Desaprobación", "👎", "#DC4848"),
            ("Incredulidad", "🙄", "#F4A261"),
            ("Facepalm", "🤦", "#8D99AE"),
            ("Aburrimiento", "🥱", "#6B7C73"),
            ("Celebración", "🎉", "#168C69"),
            ("Sarcasmo", "😏", "#9B5DE5"),
            ("Ironía", "🙃", "#F15BB5"),
            ("Indiferencia", "😐", "#6B7C73"),
            ("Decepción", "😞", "#5C677D"),
        ],
    ),
    (
        "Respuestas rápidas",
        [
            ("Sí", "✅", "#168C69"),
            ("No", "❌", "#DC4848"),
            ("OK", "👌", "#168C69"),
            ("Gracias", "🙏", "#2A9D8F"),
            ("Hola", "👋", "#F4A261"),
            ("Adiós", "🫡", "#6B7C73"),
            ("Buenos días", "☀️", "#E9C46A"),
            ("Buenas noches", "🌙", "#264653"),
            ("Perdón", "🥺", "#E76F51"),
            ("Felicidades", "🥳", "#F4A261"),
        ],
    ),
    (
        "Humor",
        [
            ("Memes", "🎬", "#9B5DE5"),
            ("Humor absurdo", "🤪", "#F4A261"),
            ("Humor negro", "💀", "#2B2D42"),
            ("Troll", "🧌", "#168C69"),
            ("Bromas", "🤡", "#E63946"),
            ("Humor adulto", "🌶️", "#DC4848"),
        ],
    ),
    (
        "Temáticas",
        [
            ("Animales", "🐱", "#F4A261"),
            ("Gatos", "🐈", "#F4A261"),
            ("Perros", "🐶", "#E76F51"),
            ("Deportes", "🏅", "#168C69"),
            ("Fútbol", "⚽", "#168C69"),
            ("Blood Bowl", "🏈", "#8D0801"),
            ("Videojuegos", "🎮", "#7209B7"),
            ("Anime", "✨", "#F72585"),
            ("Cine", "🎞️", "#3A86FF"),
            ("Series", "📺", "#4361EE"),
            ("Dibujos animados", "🎨", "#FFBE0B"),
            ("Cultura popular", "🌟", "#FB5607"),
            ("Trabajo", "💼", "#4A5759"),
            ("Familia", "🏡", "#2A9D8F"),
            ("Amigos", "🫂", "#168C69"),
            ("Navidad", "🎄", "#075E54"),
            ("Comida", "🍕", "#F4A261"),
        ],
    ),
    (
        "Otros",
        [
            ("Stickers con texto", "💬", "#3A86FF"),
            ("Stickers animados", "🎞️", "#168C69"),
            ("Sin clasificar", "✨", "#6B7C73"),
            ("Pendientes de revisión", "⏳", "#F4A261"),
        ],
    ),
]

DEFAULT_SMART_COLLECTIONS: list[tuple[str, str, dict]] = [
    ("Últimos importados", "clock", {"sort": "imported_at_desc", "limit_days": 7}),
    ("Favoritos", "star", {"is_favorite": True}),
    ("Sin clasificar", "sparkles", {"unclassified": True}),
    ("Pendientes de revisión", "eye", {"review_status": "pending"}),
    ("Stickers animados", "film", {"is_animated": True}),
    ("Stickers con texto", "type", {"has_ocr_text": True}),
    ("Duplicados potenciales", "copy", {"has_duplicates": True}),
]


def seed_defaults(db: Session) -> None:
    """Insert initial categories and smart collections if missing."""
    existing_slugs = {row[0] for row in db.query(Category.slug).all()}
    sort_idx = 0
    for group_name, items in DEFAULT_CATEGORIES:
        for name, icon, color in items:
            sort_idx += 1
            slug = slugify(name)
            if slug not in existing_slugs:
                db.add(
                    Category(
                        name=name,
                        slug=slug,
                        group_name=group_name,
                        icon=icon,
                        color=color,
                        sort_order=sort_idx,
                        is_system=True,
                    )
                )
                existing_slugs.add(slug)

    existing_sc = {row[0] for row in db.query(SmartCollection.name).all()}
    for name, icon, rules in DEFAULT_SMART_COLLECTIONS:
        if name not in existing_sc:
            db.add(
                SmartCollection(
                    name=name,
                    icon=icon,
                    rules_json=json.dumps(rules),
                    is_system=True,
                )
            )
    db.commit()
