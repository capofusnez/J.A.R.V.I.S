package it.capofusnez.ultron

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.MediaRecorder
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.util.Base64
import android.webkit.JavascriptInterface
import android.webkit.WebView
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.util.Locale
import java.util.concurrent.Executors

/** Le funzioni del telefono che la pagina può usare: rete, microfono, voce, promemoria. La pagina le chiama come UltronNativo.xxx(). */
class Ponte(private val a: MainActivity, private val web: WebView) {
    private val main = Handler(Looper.getMainLooper())
    private val pool = Executors.newCachedThreadPool()
    private var sr: SpeechRecognizer? = null
    val risveglio = Risveglio(a) { js(it) }
    private var tts: TextToSpeech? = null
    private var ttsPronto = false
    private val inCoda = ArrayList<Triple<Int, String, Float>>()

    init {
        main.post {
            tts = TextToSpeech(a) { stato ->
                val t = tts
                if (stato != TextToSpeech.SUCCESS || t == null) { js("UltronNativoTts(0,'errore',0)"); return@TextToSpeech }
                t.language = Locale.ITALY
                t.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                    override fun onStart(id: String) {}
                    override fun onDone(id: String) { js("UltronNativoTts($id,'fine',0)") }
                    @Deprecated("Deprecated in Java")
                    override fun onError(id: String) { js("UltronNativoTts($id,'fine',0)") }
                    override fun onStop(id: String, interrotto: Boolean) { js("UltronNativoTts($id,'fine',0)") }
                    override fun onRangeStart(id: String, inizio: Int, fine: Int, frame: Int) { js("UltronNativoTts($id,'range',$inizio)") }
                })
                ttsPronto = true
                inCoda.forEach { parlaOra(it.first, it.second, it.third) }
                inCoda.clear()
            }
        }
    }

    private fun js(codice: String) { main.post { web.evaluateJavascript(codice, null) } }

    @JavascriptInterface fun versione(): String = BuildConfig.VERSION_NAME

    // ------------------------------------------------------------------------------------------- rete ---
    /** Chiamata HTTP fatta dal telefono (così non ci sono limiti CORS). Il risultato torna a UltronNativoHttp(id, stato, testo). */
    @JavascriptInterface
    fun http(id: Int, metodo: String, url: String, intestazioni: String, corpo: String, attesa: Int) {
        pool.execute {
            var stato: Int
            var testo: String
            try {
                val c = URL(url).openConnection() as HttpURLConnection
                c.requestMethod = metodo
                c.connectTimeout = 15000
                c.readTimeout = attesa.coerceIn(5, 90) * 1000
                val h = JSONObject(intestazioni)
                h.keys().forEach { c.setRequestProperty(it, h.getString(it)) }
                if (corpo.isNotEmpty()) { c.doOutput = true; c.outputStream.use { it.write(corpo.toByteArray()) } }
                stato = c.responseCode
                val s = if (stato >= 400) c.errorStream else c.inputStream
                testo = s?.bufferedReader()?.use { it.readText() } ?: ""
            } catch (e: Exception) {
                stato = 0
                testo = e.message ?: "errore di rete"
            }
            js("UltronNativoHttp($id,$stato,${JSONObject.quote(testo)})")
        }
    }

    @JavascriptInterface
    fun apri(url: String) {
        main.post { try { a.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) } catch (_: Exception) {} }
    }

    @JavascriptInterface
    fun sfida(verifier: String): String =
        Base64.encodeToString(MessageDigest.getInstance("SHA-256").digest(verifier.toByteArray()), Base64.URL_SAFE or Base64.NO_PADDING or Base64.NO_WRAP)

    // ---------------------------------------------------------------------------------------- microfono ---
    @JavascriptInterface
    fun ascolta() {
        main.post {
            if (a.checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) != android.content.pm.PackageManager.PERMISSION_GRANTED) {
                js("UltronNativoStt('errore','not-allowed')"); js("UltronNativoStt('fine','')"); return@post
            }
            if (!SpeechRecognizer.isRecognitionAvailable(a)) {
                js("UltronNativoStt('errore','service-not-allowed')"); js("UltronNativoStt('fine','')"); return@post
            }
            ferma()
            val r = SpeechRecognizer.createSpeechRecognizer(a)
            sr = r
            r.setRecognitionListener(object : RecognitionListener {
                override fun onReadyForSpeech(p: Bundle?) { js("UltronNativoStt('start','')") }
                override fun onBeginningOfSpeech() {}
                override fun onRmsChanged(v: Float) {}
                override fun onBufferReceived(b: ByteArray?) {}
                override fun onEndOfSpeech() {}
                override fun onEvent(t: Int, p: Bundle?) {}
                override fun onPartialResults(b: Bundle?) {
                    val t = b?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull() ?: return
                    js("UltronNativoStt('parziale',${JSONObject.quote(t)})")
                }
                override fun onResults(b: Bundle?) {
                    val t = b?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull() ?: ""
                    js("UltronNativoStt('finale',${JSONObject.quote(t)})"); js("UltronNativoStt('fine','')")
                }
                override fun onError(e: Int) {
                    val codice = when (e) {
                        SpeechRecognizer.ERROR_NO_MATCH, SpeechRecognizer.ERROR_SPEECH_TIMEOUT -> "no-speech"
                        // «permessi insufficienti» è davvero il microfono solo se Android lo nega all'app; altrimenti è il servizio vocale
                        SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS ->
                            if (a.checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) == android.content.pm.PackageManager.PERMISSION_GRANTED) "errore-9" else "not-allowed"
                        else -> "errore-$e"
                    }
                    js("UltronNativoStt('errore','$codice')"); js("UltronNativoStt('fine','')")
                }
            })
            val i = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE, "it-IT")
                .putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
                .putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
            silenziaSegnale()
            r.startListening(i)
        }
    }

    @JavascriptInterface fun chiediMicrofono() { main.post { a.requestPermissions(arrayOf(android.Manifest.permission.RECORD_AUDIO), 1) } }

    @JavascriptInterface fun fermaAscolto() { main.post { ferma() } }

    private fun ferma() {
        sr?.let { try { it.cancel(); it.destroy() } catch (_: Exception) {} }
        sr = null
    }

    /** Il «bip» di Android all'avvio del microfono si sente a ogni riascolto: lo copro per un attimo. */
    private fun silenziaSegnale() {
        try {
            val am = a.getSystemService(Context.AUDIO_SERVICE) as AudioManager
            val flussi = intArrayOf(AudioManager.STREAM_NOTIFICATION, AudioManager.STREAM_SYSTEM, AudioManager.STREAM_MUSIC)
            flussi.forEach { am.adjustStreamVolume(it, AudioManager.ADJUST_MUTE, 0) }
            main.postDelayed({ try { flussi.forEach { am.adjustStreamVolume(it, AudioManager.ADJUST_UNMUTE, 0) } } catch (_: Exception) {} }, 700)
        } catch (_: Exception) {}
    }

    // ------------------------------------------------------------------ microfono con Whisper di Groq ---
    @Volatile private var inRegistrazione = false
    @Volatile private var fermaRec = false

    /** Registra dal microfono finché parli (si ferma dopo un secondo di silenzio) e trascrive con Whisper di Groq. Non usa il servizio vocale del telefono. */
    @JavascriptInterface
    fun registraTrascrivi(id: Int, chiave: String) {
        if (inRegistrazione) return
        inRegistrazione = true; fermaRec = false
        risveglio.ferma()
        pool.execute {
            var rec: AudioRecord? = null
            try {
                if (a.checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) != android.content.pm.PackageManager.PERMISSION_GRANTED) {
                    js("UltronNativoGroq($id,'errore','not-allowed')"); return@execute
                }
                val rate = 16000
                val minimo = AudioRecord.getMinBufferSize(rate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
                rec = AudioRecord(MediaRecorder.AudioSource.MIC, rate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, maxOf(minimo, 8192))
                if (rec.state != AudioRecord.STATE_INITIALIZED) { js("UltronNativoGroq($id,'errore','audio')"); return@execute }
                rec.startRecording()
                js("UltronNativoGroq($id,'start','')")
                val pcm = ByteArrayOutputStream()
                val blocco = ShortArray(1600)                       // 100 ms
                var parlato = false; var silenzio = 0; var totale = 0; var rumore = 0.0
                while (!fermaRec && totale < 12000) {
                    val n = rec.read(blocco, 0, blocco.size)
                    if (n <= 0) break
                    var somma = 0.0
                    for (i in 0 until n) { val v = blocco[i].toInt(); somma += v.toDouble() * v; pcm.write(v and 0xff); pcm.write((v shr 8) and 0xff) }
                    val rms = Math.sqrt(somma / n)
                    totale += n * 1000 / rate
                    if (totale <= 300) { rumore = maxOf(rumore, rms); continue }       // i primi 300 ms servono a misurare il rumore di fondo
                    val soglia = (rumore * 2.5).coerceIn(500.0, 2500.0)
                    if (rms > soglia) { parlato = true; silenzio = 0 } else if (parlato) silenzio += 100
                    if (parlato && silenzio >= 1200) break
                    if (!parlato && totale >= 6000) break
                }
                rec.stop()
                if (!parlato) { js("UltronNativoGroq($id,'testo','')"); return@execute }
                js("UltronNativoGroq($id,'elabora','')")
                val testo = trascrivi(wav(pcm.toByteArray(), rate), chiave)
                js("UltronNativoGroq($id,'testo',${JSONObject.quote(testo)})")
            } catch (e: Exception) {
                js("UltronNativoGroq($id,'errore',${JSONObject.quote(e.message ?: "errore")})")
            } finally {
                try { rec?.release() } catch (_: Exception) {}
                inRegistrazione = false
                js("UltronNativoGroq($id,'fine','')")
            }
        }
    }

    @JavascriptInterface fun fermaRegistrazione() { fermaRec = true }

    // parola di risveglio sempre in ascolto (Vosk, offline)
    @JavascriptInterface fun risveglioAvvia(grammatica: String) { risveglio.avvia(grammatica) }
    @JavascriptInterface fun risveglioFerma() { risveglio.ferma() }
    @JavascriptInterface fun risveglioPausa(p: Boolean) { risveglio.pausa = p }

    private fun wav(pcm: ByteArray, rate: Int): ByteArray {
        val b = java.nio.ByteBuffer.allocate(44 + pcm.size).order(java.nio.ByteOrder.LITTLE_ENDIAN)
        b.put("RIFF".toByteArray()); b.putInt(36 + pcm.size); b.put("WAVE".toByteArray()); b.put("fmt ".toByteArray())
        b.putInt(16); b.putShort(1); b.putShort(1); b.putInt(rate); b.putInt(rate * 2); b.putShort(2); b.putShort(16)
        b.put("data".toByteArray()); b.putInt(pcm.size); b.put(pcm)
        return b.array()
    }

    private fun trascrivi(audio: ByteArray, chiave: String): String {
        val limite = "----ultron" + System.currentTimeMillis()
        val c = URL("https://api.groq.com/openai/v1/audio/transcriptions").openConnection() as HttpURLConnection
        c.requestMethod = "POST"; c.doOutput = true; c.connectTimeout = 15000; c.readTimeout = 30000
        c.setRequestProperty("Authorization", "Bearer $chiave")
        c.setRequestProperty("User-Agent", "ultron")
        c.setRequestProperty("Content-Type", "multipart/form-data; boundary=$limite")
        c.outputStream.use { o ->
            fun campo(nome: String, valore: String) { o.write(("--$limite\r\nContent-Disposition: form-data; name=\"$nome\"\r\n\r\n$valore\r\n").toByteArray()) }
            campo("model", "whisper-large-v3-turbo"); campo("language", "it"); campo("response_format", "json"); campo("temperature", "0")
            campo("prompt", "Conversazione in italiano con l'assistente Ultron.")
            o.write(("--$limite\r\nContent-Disposition: form-data; name=\"file\"; filename=\"voce.wav\"\r\nContent-Type: audio/wav\r\n\r\n").toByteArray())
            o.write(audio); o.write("\r\n--$limite--\r\n".toByteArray())
        }
        val stato = c.responseCode
        val corpo = (if (stato >= 400) c.errorStream else c.inputStream)?.bufferedReader()?.use { it.readText() } ?: ""
        if (stato != 200) throw RuntimeException("Groq $stato: " + corpo.take(120))
        return JSONObject(corpo).optString("text", "").trim()
    }

    // --------------------------------------------------------------------------------------------- voce ---
    @JavascriptInterface
    fun parla(id: Int, testo: String, velocita: Float) {
        main.post { if (ttsPronto) parlaOra(id, testo, velocita) else inCoda.add(Triple(id, testo, velocita)) }
    }

    private fun parlaOra(id: Int, testo: String, velocita: Float) {
        val t = tts ?: return
        t.setSpeechRate(velocita.coerceIn(.6f, 1.6f))
        t.speak(testo.take(3900), TextToSpeech.QUEUE_ADD, null, id.toString())
    }

    @JavascriptInterface fun zittisci() { main.post { tts?.stop() } }

    // ------------------------------------------------------------------------------------- promemoria ---
    @JavascriptInterface
    fun pianifica(id: Int, quando: Double, testo: String) {
        val q = quando.toLong()
        a.getSharedPreferences("allarmi", Context.MODE_PRIVATE).edit().putString(id.toString(), "$q|$testo").apply()
        programma(a, id, q, testo)
        val am = a.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        val prefs = a.getSharedPreferences("impostazioni", Context.MODE_PRIVATE)
        if (android.os.Build.VERSION.SDK_INT >= 31 && !am.canScheduleExactAlarms() && !prefs.getBoolean("chiestoAllarmi", false)) {
            prefs.edit().putBoolean("chiestoAllarmi", true).apply()
            main.post { try { a.startActivity(Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM, Uri.parse("package:" + a.packageName))) } catch (_: Exception) {} }
        }
    }

    @JavascriptInterface
    fun annulla(id: Int) {
        a.getSharedPreferences("allarmi", Context.MODE_PRIVATE).edit().remove(id.toString()).apply()
        val am = a.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        am.cancel(intento(a, id, ""))
    }

    fun chiudi() { ferma(); risveglio.chiudi(); tts?.shutdown() }

    companion object {
        fun intento(c: Context, id: Int, testo: String): PendingIntent =
            PendingIntent.getBroadcast(c, id, Intent(c, AllarmeReceiver::class.java).putExtra("testo", testo).putExtra("id", id),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)

        fun programma(c: Context, id: Int, quando: Long, testo: String) {
            val am = c.getSystemService(Context.ALARM_SERVICE) as AlarmManager
            val pi = intento(c, id, testo)
            if (android.os.Build.VERSION.SDK_INT < 31 || am.canScheduleExactAlarms()) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, quando, pi)
            else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, quando, pi)
        }
    }
}
