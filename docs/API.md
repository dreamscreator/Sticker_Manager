# Documentación de la API REST

La especificación OpenAPI interactiva está disponible en `/docs` y `/openapi.json` cuando el backend está en ejecución.

## Endpoints principales

- `GET /api/health`: Estado del servidor.
- `GET /api/stickers`: Listado paginado con filtros (`category_id`, `tag`, `format`, `is_animated`, `is_favorite`, `review_status`, `unclassified`, `only_deleted`).
- `POST /api/stickers/import`: Importación multipart de imágenes y archivos ZIP.
- `POST /api/stickers/import-folder`: Importación recursiva desde carpeta local.
- `POST /api/stickers/search`: Búsqueda híbrida (SQLite FTS5 + embeddings semánticos).
- `PATCH /api/stickers/{id}`: Edición de nombre, favorito, OCR, categorías y etiquetas (registra `ClassificationFeedback`).
- `POST /api/stickers/{id}/edit`: Editor no destructivo (crea un nuevo sticker).
- `POST /api/stickers/bulk-update` & `POST /api/stickers/bulk-delete`: Operaciones masivas.
- `GET/POST/PATCH/DELETE /api/categories` & `POST /api/categories/merge`: Gestión de categorías.
- `GET/POST /api/tags` & `GET/POST /api/smart-collections`: Etiquetas y colecciones inteligentes.
- `GET/POST/PATCH/DELETE /api/packs`: Gestión de paquetes WhatsApp.
- `POST /api/packs/auto-split`: División automática de una categoría en paquetes de 3–30 stickers.
- `POST /api/packs/{id}/validate` & `POST /api/packs/{id}/export`: Validación y exportación ZIP.
- `GET /api/duplicates`, `POST /api/duplicates/scan`, `POST /api/duplicates/merge`: Detección y fusión de duplicados.
- `GET /api/jobs`, `POST /api/jobs/{id}/cancel`, `POST /api/jobs/{id}/retry`: Cola de trabajos.
- `WS /ws/jobs`: Progreso en tiempo real.
- `POST /api/transfers` & `GET /api/transfers/{token}`: Transferencia LAN por QR de un solo uso.
- `POST /api/backups/create` & `POST /api/backups/restore`: Copias de seguridad.
