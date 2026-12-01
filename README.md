# Sticker Manager

**Sticker Manager** es una aplicación local-first para gestionar grandes colecciones de stickers de WhatsApp (100 a +20.000 stickers) desde tu ordenador Windows 11, Linux o WSL2, con clasificación automática por IA local, OCR, detección de duplicados en 3 niveles, editor no destructivo, exportación de paquetes compatibles con WhatsApp y una aplicación Android complementaria.

## Características principales

- **Importación masiva**: archivos individuales, múltiples, carpetas recursivas, arrastrar y soltar, archivos ZIP y carpetas copiadas desde Android.
- **Estáticos y animados**: soporte para WEBP (estático y animado), PNG, JPEG/JPG y GIF conservando los originales intactos.
- **IA local-first**: embeddings visuales/multimodales (OpenCLIP opcional + descriptor híbrido ligero incluido), OCR multilingüe (RapidOCR opcional: español, inglés, catalán/valenciano), clasificación multi-categoría con aprendizaje por feedback del usuario, y proveedores opcionales Ollama / OpenAI (con consentimiento explícito).
- **Detección de duplicados**: exactos (SHA-256), visuales (pHash/dHash) y variantes con texto diferente, con comparación lado a lado y fusión segura.
- **Buscador inteligente**: búsqueda híbrida con SQLite FTS5 + similitud semántica por embeddings.
- **Paquetes de WhatsApp**: validación de reglas oficiales (3–30 stickers, 512×512 WEBP, <100 KB estáticos, <500 KB animados, icono 96×96 PNG), auto-división de categorías y exportación ZIP versionada.
- **Android Importer**: app Kotlin + Jetpack Compose con `ContentProvider` oficial de WhatsApp y transferencia por red local mediante código QR de un solo uso.
- **Copias de seguridad**: respaldo consistente de SQLite + originales + miniaturas sin incluir secretos.

## Requisitos

- **Python 3.12+** (probado en Python 3.14.2)
- **Node.js 20+** y npm (probado en Node v24.11.0)
- **Android Studio / SDK** (solo para compilar `android-importer`)
- **Docker** (opcional, para despliegue en contenedores)

## Instalación rápida (Windows 11)

```powershell
.\scripts\install.ps1
```

Para instalar también las dependencias opcionales de IA pesada (RapidOCR + OpenCLIP):

```powershell
.\scripts\install.ps1 --with-ai
```

## Ejecución

```powershell
.\scripts\start.ps1
```

Esto inicia FastAPI (sirviendo la API y el frontend compilado de Angular) en `http://127.0.0.1:8000` y abre el navegador automáticamente. Para detener:

```powershell
.\scripts\stop.ps1
```

### Modo desarrollo (separado)

1. Backend:
   ```powershell
   cd backend
   .venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
   ```
2. Frontend:
   ```powershell
   cd frontend
   npm start
   ```

### Docker

```bash
docker compose up --build -d
```

## Importación desde Android (sin root)

Copia la carpeta de stickers de WhatsApp al PC e impórtala desde **+ Importar → Importar carpeta local**:

- **WhatsApp**: `Android/media/com.whatsapp/WhatsApp/Media/WhatsApp Stickers/`
- **WhatsApp Business**: `Android/media/com.whatsapp.w4b/WhatsApp Business/Media/WhatsApp Business Stickers/`

## Documentación adicional

- [Arquitectura](docs/ARCHITECTURE.md)
- [API REST](docs/API.md)
- [Modelos de IA](docs/AI_MODELS.md)
- [Integración Android](docs/ANDROID_INTEGRATION.md)
- [Guía de usuario](docs/USER_GUIDE.md)
- [Desarrollo](docs/DEVELOPMENT.md)
- [Seguridad y privacidad](docs/SECURITY.md)
- [Informe de pruebas](docs/TEST_REPORT.md)

## Licencias

El código del proyecto se distribuye bajo licencia MIT. Las dependencias utilizan sus respectivas licencias open-source (FastAPI/MIT, Angular/MIT, SQLAlchemy/MIT, Pillow/HPND, RapidOCR/Apache-2.0, OpenCLIP/MIT).
