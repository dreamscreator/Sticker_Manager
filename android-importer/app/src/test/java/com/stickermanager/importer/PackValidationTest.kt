package com.stickermanager.importer

import org.junit.Assert.*
import org.junit.Test

class PackValidationTest {
    @Test
    fun parseManifest_validJson_succeeds() {
        val json = """
            {
              "format_version": "1.0",
              "pack_id": "123",
              "identifier": "sm_123",
              "name": "Risas 01",
              "publisher": "Sticker Manager",
              "tray_image_file": "tray_icon.png",
              "animated_sticker_pack": false,
              "image_data_version": "1",
              "avoid_cache": false,
              "stickers": [
                {"image_file": "sticker_001.webp", "emojis": ["😂"]},
                {"image_file": "sticker_002.webp", "emojis": ["🤣"]},
                {"image_file": "sticker_003.webp", "emojis": ["😄"]}
              ]
            }
        """.trimIndent()
        val manifest = PackStorageManager.parseManifest(json)
        assertNotNull(manifest)
        assertEquals("Risas 01", manifest!!.name)
        assertEquals(3, manifest.stickers.size)
    }
}
