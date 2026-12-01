# Sticker Manager — Overview & Getting Started

---

## English

### What is Sticker Manager?

**Sticker Manager** is a **local-first** desktop web application (with a companion Android app) designed to organize, search, deduplicate, edit, and export large collections of WhatsApp stickers (from 100 to 20,000+ stickers) directly from your computer—with no mandatory cloud services, no telemetry, and no root required on your phone.

### Key Capabilities

- **Bulk Import (up to 10,000 files per batch)**: Import individual files, entire folders recursively, ZIP archives, or drag-and-drop directly into the browser (`WEBP`, animated `WEBP`, `PNG`, `JPEG`, `GIF`).
- **Local AI & OCR**: Automatic multi-category classification, text recognition inside stickers (Spanish, English, Catalan/Valencian), semantic search, and learning from your manual corrections.
- **3-Level Duplicate Detection**: Exact deduplication via SHA-256, visual similarity via perceptual hashing (`pHash`/`dHash`), and text-variant detection with side-by-side comparison.
- **Non-Destructive Editor**: Rotate, flip, adjust brightness/contrast, add borders, and add outlined text while keeping original files untouched.
- **WhatsApp Pack Builder & Exporter**: Validate official WhatsApp constraints (3–30 stickers, `512×512` WebP, `<100 KB` static / `<500 KB` animated, `96×96` PNG tray icon), auto-split large categories into valid packs, and export versioned ZIP packages.
- **Android Companion App (`android-importer/`)**: Import exported ZIPs via USB/Share or one-time LAN QR code, and add packs to WhatsApp or WhatsApp Business through the official `ContentProvider` integration.
- **Offline Backups**: Consistent SQLite + storage ZIP backup and restore (excluding API keys).

### Requirements

- **Python 3.12+** (tested on Python 3.14.2)
- **Node.js 20+** and **npm** (tested on Node v24.11.0)
- **Windows 11** (PowerShell scripts included), Linux, or WSL2
- **Docker** (optional, for containerized deployment)
- **Android Studio / Android SDK** (only if building the Android companion app)

### How to Set Up and Run (Windows 11)

1. **Install dependencies, run database migrations, and build the frontend:**
   ```powershell
   .\scripts\install.ps1
   ```
   *(Optional)* To also install heavy local AI models (RapidOCR + OpenCLIP):
   ```powershell
   .\scripts\install.ps1 --with-ai
   ```

2. **Start the application:**
   ```powershell
   .\scripts\start.ps1
   ```
   This launches the backend and serves the compiled web UI at `http://127.0.0.1:8000` and opens it in your browser.

3. **Stop the application:**
   ```powershell
   .\scripts\stop.ps1
   ```

### Alternative: Development Mode (Separate Processes)

- **Backend** (terminal 1):
  ```powershell
  cd backend
  .venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
  ```
- **Frontend** (terminal 2):
  ```powershell
  cd frontend
  npm start
  ```
  Then open `http://localhost:4200`.

### Alternative: Docker Compose

```bash
docker compose up --build -d
```

---

## Castellano

### ¿Para qué sirve Sticker Manager?

**Sticker Manager** es una aplicación **local-first** para ordenador (acompañada de una app Android complementaria) pensada para organizar, buscar, limpiar duplicados, editar y exportar grandes colecciones de stickers de WhatsApp (desde 100 hasta más de 20.000 stickers), manteniendo todos tus datos en tu equipo, sin telemetría, sin nube obligatoria y sin necesidad de root en el móvil.

### Funciones principales

- **Importación masiva (hasta 10.000 archivos por lote)**: Importa archivos sueltos, carpetas completas de forma recursiva, archivos ZIP o arrastrando y soltando sobre la interfaz (`WEBP`, `WEBP` animado, `PNG`, `JPEG`, `GIF`).
- **IA local y OCR**: Clasificación automática en múltiples categorías, reconocimiento de texto dentro de las imágenes (español, inglés, catalán/valenciano), búsqueda semántica y aprendizaje a partir de tus correcciones manuales.
- **Detección de duplicados en 3 niveles**: Duplicados exactos (SHA-256), similitud visual (`pHash`/`dHash`) y variantes con distinto texto, con comparador lado a lado y fusión segura.
- **Editor no destructivo**: Girar, voltear, ajustar brillo/contraste, añadir bordes y texto con contorno sin modificar nunca los archivos originales.
- **Gestión y exportación de paquetes de WhatsApp**: Validación de las reglas oficiales (3–30 stickers, `512×512` WebP, `<100 KB` estáticos / `<500 KB` animados, icono `96×96` PNG), división automática de categorías grandes y exportación en ZIP versionado.
- **App Android complementaria (`android-importer/`)**: Recibe los paquetes ZIP por USB/Compartir o mediante código QR en red local de un solo uso, y los añade a WhatsApp o WhatsApp Business mediante el `ContentProvider` oficial.
- **Copias de seguridad**: Respaldo y restauración completa de la base de datos SQLite e imágenes (sin incluir claves API).

### Requisitos

- **Python 3.12+** (probado en Python 3.14.2)
- **Node.js 20+** y **npm** (probado en Node v24.11.0)
- **Windows 11** (incluye scripts PowerShell), Linux o WSL2
- **Docker** (opcional, para despliegue en contenedores)
- **Android Studio / Android SDK** (solo si vas a compilar la app Android)

### Cómo instalar y poner en marcha (Windows 11)

1. **Instalar dependencias, ejecutar migraciones y compilar el frontend:**
   ```powershell
   .\scripts\install.ps1
   ```
   *(Opcional)* Si deseas instalar también las librerías locales de IA pesada (RapidOCR + OpenCLIP):
   ```powershell
   .\scripts\install.ps1 --with-ai
   ```

2. **Arrancar la aplicación:**
   ```powershell
   .\scripts\start.ps1
   ```
   Esto inicia el servidor en `http://127.0.0.1:8000` (API + interfaz web compilada) y abre el navegador automáticamente.

3. **Detener la aplicación:**
   ```powershell
   .\scripts\stop.ps1
   ```

### Alternativa: Modo desarrollo (por separado)

- **Backend** (terminal 1):
  ```powershell
  cd backend
  .venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
  ```
- **Frontend** (terminal 2):
  ```powershell
  cd frontend
  npm start
  ```
  Después abre `http://localhost:4200`.

### Alternativa: Docker Compose

```bash
docker compose up --build -d
```
