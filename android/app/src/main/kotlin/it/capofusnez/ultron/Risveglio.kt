package it.capofusnez.ultron

import android.app.Activity
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import org.json.JSONArray
import org.json.JSONObject
import org.vosk.LibVosk
import org.vosk.LogLevel
import org.vosk.Model
import org.vosk.Recognizer
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.zip.ZipInputStream

/**
 * La parola di risveglio («Ultron») sempre in ascolto, dentro l'app e senza il servizio vocale del telefono: usa Vosk (offline).
 * Il modello italiano (circa 48 MB) si scarica una volta sola al primo avvio e resta nel telefono anche quando l'app si aggiorna.
 * Ascolta solo mentre l'app è aperta sullo schermo: Android non permette di tenere il microfono a schermo spento.
 */
class Risveglio(private val a: Activity, private val js: (String) -> Unit) {
    private val cartella = File(a.filesDir, "vosk-it")
    private val indirizzo = "https://alphacephei.com/vosk/models/vosk-model-small-it-0.22.zip"
    @Volatile private var attivo = false
    @Volatile var pausa = false
    @Volatile private var visibile = true
    @Volatile private var voluto: String? = null                 // la lista di parole che la pagina vuole ascoltare (null = nessun ascolto richiesto)
    private var filo: Thread? = null
    private var modello: Model? = null

    private fun evento(tipo: String, testo: String) = js("UltronNativoVosk('$tipo',${JSONObject.quote(testo)})")

    @Synchronized fun avvia(grammatica: String) { voluto = grammatica; if (visibile) parti() }
    @Synchronized fun ferma() { voluto = null; stop() }
    @Synchronized fun inPausa() { visibile = false; stop() }
    @Synchronized fun inRipresa() { visibile = true; if (voluto != null) parti() }

    private fun parti() {
        if (attivo) return
        val g = voluto ?: return
        attivo = true
        filo = Thread { ciclo(g) }.also { it.isDaemon = true; it.start() }
    }

    private fun stop() {
        attivo = false
        val f = filo; filo = null
        if (f != null && f != Thread.currentThread()) try { f.join(2000) } catch (_: Exception) {}
    }

    private fun modelloPronto(): Boolean = File(cartella, "am").isDirectory && File(cartella, "graph").isDirectory

    private fun scarica() {
        evento("modello", "Scarico il modello vocale italiano (circa 48 MB, una volta sola)…")
        val tmp = File(a.filesDir, "vosk-it.tmp"); tmp.deleteRecursively()
        val zip = File(a.cacheDir, "vosk-it.zip")
        var url = indirizzo
        var c: HttpURLConnection
        var giri = 0
        while (true) {
            c = URL(url).openConnection() as HttpURLConnection
            c.connectTimeout = 20000; c.readTimeout = 30000; c.instanceFollowRedirects = false
            c.setRequestProperty("User-Agent", "ultron")
            val cod = c.responseCode
            if (cod in 300..399 && giri++ < 5) { url = URL(URL(url), c.getHeaderField("Location")).toString(); c.disconnect(); continue }
            if (cod != 200) throw Exception("download del modello: HTTP $cod")
            break
        }
        val tot = c.contentLengthLong
        c.inputStream.use { i -> FileOutputStream(zip).use { o ->
            val b = ByteArray(65536); var fatti = 0L; var ultimo = -1
            while (attivo) {
                val n = i.read(b); if (n < 0) break
                o.write(b, 0, n); fatti += n
                if (tot > 0) { val p = (fatti * 100 / tot).toInt() / 10 * 10; if (p != ultimo) { ultimo = p; evento("modello", "Scarico il modello vocale: $p%") } }
            }
        } }
        if (!attivo) { zip.delete(); throw Exception("interrotto") }
        evento("modello", "Preparo il modello vocale…")
        tmp.mkdirs()
        val radice = tmp.canonicalPath + File.separator
        ZipInputStream(zip.inputStream().buffered()).use { z ->
            while (true) {
                val e = z.nextEntry ?: break
                val nome = e.name.substringAfter('/', "")                    // toglie la cartella "vosk-model-small-it-0.22/"
                if (nome.isEmpty()) continue
                val f = File(tmp, nome)
                if (!f.canonicalPath.startsWith(radice)) throw Exception("archivio non valido")
                if (e.isDirectory) f.mkdirs() else { f.parentFile?.mkdirs(); FileOutputStream(f).use { z.copyTo(it) } }
            }
        }
        zip.delete()
        if (!File(tmp, "am").isDirectory) { tmp.deleteRecursively(); throw Exception("modello incompleto") }
        cartella.deleteRecursively()
        if (!tmp.renameTo(cartella)) throw Exception("non riesco a salvare il modello")
    }

    private fun ciclo(grammatica: String) {
        var rec: AudioRecord? = null
        var r: Recognizer? = null
        try {
            if (a.checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) != android.content.pm.PackageManager.PERMISSION_GRANTED) {
                evento("errore", "permesso del microfono mancante"); return
            }
            if (!modelloPronto()) scarica()
            if (!attivo) return
            if (modello == null) { LibVosk.setLogLevel(LogLevel.WARNINGS); modello = Model(cartella.path) }
            r = Recognizer(modello!!, 16000f, grammatica)
            val rate = 16000
            val minimo = AudioRecord.getMinBufferSize(rate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
            rec = AudioRecord(MediaRecorder.AudioSource.MIC, rate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, maxOf(minimo, 16384))
            if (rec.state != AudioRecord.STATE_INITIALIZED) { evento("errore", "il microfono è occupato"); return }
            rec.startRecording()
            evento("pronto", "")
            val blocco = ShortArray(1600)
            var eraInPausa = false
            while (attivo) {
                val n = rec.read(blocco, 0, blocco.size)
                if (n <= 0) { Thread.sleep(50); continue }
                if (pausa) { eraInPausa = true; continue }                          // mentre Ultron parla non ascolto (si sentirebbe da solo)
                if (eraInPausa) { eraInPausa = false; r.reset() }
                if (r.acceptWaveForm(blocco, n)) {
                    val t = JSONObject(r.result).optString("text", "").replace("[unk]", "").trim()
                    if (t.isNotEmpty()) {
                        voluto = null; attivo = false
                        evento("testo", t)
                        return
                    }
                }
            }
        } catch (e: Throwable) {
            evento("errore", e.message ?: e.javaClass.simpleName)
        } finally {
            try { rec?.stop() } catch (_: Exception) {}
            try { rec?.release() } catch (_: Exception) {}
            try { r?.close() } catch (_: Exception) {}
            attivo = false
        }
    }

    fun chiudi() { stop(); try { modello?.close() } catch (_: Exception) {} }
}
