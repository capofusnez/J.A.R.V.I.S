package it.capofusnez.ultron

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.webkit.GeolocationPermissions
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import java.io.ByteArrayInputStream
import java.io.IOException

/** Il guscio dell'app: una WebView che mostra la pagina di Ultron (cartella web/) e le dà microfono, voce e notifiche. */
class MainActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var ponte: Ponte

    companion object { const val HOST = "ultron.local" }

    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        web = WebView(this)
        web.setBackgroundColor(0xFF050B14.toInt())
        setContentView(web)
        with(web.settings) {
            javaScriptEnabled = true
            domStorageEnabled = true
            mediaPlaybackRequiresUserGesture = false
            allowFileAccess = false
            allowContentAccess = false
            textZoom = 100
        }
        ponte = Ponte(this, web)
        web.addJavascriptInterface(ponte, "UltronNativo")
        web.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(v: WebView, r: WebResourceRequest): WebResourceResponse? {
                val u = r.url
                if (u.host != HOST) return risposta(404, "text/plain", ByteArray(0))
                var p = u.path ?: "/"
                if (p == "/" || p.isEmpty()) p = "/index.html"
                if (p.startsWith("/api/")) return risposta(404, "text/plain", ByteArray(0))
                return try {
                    val dati = assets.open(p.removePrefix("/")).use { it.readBytes() }
                    risposta(200, tipo(p), dati)
                } catch (e: IOException) {
                    risposta(404, "text/plain", ByteArray(0))
                }
            }

            override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest): Boolean {
                if (r.url.host == HOST) return false
                try { startActivity(Intent(Intent.ACTION_VIEW, r.url)) } catch (_: Exception) {}
                return true
            }
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onGeolocationPermissionsShowPrompt(origin: String, cb: GeolocationPermissions.Callback) {
                if (checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED) {
                    cb.invoke(origin, true, false)
                } else {
                    requestPermissions(arrayOf(Manifest.permission.ACCESS_COARSE_LOCATION), 2)
                    cb.invoke(origin, false, false)
                }
            }
        }
        val chieste = mutableListOf(Manifest.permission.RECORD_AUDIO)
        if (Build.VERSION.SDK_INT >= 33) chieste.add(Manifest.permission.POST_NOTIFICATIONS)
        val mancanti = chieste.filter { checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED }
        if (mancanti.isNotEmpty()) requestPermissions(mancanti.toTypedArray(), 1)
        if (b == null) web.loadUrl("https://$HOST/") else web.restoreState(b)
    }

    private fun risposta(codice: Int, mime: String, dati: ByteArray) = WebResourceResponse(
        mime, "utf-8", codice, if (codice == 200) "OK" else "Not Found", mapOf("Cache-Control" to "no-cache"), ByteArrayInputStream(dati))

    private fun tipo(p: String) = when (p.substringAfterLast('.', "").lowercase()) {
        "html" -> "text/html"
        "js" -> "application/javascript"
        "css" -> "text/css"
        "png" -> "image/png"
        "ico" -> "image/x-icon"
        "svg" -> "image/svg+xml"
        "json" -> "application/json"
        else -> "application/octet-stream"
    }

    override fun onRequestPermissionsResult(codice: Int, permessi: Array<out String>, esiti: IntArray) {
        super.onRequestPermissionsResult(codice, permessi, esiti)
        val idx = permessi.indexOf(Manifest.permission.RECORD_AUDIO)
        if (idx >= 0 && esiti.getOrNull(idx) == PackageManager.PERMISSION_GRANTED) web.evaluateJavascript("window.UltronNativoPermesso&&UltronNativoPermesso()", null)
    }

    override fun onSaveInstanceState(o: Bundle) { super.onSaveInstanceState(o); web.saveState(o) }
    override fun onResume() { super.onResume(); web.onResume(); ponte.risveglio.inRipresa(); web.evaluateJavascript("window.UltronNativoRiprendi&&UltronNativoRiprendi()", null) }
    override fun onPause() { super.onPause(); ponte.risveglio.inPausa(); web.onPause() }
    override fun onDestroy() { ponte.chiudi(); web.destroy(); super.onDestroy() }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        // prima chiude le impostazioni se sono aperte, altrimenti manda l'app in secondo piano
        web.evaluateJavascript("(function(){var i=document.getElementById('imp');if(i&&!i.hidden){chiudiImp();return 1}return 0})()") {
            if (it != "1") moveTaskToBack(true)
        }
    }
}
