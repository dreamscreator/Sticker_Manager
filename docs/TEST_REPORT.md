# Informe Real de Pruebas — Sticker Manager

Fecha de ejecución: 2026-12-01  
Entorno: Windows 11, Python 3.14.2, Node.js v24.11.0, npm 11.6.1.

## 1. Backend (`pytest`)

Comando ejecutado:
```powershell
cd backend
.venv\Scripts\python.exe -m pytest -v -s
```

Resultado: **8 passed, 1 warning in 14.16s**

Pruebas verificadas:
1. `test_health_and_seeded_categories`: PASSED — Salud de la API y creación de >50 categorías iniciales (`risas`, `blood-bowl`, `gatos`, etc.).
2. `test_import_static_animated_and_exact_duplicate`: PASSED — Importación de PNG estático, WEBP animado (4 frames) y detección de duplicado exacto por SHA-256.
3. `test_security_rejects_fake_image_and_zip_slip`: PASSED — Rechazo de archivo de texto disfrazado de PNG y bloqueo de entrada `../../evil.png` (ZIP Slip).
4. `test_visual_duplicate_detection_and_merge`: PASSED — Detección visual por pHash/dHash y fusión conservando metadatos.
5. `test_categories_tags_search_and_feedback`: PASSED — Asignación de categorías, etiquetas, registro de feedback y búsqueda híbrida FTS5.
6. `test_pack_validation_auto_split_export_and_qr_transfer`: PASSED — Validación de mínimo 3 stickers, exportación ZIP con `manifest.json` + `tray_icon.png` + `sticker_001.webp`, generación de QR y caducidad tras 1 uso (HTTP 410 en segundo intento).
7. `test_non_destructive_editor_and_backup_restore`: PASSED — Editor no destructivo creando nuevo sticker + copia de seguridad y restauración completa.
8. `test_performance_benchmark_100_stickers`: PASSED — Métricas reales medidas con 100 stickers sintéticos:
   - Importación + miniaturas + FTS5: **1.690 s**
   - Listado paginado (60 items): **0.030 s**
   - Búsqueda híbrida: **0.038 s**
   - Escaneo de duplicados visuales (pHash/dHash): **0.078 s**

## 2. Frontend (`ng build`)

Comando ejecutado:
```powershell
cd frontend
npm run build
```

Resultado: **Compilación de producción exitosa en 3.140 s** (`dist/sticker-manager`, 389.02 kB initial total).

## 3. Pruebas no ejecutadas en este entorno

- **Playwright E2E (`e2e/`)**: Suite creada (`e2e/tests/sticker-manager.spec.ts`), pendiente de instalar navegadores Playwright y ejecutar contra servidor en vivo.
- **Android (`android-importer/`)**: Código fuente y test unitario `PackValidationTest.kt` creados; no compilado con Gradle porque `gradle` CLI no está en el `PATH` del sistema, ni probado en dispositivo físico con WhatsApp.
