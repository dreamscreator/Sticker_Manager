package com.stickermanager.importer

import android.content.ContentProvider
import android.content.ContentValues
import android.content.UriMatcher
import android.content.res.AssetFileDescriptor
import android.database.Cursor
import android.database.MatrixCursor
import android.net.Uri
import android.os.ParcelFileDescriptor
import java.io.File

/**
 * Official WhatsApp Sticker ContentProvider following https://github.com/WhatsApp/stickers.
 */
class StickerContentProvider : ContentProvider() {

    private val matcher = UriMatcher(UriMatcher.NO_MATCH)
    private lateinit var storage: PackStorageManager

    override fun onCreate(): Boolean {
        val ctx = context ?: return false
        storage = PackStorageManager(ctx)
        val authority = BuildConfig.CONTENT_PROVIDER_AUTHORITY
        matcher.addURI(authority, METADATA, CODE_METADATA)
        matcher.addURI(authority, "$METADATA/*", CODE_METADATA_SINGLE)
        matcher.addURI(authority, "$STICKERS/*", CODE_STICKERS)
        matcher.addURI(authority, "$STICKERS_ASSET/*/*", CODE_STICKER_ASSET)
        return true
    }

    override fun query(
        uri: Uri,
        projection: Array<out String>?,
        selection: String?,
        selectionArgs: Array<out String>?,
        sortOrder: String?
    ): Cursor? {
        return when (matcher.match(uri)) {
            CODE_METADATA -> buildPacksCursor(storage.listInstalledPacks())
            CODE_METADATA_SINGLE -> {
                val id = uri.lastPathSegment ?: return null
                val packs = storage.listInstalledPacks().filter { it.identifier == id }
                buildPacksCursor(packs)
            }
            CODE_STICKERS -> {
                val id = uri.lastPathSegment ?: return null
                val pack = storage.listInstalledPacks().firstOrNull { it.identifier == id } ?: return null
                buildStickersCursor(pack)
            }
            else -> null
        }
    }

    override fun openAssetFile(uri: Uri, mode: String): AssetFileDescriptor? {
        if (matcher.match(uri) != CODE_STICKER_ASSET) return null
        val segments = uri.pathSegments
        if (segments.size < 3) return null
        val identifier = segments[1]
        val fileName = segments[2]

        val packDir = storage.getPackDir(identifier)
        val target = if (fileName == "tray_icon.png") {
            File(packDir, fileName)
        } else {
            File(packDir, "stickers/$fileName")
        }
        if (!target.canonicalPath.startsWith(packDir.canonicalPath) || !target.exists()) return null

        val pfd = ParcelFileDescriptor.open(target, ParcelFileDescriptor.MODE_READ_ONLY)
        return AssetFileDescriptor(pfd, 0, AssetFileDescriptor.UNKNOWN_LENGTH)
    }

    override fun getType(uri: Uri): String? = when (matcher.match(uri)) {
        CODE_METADATA -> "vnd.android.cursor.dir/vnd.${BuildConfig.CONTENT_PROVIDER_AUTHORITY}.$METADATA"
        CODE_METADATA_SINGLE -> "vnd.android.cursor.item/vnd.${BuildConfig.CONTENT_PROVIDER_AUTHORITY}.$METADATA"
        CODE_STICKERS -> "vnd.android.cursor.dir/vnd.${BuildConfig.CONTENT_PROVIDER_AUTHORITY}.$STICKERS"
        CODE_STICKER_ASSET -> if (uri.lastPathSegment?.endsWith(".png") == true) "image/png" else "image/webp"
        else -> null
    }

    override fun insert(uri: Uri, values: ContentValues?): Uri? = null
    override fun delete(uri: Uri, selection: String?, selectionArgs: Array<out String>?): Int = 0
    override fun update(uri: Uri, values: ContentValues?, selection: String?, selectionArgs: Array<out String>?): Int = 0

    private fun buildPacksCursor(packs: List<StickerPackManifest>): Cursor {
        val cols = arrayOf(
            "sticker_pack_identifier",
            "sticker_pack_name",
            "sticker_pack_publisher",
            "sticker_pack_icon",
            "android_play_store_link",
            "ios_app_download_link",
            "sticker_pack_publisher_email",
            "sticker_pack_publisher_website",
            "sticker_pack_privacy_policy_website",
            "sticker_pack_license_agreement_website",
            "image_data_version",
            "whatsapp_will_not_appear_as_option",
            "avoid_cache",
            "animated_sticker_pack"
        )
        val cursor = MatrixCursor(cols)
        for (p in packs) {
            cursor.addRow(
                arrayOf(
                    p.identifier,
                    p.name,
                    p.publisher,
                    p.trayImageFile,
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    p.imageDataVersion,
                    0,
                    if (p.avoidCache) 1 else 0,
                    if (p.animatedStickerPack) 1 else 0
                )
            )
        }
        return cursor
    }

    private fun buildStickersCursor(pack: StickerPackManifest): Cursor {
        val cursor = MatrixCursor(arrayOf("sticker_file_name", "sticker_emoji"))
        for (s in pack.stickers) {
            cursor.addRow(arrayOf(s.imageFile, s.emojis.joinToString(",")))
        }
        return cursor
    }

    companion object {
        const val METADATA = "metadata"
        const val STICKERS = "stickers"
        const val STICKERS_ASSET = "stickers_asset"
        private const val CODE_METADATA = 1
        private const val CODE_METADATA_SINGLE = 2
        private const val CODE_STICKERS = 3
        private const val CODE_STICKER_ASSET = 4
    }
}
