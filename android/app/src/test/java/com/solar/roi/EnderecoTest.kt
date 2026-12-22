package com.solar.roi

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class EnderecoTest {
    @Test fun completaEsquemaEPorta() {
        assertEquals("http://192.168.0.10:8501", normalizarEndereco(" 192.168.0.10 "))
        assertEquals("http://192.168.0.10:8502", normalizarEndereco("192.168.0.10:8502"))
        assertEquals("http://meu-pc.local:8501", normalizarEndereco("http://meu-pc.local/"))
    }

    @Test fun httpsNaoGanhaPorta() {
        assertEquals("https://solar.exemplo.com", normalizarEndereco("https://solar.exemplo.com/dashboard"))
    }

    @Test fun recusaOQueNaoEEndereco() {
        for (ruim in listOf("", "  ", "meu pc", "javascript://x", "http://")) assertNull(ruim, normalizarEndereco(ruim))
    }
}
