# Arquitectura de Sticker Manager

## Visión general

Sticker Manager sigue una arquitectura **local-first** desacoplada en tres bloques:

1. **Frontend (`frontend/`)**: Angular 19, Standalone Components, Angular Signals, Tailwind CSS v4, Angular CDK Drag & Drop.
2. **Backend (`backend/`)**: FastAPI, Uvicorn, SQLAlchemy 2, Alembic, SQLite con modo WAL + índice FTS5, sistema de archivos local para originales/miniaturas/previews/exportaciones y cola persistente de trabajos con WebSocket (`/ws/jobs`).
3. **Android Importer (`android-importer/`)**: Aplicación Kotlin + Jetpack Compose que implementa `StickerContentProvider` siguiendo la especificación oficial de WhatsApp.

## Almacenamiento

- **Base de datos (`storage/sticker_manager.db`)**: Metadatos, relaciones N:M (categorías, etiquetas, paquetes), embeddings binarios (`LargeBinary`), grupos de duplicados, trabajos y tokens de transferencia. No almacena imágenes completas como BLOB.
- **Sistema de archivos (`storage/`)**:
  - `originals/`: Copias originales inmutables identificadas por UUID.
  - `thumbnails/`: Miniaturas WebP 256×256 para carga rápida en cuadrícula.
  - `previews/`: Vistas previas WebP 512×512.
  - `exports/`: Paquetes ZIP versionados, JSON y CSV.
  - `backups/`: Copias de seguridad completas.
  - `models/`: Caché local de modelos de IA.
