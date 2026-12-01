# Integración Android: Sticker Manager Importer

## Funcionamiento

El módulo `android-importer/` implementa un proyecto Android completo en Kotlin + Jetpack Compose basado en la integración oficial de stickers de WhatsApp (`https://github.com/WhatsApp/stickers`).

### Mecanismo oficial

- **`StickerContentProvider`**: Expone los metadatos y archivos WebP/PNG almacenados de forma persistente en `filesDir/sticker_packs/<identifier>/` mediante `AssetFileDescriptor`.
- **`WhatsAppIntegrator`**: Lanza el intent oficial `com.whatsapp.intent.action.ENABLE_STICKER_PACK` hacia `com.whatsapp` o `com.whatsapp.w4b` (WhatsApp Business).
- **Sin root**: No accede a bases de datos privadas ni modifica archivos internos de WhatsApp.

### Transferencia desde el ordenador

1. **Archivo ZIP (USB / Drive / Compartir)**: Abre el ZIP exportado desde Sticker Manager con la app Android.
2. **Red local + Código QR**: Activa `Permitir transferencias por red local (LAN)` en Configuración, genera el QR en la pestaña Paquetes y escanéalo desde la app Android. El token es de un solo uso y valida la integridad SHA-256.

### Compilación

Abre la carpeta `android-importer/` en **Android Studio** o ejecuta con Gradle:

```bash
./gradlew assembleDebug
```

Para generar un APK firmado de producción, utiliza **Build → Generate Signed Bundle / APK** en Android Studio con tu propio keystore (no se incluyen claves de firma en el repositorio).
