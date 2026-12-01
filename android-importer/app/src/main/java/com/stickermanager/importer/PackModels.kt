package com.stickermanager.importer

data class StickerItem(
    val imageFile: String,
    val emojis: List<String>,
    val sizeBytes: Long = 0L
)

data class StickerPackManifest(
    val formatVersion: String,
    val packId: String,
    val identifier: String,
    val name: String,
    val publisher: String,
    val trayImageFile: String,
    val animatedStickerPack: Boolean,
    val imageDataVersion: String,
    val avoidCache: Boolean,
    val stickers: List<StickerItem>
)

data class PackValidationResult(
    val isValid: Boolean,
    val errors: List<String>
)
