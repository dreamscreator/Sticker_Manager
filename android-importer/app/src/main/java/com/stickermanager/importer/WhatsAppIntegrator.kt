package com.stickermanager.importer

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent

object WhatsAppIntegrator {
    private const val ACTION_ENABLE_PACK = "com.whatsapp.intent.action.ENABLE_STICKER_PACK"
    private const val EXTRA_PACK_ID = "sticker_pack_id"
    private const val EXTRA_AUTHORITY = "sticker_pack_authority"
    private const val EXTRA_PACK_NAME = "sticker_pack_name"

    fun addToWhatsApp(context: Context, pack: StickerPackManifest, business: Boolean = false): Result<Unit> {
        val targetPackage = if (business) "com.whatsapp.w4b" else "com.whatsapp"
        val intent = Intent(ACTION_ENABLE_PACK).apply {
            putExtra(EXTRA_PACK_ID, pack.identifier)
            putExtra(EXTRA_AUTHORITY, BuildConfig.CONTENT_PROVIDER_AUTHORITY)
            putExtra(EXTRA_PACK_NAME, pack.name)
            setPackage(targetPackage)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        return try {
            context.startActivity(intent)
            Result.success(Unit)
        } catch (e: ActivityNotFoundException) {
            Result.failure(
                IllegalStateException(
                    if (business) "WhatsApp Business no está instalado o no soporta paquetes externos."
                    else "WhatsApp no está instalado en este dispositivo."
                )
            )
        }
    }
}
