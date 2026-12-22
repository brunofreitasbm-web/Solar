package com.solar.roi

import android.view.View
import android.webkit.WebView
import android.widget.Button
import android.widget.EditText
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [29, 34, 35])
class AberturaTest {
    private val controle = Robolectric.buildActivity(MainActivity::class.java)

    private fun abrirApp() = controle.setup().get()

    private fun MainActivity.telaVisivel() =
        listOf(R.id.web, R.id.abrindo, R.id.erro, R.id.conexao).single { findViewById<View>(it).visibility == View.VISIBLE }

    @Test
    fun primeiraAberturaPedeAConexao() {
        assertEquals(R.id.conexao, abrirApp().telaVisivel())
    }

    @Test
    fun conectarCarregaOEnderecoDoPc() {
        val app = abrirApp()
        app.findViewById<EditText>(R.id.endereco).setText("192.168.0.10")
        app.findViewById<EditText>(R.id.codigo).setText("abcdefgh")
        app.findViewById<Button>(R.id.conectar).performClick()
        assertEquals(R.id.abrindo, app.telaVisivel())
        assertEquals("http://192.168.0.10:8501", shadowOf(app.findViewById<WebView>(R.id.web)).lastLoadedUrl)
    }

    @Test
    fun comConexaoSalvaAbreDireto() {
        Conexao(RuntimeEnvironment.getApplication()).salvar("http://192.168.0.10:8501", "ABCDEFGH")
        assertEquals(R.id.abrindo, abrirApp().telaVisivel())
    }
}
