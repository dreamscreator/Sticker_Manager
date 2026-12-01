package com.stickermanager.importer

import android.content.Context
import org.json.JSONObject
import java.io.File
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.util.zip.ZipInputStream

class PackStorageManager(private val context: Context) {

    private val packsRoot: File
        get() = File(context.filesDir, "sticker_packs").apply { mkdirs() }

    fun listInstalledPacks(): List<StickerPackManifest> {
        val dirs = packsRoot.listFiles { f -> f.isDirectory } ?: return emptyList()
        return dirs.mapNotNull { dir ->
            val manifestFile = File(dir, "manifest.json")
            if (manifestFile.exists()) parseManifest(manifestFile.readText()) else null
        }.sortedBy { it.name.lowercase() }
    }

    fun getPackDir(identifier: String): File = File(packsRoot, identifier)

    fun importFromZipStream(input: InputStream, expectedSha256: String? = null): StickerPackManifest {
        val rawBytes = input.readBytes()
        if (!expectedSha256.isNullOrBlank()) {
            val actual = sha256Hex(rawBytes)
            require(actual.equals(expectedSha256, ignoreCase = true)) {
                "La verificación SHA-256 falló. Archivo corrupto o alterado."
            }
        }

        val tempDir = File(context.cacheDir, "import_${System.currentTimeMillis()}").apply { mkdirs() }
        try {
            ZipInputStream(rawBytes.inputStream()).use { zis ->
                var entry = zis.nextEntry
                while (entry != null) {
                    if (!entry.isDirectory) {
                        val outFile = File(tempDir, entry.name)
                        // ZIP Slip prevention
                        val canonicalDest = tempDir.canonicalPath
                        val canonicalOut = outFile.canonicalPath
                        require(canonicalOut.startsWith(canonicalDest + File.separator)) {
                            "ZIP Slip detectado en entrada: ${entry.name}"
                        }
                        outFile.parentFile?.mkdirs()
                        outFile.outputStream().use { out -> zis.copyTo(out) }
                    }
                    zis.closeEntry()
                    entry = zis.nextEntry
                }
            }

            val manifestFile = File(tempDir, "manifest.json")
            require(manifestFile.exists()) { "El archivo ZIP no contiene manifest.json válido." }
            val manifest = parseManifest(manifestFile.readText())
                ?: error("manifest.json malformado.")

            val validation = validateExtractedPack(tempDir, manifest)
            require(validation.isValid) { validation.errors.joinToString("\n") }

            val targetDir = getPackDir(manifest.identifier)
            if (targetDir.exists()) targetDir.deleteRecursively()
            tempDir.copyRecursively(targetDir, overwrite = true)
            return manifest
        } finally {
            tempDir.deleteRecursively()
        }
    }

    fun downloadAndImportFromUrl(urlStr: String, expectedSha256: String?): StickerPackManifest {
        val conn = (URL(urlStr).openConnection() as HttpURLConnection).apply {
            connectTimeout = 10_000
            readTimeout = 20_000
        }
        conn.inputStream.use { stream ->
            return importFromZipStream(stream, expectedSha256)
        }
    }

    fun deletePack(identifier: String) {
        val dir = getPackDir(identifier)
        if (dir.exists()) dir.deleteRecursively()
    }

    companion object {
        fun parseManifest(jsonStr: String): StickerPackManifest? = try {
            val obj = JSONObject(jsonStr)
            val arr = obj.getJSONArray("stickers")
            val stickers = buildList {
                for (i in 0 until arr.length()) {
                    val s = arr.getJSONObject(i)
                    val emojisArr = s.optJSONArray("emojis")
                    val emojis = buildList {
                        if (emojisArr != null) {
                            for (j in 0 until emojisArr.length()) add(emojisArr.getString(j))
                        }
                    }.ifEmpty { listOf("😀") }
                    add(
                        StickerItem(
                            imageFile = s.getString("image_file"),
                            emojis = emojis,
                            sizeBytes = s.optLong("size_bytes", 0L)
                        )
                    )
                }
            }
            StickerPackManifest(
                formatVersion = obj.optString("format_version", "1.0"),
                packId = obj.optString("pack_id", ""),
                identifier = obj.getString("identifier"),
                name = obj.getString("name"),
                publisher = obj.optString("publisher", "Sticker Manager"),
                trayImageFile = obj.optString("tray_image_file", "tray_icon.png"),
                animatedStickerPack = obj.optBoolean("animated_sticker_pack", false),
                imageDataVersion = obj.optString("image_data_version", "1"),
                avoidCache = obj.optBoolean("avoid_cache", false),
                stickers = stickers
            )
        } catch (_: Exception) {
            null
        }

        fun validateExtractedPack(dir: File, manifest: StickerPackManifest): PackValidationResult {
            val errors = mutableListOf<String>()
            if (manifest.stickers.size < 3 || manifest.stickers.size > 30) {
                errors.add("El paquete debe tener entre 3 y 30 stickers (tiene ${manifest.stickers.size}).")
            }
            val tray = File(dir, manifest.trayImageFile)
            if (!tray.exists()) {
                errors.add("Falta el icono del paquete: ${manifest.trayImageFile}")
            }
            val maxBytes = if (manifest.animatedStickerPack) 500 * 1024L else 100 * 1024L
            for (s in manifest.stickers) {
                val f = File(dir, "stickers/${s.imageFile}")
                if (!f.exists()) {
                    errors.add("Falta el archivo de sticker: ${s.imageFile}")
                } else if (f.length() >= maxBytes) {
                    errors.add("${s.imageFile} supera el límite de tamaño de WhatsApp.")
                }
            }
            return PackValidationResult(errors.isEmpty(), errors)
        }

        fun sha256Hex(bytes: ByteArray): String {
            val digest = MessageDigest.getInstance("SHA-256").digest(bytes)
            return digest.joinToString("") { "%02x".format(it) }
        }
    }
}
