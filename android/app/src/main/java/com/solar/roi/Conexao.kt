package com.solar.roi

import android.content.Context

/** Endereço do PC e código de acesso guardados neste celular. */
class Conexao(contexto: Context) {
    private val prefs = contexto.getSharedPreferences("conexao", Context.MODE_PRIVATE)

    val url: String get() = prefs.getString(URL, "").orEmpty()
    val codigo: String get() = prefs.getString(CODIGO, "").orEmpty()
    val configurada: Boolean get() = url.isNotEmpty()

    fun salvar(url: String, codigo: String) = prefs.edit().putString(URL, url).putString(CODIGO, codigo).apply()

    private companion object {
        const val URL = "url"
        const val CODIGO = "codigo"
    }
}
