package com.stickermanager.importer

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import coil.compose.AsyncImage
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.File

class MainActivity : ComponentActivity() {
    private lateinit var storage: PackStorageManager

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        storage = PackStorageManager(this)
        val initialUri = extractIncomingZipUri(intent)

        setContent {
            MaterialTheme(
                colorScheme = darkColorScheme(
                    primary = Color(0xFF168C69),
                    background = Color(0xFF101714),
                    surface = Color(0xFF19231E),
                    onPrimary = Color.White
                )
            ) {
                ImporterScreen(storage = storage, initialZipUri = initialUri)
            }
        }
    }

    private fun extractIncomingZipUri(intent: Intent?): Uri? {
        return when (intent?.action) {
            Intent.ACTION_VIEW -> intent.data
            Intent.ACTION_SEND -> intent.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java)
            else -> null
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ImporterScreen(storage: PackStorageManager, initialZipUri: Uri?) {
    val context = androidx.compose.ui.platform.LocalContext.current
    val scope = rememberCoroutineScope()

    var packs by remember { mutableStateOf(storage.listInstalledPacks()) }
    var statusMessage by remember { mutableStateOf<String?>(null) }
    var packToDelete by remember { mutableStateOf<StickerPackManifest?>(null) }

    fun importUri(uri: Uri) {
        scope.launch {
            try {
                val manifest = withContext(Dispatchers.IO) {
                    context.contentResolver.openInputStream(uri)?.use { stream ->
                        storage.importFromZipStream(stream)
                    } ?: error("No se pudo abrir el archivo.")
                }
                packs = storage.listInstalledPacks()
                statusMessage = "Paquete '${manifest.name}' importado correctamente."
            } catch (e: Exception) {
                statusMessage = "Error al importar: ${e.message}"
            }
        }
    }

    LaunchedEffect(initialZipUri) {
        if (initialZipUri != null) importUri(initialZipUri)
    }

    val zipPicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) importUri(uri)
    }

    val qrLauncher = rememberLauncherForActivityResult(ScanContract()) { result ->
        val raw = result.contents ?: return@rememberLauncherForActivityResult
        scope.launch {
            try {
                val obj = JSONObject(raw)
                val url = obj.getString("url")
                val sha = obj.optString("sha256", "")
                val manifest = withContext(Dispatchers.IO) {
                    storage.downloadAndImportFromUrl(url, sha)
                }
                packs = storage.listInstalledPacks()
                statusMessage = "Descargado '${manifest.name}' por red local."
            } catch (e: Exception) {
                statusMessage = "Error en transferencia QR: ${e.message}"
            }
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Sticker Manager Importer", fontWeight = FontWeight.SemiBold) }
            )
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .padding(padding)
                .fillMaxSize()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(
                    onClick = { zipPicker.launch(arrayOf("application/zip", "application/octet-stream")) },
                    modifier = Modifier.weight(1f)
                ) {
                    Text("Importar ZIP")
                }
                OutlinedButton(
                    onClick = {
                        val opts = ScanOptions().apply {
                            setPrompt("Escanea el código QR de Sticker Manager en tu PC")
                            setBeepEnabled(false)
                        }
                        qrLauncher.launch(opts)
                    },
                    modifier = Modifier.weight(1f)
                ) {
                    Text("Escanear QR")
                }
            }

            if (statusMessage != null) {
                Card(colors = CardDefaults.cardColors(containerColor = Color(0xFF168C69).copy(alpha = 0.2f))) {
                    Text(statusMessage!!, modifier = Modifier.padding(12.dp), style = MaterialTheme.typography.bodySmall)
                }
            }

            if (packs.isEmpty()) {
                Text(
                    "No hay paquetes importados aún. Importa un ZIP generado desde Sticker Manager o escanea un código QR.",
                    color = Color.Gray
                )
            } else {
                LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    items(packs, key = { it.identifier }) { pack ->
                        PackCard(
                            pack = pack,
                            packDir = storage.getPackDir(pack.identifier),
                            onAddWhatsApp = { business ->
                                val res = WhatsAppIntegrator.addToWhatsApp(context, pack, business)
                                res.onFailure { statusMessage = it.message }
                            },
                            onDelete = { packToDelete = pack }
                        )
                    }
                }
            }
        }
    }

    if (packToDelete != null) {
        AlertDialog(
            onDismissRequest = { packToDelete = null },
            title = { Text("Eliminar paquete local") },
            text = {
                Text(
                    "Si eliminas '${packToDelete!!.name}' de esta aplicación, WhatsApp podría dejar de mostrar estos stickers o eliminarlos de tu bandeja según la caché del sistema."
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    storage.deletePack(packToDelete!!.identifier)
                    packs = storage.listInstalledPacks()
                    packToDelete = null
                }) { Text("Eliminar", color = Color(0xFFDC4848)) }
            },
            dismissButton = {
                TextButton(onClick = { packToDelete = null }) { Text("Cancelar") }
            }
        )
    }
}

@Composable
fun PackCard(
    pack: StickerPackManifest,
    packDir: File,
    onAddWhatsApp: (Boolean) -> Unit,
    onDelete: () -> Unit
) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                AsyncImage(
                    model = File(packDir, pack.trayImageFile),
                    contentDescription = pack.name,
                    modifier = Modifier.size(48.dp)
                )
                Column(modifier = Modifier.weight(1f)) {
                    Text(pack.name, fontWeight = FontWeight.SemiBold)
                    Text(
                        "${pack.publisher} · ${pack.stickers.size} stickers · ${if (pack.animatedStickerPack) "Animado" else "Estático"}",
                        style = MaterialTheme.typography.bodySmall,
                        color = Color.Gray
                    )
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(onClick = { onAddWhatsApp(false) }, modifier = Modifier.weight(1f)) {
                    Text("Añadir a WhatsApp")
                }
                OutlinedButton(onClick = { onAddWhatsApp(true) }) {
                    Text("Business")
                }
                TextButton(onClick = onDelete) {
                    Text("Eliminar", color = Color(0xFFDC4848))
                }
            }
        }
    }
}
