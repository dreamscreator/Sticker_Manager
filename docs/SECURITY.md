# Seguridad y Privacidad

Sticker Manager es **100% local-first**:
- **Sin telemetría ni publicidad**.
- **Enlace a localhost por defecto** (`HOST=127.0.0.1`). El acceso desde red local (LAN) para transferencias QR es explícito y opcional.
- **Validación estricta de archivos**: verificación por magic bytes (no por extensión) para WEBP, PNG, JPEG y GIF.
- **Protección contra Path Traversal y ZIP Slip**: todas las rutas extraídas de ZIP o copias de seguridad se resuelven y validan dentro del directorio destino.
- **Protección contra decompression bombs y ZIP bombs**: límites configurables (`MAX_IMAGE_PIXELS`, `MAX_ZIP_EXTRACT_SIZE_MB`, `MAX_UPLOAD_SIZE_MB`).
- **Secretos protegidos**: `OPENAI_API_KEY` permanece únicamente en el backend y nunca se expone al frontend ni en copias de seguridad. El envío a OpenAI requiere consentimiento explícito.
- **Tokens QR de un solo uso**: caducidad configurable (`TRANSFER_TOKEN_TTL_SECONDS`) e invalidación inmediata tras la primera descarga, con verificación SHA-256.
