package com.solar.roi

import android.content.res.AssetManager
import android.util.Log
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import java.io.ByteArrayInputStream
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/** Endereço reservado pelo Android para conteúdo do próprio app: nada sai do aparelho por ele. */
const val ENDERECO_DO_APP = "https://appassets.androidplatform.net/index.html"
private const val HOST_DO_APP = "appassets.androidplatform.net"
/** A ANEEL não libera chamadas vindas de uma página (CORS); o app busca por ela. */
private const val HOST_ANEEL = "dadosabertos.aneel.gov.br"
private const val TEMPO_LIMITE_MS = 20_000
private val CORS = mapOf("Access-Control-Allow-Origin" to "*", "Access-Control-Allow-Headers" to "*")

private val TIPOS = mapOf(
    "html" to "text/html", "js" to "text/javascript", "mjs" to "text/javascript", "css" to "text/css",
    "json" to "application/json", "wasm" to "application/wasm", "svg" to "image/svg+xml", "png" to "image/png",
    "woff2" to "font/woff2", "woff" to "font/woff", "ttf" to "font/ttf",
)

fun tipoDe(caminho: String) = TIPOS[caminho.substringAfterLast('.').lowercase()] ?: "application/octet-stream"

const val ETIQUETA = "SolarROI"

/** Devolve null para o que o WebView deve buscar na internet normalmente. */
fun responder(arquivos: AssetManager, pedido: WebResourceRequest): WebResourceResponse? = when (pedido.url.host) {
    HOST_DO_APP -> doApp(arquivos, pedido.url.path.orEmpty().trimStart('/'))
    HOST_ANEEL -> daAneel(pedido)
    else -> null
}

private fun doApp(arquivos: AssetManager, caminho: String): WebResourceResponse = try {
    WebResourceResponse(tipoDe(caminho), null, 200, "OK", CORS, arquivos.open(caminho))
} catch (_: IOException) {
    Log.w(ETIQUETA, "Arquivo pedido pela página não existe no app: $caminho")
    vazio(404, "Not Found")
}

private fun daAneel(pedido: WebResourceRequest): WebResourceResponse? {
    if (pedido.method == "OPTIONS") return vazio(200, "OK")
    if (pedido.method != "GET") return null
    return try {
        val conexao = URL(pedido.url.toString()).openConnection() as HttpURLConnection
        conexao.connectTimeout = TEMPO_LIMITE_MS
        conexao.readTimeout = TEMPO_LIMITE_MS
        val corpo = if (conexao.responseCode < 400) conexao.inputStream else conexao.errorStream
        WebResourceResponse(
            "application/json", "utf-8", conexao.responseCode, "Upstream", CORS,
            corpo ?: ByteArrayInputStream(ByteArray(0)),
        )
    } catch (_: IOException) {
        vazio(502, "Bad Gateway")
    }
}

/** O WebView recusa (e derruba o app) motivo de status com acento. */
private fun vazio(codigo: Int, motivo: String) =
    WebResourceResponse("text/plain", "utf-8", codigo, motivo, CORS, ByteArrayInputStream(ByteArray(0)))
