package com.solar.roi

import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Environment
import android.webkit.CookieManager
import android.webkit.MimeTypeMap
import android.webkit.URLUtil
import android.webkit.WebChromeClient.FileChooserParams
import android.widget.Toast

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

fun baixar(contexto: Context, url: String, disposicao: String?, tipo: String?) {
    val nome = URLUtil.guessFileName(url, disposicao, tipo)
    val pedido = DownloadManager.Request(Uri.parse(url))
        .setMimeType(tipo)
        .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
        .setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, nome)
    CookieManager.getInstance().getCookie(url)?.let { pedido.addRequestHeader("Cookie", it) }
    contexto.getSystemService(DownloadManager::class.java).enqueue(pedido)
    Toast.makeText(contexto, contexto.getString(R.string.baixando, nome), Toast.LENGTH_SHORT).show()
}
