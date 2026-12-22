package com.solar.roi

import java.net.URI
import java.net.URISyntaxException

private const val PORTA_PADRAO = 8501

/** Aceita "192.168.0.10", "192.168.0.10:8501" ou a URL inteira; devolve a URL base ou null se não der para usar. */
fun normalizarEndereco(digitado: String): String? {
    val texto = digitado.trim()
    if (texto.isEmpty()) return null
    val uri = try {
        URI(if ("://" in texto) texto else "http://$texto")
    } catch (_: URISyntaxException) {
        return null
    }
    val host = uri.host ?: return null
    return when (uri.scheme) {
        "http" -> "http://$host:${if (uri.port > 0) uri.port else PORTA_PADRAO}"
        "https" -> if (uri.port > 0) "https://$host:${uri.port}" else "https://$host"
        else -> null
    }
}
