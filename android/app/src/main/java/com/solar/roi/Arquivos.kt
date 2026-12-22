package com.solar.roi

import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.MediaStore
import android.util.Base64
import android.webkit.MimeTypeMap
import android.webkit.WebChromeClient.FileChooserParams
import java.io.IOException

/** O Streamlit pede extensões (".pdf"); o seletor do Android só entende tipos MIME. */
fun intentParaEscolher(parametros: FileChooserParams): Intent {
    val tipos = parametros.acceptTypes.flatMap { it.split(",") }.map { it.trim() }.mapNotNull {
        if (it.startsWith(".")) MimeTypeMap.getSingleton().getMimeTypeFromExtension(it.drop(1).lowercase()) else it.ifEmpty { null }
    }.distinct()
    return Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
        .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, parametros.mode == FileChooserParams.MODE_OPEN_MULTIPLE)
        .apply { if (tipos.isNotEmpty()) putExtra(Intent.EXTRA_MIME_TYPES, tipos.toTypedArray()) }
}

fun arquivosEscolhidos(dados: Intent?): Array<Uri>? {
    val varios = dados?.clipData
    if (varios != null) return Array(varios.itemCount) { varios.getItemAt(it).uri }
    return dados?.data?.let { arrayOf(it) }
}

/** O WebView não salva os arquivos gerados na página; eles chegam em base64 e vão para a pasta Downloads. */
fun salvarEmDownloads(contexto: Context, nome: String, tipo: String, base64: String): Boolean {
    val dados = Base64.decode(base64, Base64.DEFAULT)
    val valores = ContentValues().apply {
        put(MediaStore.Downloads.DISPLAY_NAME, nome)
        if (tipo.isNotEmpty()) put(MediaStore.Downloads.MIME_TYPE, tipo)
    }
    return try {
        val destino = contexto.contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, valores) ?: return false
        contexto.contentResolver.openOutputStream(destino)?.use { it.write(dados) } != null
    } catch (_: IOException) {
        false
    }
}
