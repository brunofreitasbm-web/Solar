package com.solar.roi

import android.annotation.SuppressLint
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.view.View
import android.view.WindowInsets
import android.webkit.CookieManager
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast

private const val PEDIDO_ARQUIVO = 1
private const val ACAO_TROCAR_CONEXAO = "com.solar.roi.TROCAR_CONEXAO"
private const val COOKIE_CODIGO = "solar_codigo"
private const val VALIDADE_COOKIE_S = 31_536_000

/** Janela para o Solar que roda no PC: pede o endereço uma vez e depois abre direto. */
class MainActivity : Activity() {
    private lateinit var conexao: Conexao
    private lateinit var web: WebView
    private lateinit var paineis: List<View>
    private var escolhaPendente: ValueCallback<Array<Uri>>? = null
    private var falhou = false

    override fun onCreate(estado: Bundle?) {
        super.onCreate(estado)
        setContentView(R.layout.principal)
        conexao = Conexao(this)
        web = findViewById(R.id.web)
        // Tipo explícito: sem ele o Kotlin infere um array de WebView e o app fecha ao guardar os outros painéis.
        paineis = listOf(R.id.web, R.id.abrindo, R.id.erro, R.id.conexao).map { findViewById<View>(it) }
        respeitarBarrasDoSistema()
        configurarWeb()
        findViewById<Button>(R.id.conectar).setOnClickListener { conectar() }
        findViewById<Button>(R.id.tentar).setOnClickListener { abrir() }
        findViewById<Button>(R.id.trocar).setOnClickListener { pedirConexao() }
        decidirTela(intent)
    }

    override fun onNewIntent(novo: Intent) {
        super.onNewIntent(novo)
        if (novo.action == ACAO_TROCAR_CONEXAO) pedirConexao()
    }

    private fun decidirTela(origem: Intent) =
        if (!conexao.configurada || origem.action == ACAO_TROCAR_CONEXAO) pedirConexao() else abrir()

    private fun mostrar(id: Int) = paineis.forEach { it.visibility = if (it.id == id) View.VISIBLE else View.GONE }

    private fun pedirConexao() {
        findViewById<EditText>(R.id.endereco).setText(conexao.url.removePrefix("http://"))
        findViewById<EditText>(R.id.codigo).setText(conexao.codigo)
        mostrar(R.id.conexao)
    }

    private fun conectar() {
        val campoEndereco = findViewById<EditText>(R.id.endereco)
        val campoCodigo = findViewById<EditText>(R.id.codigo)
        val url = normalizarEndereco(campoEndereco.text.toString())
        val codigo = campoCodigo.text.toString().trim().uppercase()
        if (url == null) {
            campoEndereco.error = getString(R.string.endereco_invalido)
        } else if (!codigo.all { it.isLetterOrDigit() } || codigo.isEmpty()) {
            campoCodigo.error = getString(R.string.codigo_vazio)
        } else {
            conexao.salvar(url, codigo)
            abrir()
        }
    }

    private fun abrir() {
        falhou = false
        mostrar(R.id.abrindo)
        CookieManager.getInstance().setCookie(
            conexao.url, "$COOKIE_CODIGO=${conexao.codigo}; Path=/; Max-Age=$VALIDADE_COOKIE_S; HttpOnly; SameSite=Strict",
        )
        web.loadUrl(conexao.url)
    }

    private fun mostrarErro() {
        falhou = true
        findViewById<TextView>(R.id.erro_passos).text = getString(R.string.erro_passos, conexao.url.substringAfter("://"))
        mostrar(R.id.erro)
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun configurarWeb() {
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.setBackgroundColor(getColor(R.color.fundo))
        web.webViewClient = ClienteWeb()
        web.webChromeClient = SeletorDeArquivos()
        web.setDownloadListener { url, _, disposicao, tipo, _ -> baixar(this, url, disposicao, tipo) }
    }

    private inner class ClienteWeb : WebViewClient() {
        override fun shouldOverrideUrlLoading(view: WebView, pedido: WebResourceRequest): Boolean {
            if (pedido.url.host == Uri.parse(conexao.url).host) return false
            abrirFora(pedido.url)
            return true
        }

        override fun onPageFinished(view: WebView, url: String) {
            if (falhou) return
            mostrar(R.id.web)
        }

        override fun onReceivedError(view: WebView, pedido: WebResourceRequest, erro: WebResourceError) {
            if (pedido.isForMainFrame) mostrarErro()
        }
    }

    private inner class SeletorDeArquivos : WebChromeClient() {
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
        if (web.visibility == View.VISIBLE && web.canGoBack()) web.goBack()
        else @Suppress("DEPRECATION") super.onBackPressed()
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
