package com.solar.roi

import android.annotation.SuppressLint
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.util.Log
import android.webkit.ConsoleMessage
import android.view.View
import android.view.WindowInsets
import android.webkit.JavascriptInterface
import android.webkit.RenderProcessGoneDetail
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast

private const val PEDIDO_ARQUIVO = 1
private const val ETIQUETA = "SolarROI"
/** Se o "pronto" nunca chegar, a tela de abertura sai para não esconder a mensagem de erro da página. */
private const val ESPERA_MAXIMA_MS = 90_000L

/** O Solar inteiro (Python, Streamlit e dados) roda dentro desta janela; nada depende de um computador. */
class MainActivity : Activity() {
    private lateinit var web: WebView
    private var escolhaPendente: ValueCallback<Array<Uri>>? = null

    override fun onCreate(estado: Bundle?) {
        super.onCreate(estado)
        setContentView(R.layout.principal)
        web = findViewById(R.id.web)
        respeitarBarrasDoSistema()
        configurarWeb()
        web.loadUrl(ENDERECO_DO_APP)
        web.postDelayed(::esconderAbertura, ESPERA_MAXIMA_MS)
    }

    private fun esconderAbertura() {
        findViewById<View>(R.id.abrindo).visibility = View.GONE
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun configurarWeb() {
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.setBackgroundColor(getColor(R.color.fundo))
        web.addJavascriptInterface(Ponte(), "SolarAndroid")
        web.webViewClient = ClienteWeb()
        web.webChromeClient = SeletorDeArquivos()
    }

    /** O que a página pede ao Android. Os métodos chegam numa thread do WebView, não na da tela. */
    private inner class Ponte {
        @JavascriptInterface
        fun pronto() {
            Log.i(ETIQUETA, "pronto")
            runOnUiThread(::esconderAbertura)
        }

        @JavascriptInterface
        fun salvar(nome: String, tipo: String, base64: String) {
            val salvo = salvarEmDownloads(this@MainActivity, nome, tipo, base64)
            val aviso = if (salvo) getString(R.string.salvo, nome) else getString(R.string.nao_salvou, nome)
            runOnUiThread { Toast.makeText(this@MainActivity, aviso, Toast.LENGTH_LONG).show() }
        }
    }

    private inner class ClienteWeb : WebViewClient() {
        override fun shouldInterceptRequest(view: WebView, pedido: WebResourceRequest) = responder(assets, pedido)

        override fun shouldOverrideUrlLoading(view: WebView, pedido: WebResourceRequest): Boolean {
            if (pedido.url.host == Uri.parse(ENDERECO_DO_APP).host) return false
            abrirFora(pedido.url)
            return true
        }

        /** O Android pode encerrar o processo da página por falta de memória; sem isto o app fecharia junto. */
        override fun onRenderProcessGone(view: WebView, detalhe: RenderProcessGoneDetail): Boolean {
            recreate()
            return true
        }
    }

    private inner class SeletorDeArquivos : WebChromeClient() {
        /** Erros da página vão para o logcat: é onde o teste do emulador mostra por que o app não abriu. */
        override fun onConsoleMessage(mensagem: ConsoleMessage): Boolean {
            if (mensagem.messageLevel() == ConsoleMessage.MessageLevel.ERROR) Log.w(ETIQUETA, mensagem.message())
            return true
        }

        override fun onShowFileChooser(view: WebView, retorno: ValueCallback<Array<Uri>>, parametros: FileChooserParams): Boolean {
            escolhaPendente?.onReceiveValue(null)
            escolhaPendente = retorno
            startActivityForResult(intentParaEscolher(parametros), PEDIDO_ARQUIVO)
            return true
        }
    }

    private fun abrirFora(destino: Uri) = try {
        startActivity(Intent(Intent.ACTION_VIEW, destino))
    } catch (_: ActivityNotFoundException) {
        Toast.makeText(this, R.string.sem_app, Toast.LENGTH_SHORT).show()
    }

    @Deprecated("Sem androidx, este é o retorno disponível na Activity do sistema")
    override fun onActivityResult(pedido: Int, resultado: Int, dados: Intent?) {
        if (pedido != PEDIDO_ARQUIVO) return
        escolhaPendente?.onReceiveValue(if (resultado == RESULT_OK) arquivosEscolhidos(dados) else null)
        escolhaPendente = null
    }

    @Deprecated("O voltar preditivo exigiria API 33; o app aceita a partir da 29")
    override fun onBackPressed() {
        if (web.canGoBack()) web.goBack() else @Suppress("DEPRECATION") super.onBackPressed()
    }

    override fun onDestroy() {
        web.destroy()
        super.onDestroy()
    }

    /** No Android 15 a janela vai de borda a borda; sem isto o app ficaria sob as barras e o teclado. */
    private fun respeitarBarrasDoSistema() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return
        findViewById<View>(R.id.raiz).setOnApplyWindowInsetsListener { raiz, insets ->
            val bordas = insets.getInsets(
                WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout() or WindowInsets.Type.ime(),
            )
            raiz.setPadding(bordas.left, bordas.top, bordas.right, bordas.bottom)
            WindowInsets.CONSUMED
        }
    }
}
