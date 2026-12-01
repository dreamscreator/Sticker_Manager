# Modelos de IA y Procesamiento Local

## Arquitectura modular

Sticker Manager está diseñado para arrancar al instante **sin bloquearse por descargas de modelos** y funcionar en equipos Windows 11 con 16 GB de RAM y CPU Ryzen (con aceleración CUDA opcional si hay GPU NVIDIA compatible).

### Motores soportados

1. **Embeddings y clasificación**:
   - **Modo ligero incluido**: Descriptor híbrido determinista de 512 dimensiones (estadísticas espaciales de color + histogramas + n-gramas de texto) + reglas multilingües + aprendizaje k-NN a partir de correcciones manuales (`ClassificationFeedback`).
   - **OpenCLIP (`open_clip_torch`, `ViT-B-32`)**: Opcional mediante `requirements-ai.txt`. Habilita búsqueda semántica multimodal y clasificación zero-shot avanzada.
2. **OCR**:
   - **RapidOCR (`rapidocr-onnxruntime`)**: Opcional vía ONNX Runtime (sin requerir PyTorch), compatible con español, inglés y catalán/valenciano, con muestreo de fotogramas en stickers animados.
3. **Similitud perceptual**:
   - **ImageHash** (`pHash`, `dHash`, `aHash`) incluido por defecto.
4. **Proveedores externos opcionales**:
   - **Ollama** (local en `127.0.0.1:11434`).
   - **OpenAI API** (requiere clave en `.env` y consentimiento explícito en Configuración).
