"""L'orecchio di Ultron: ascolta il microfono con Vosk (offline) e attende la parola di risveglio.

Funziona come processo separato (avvia.py --orecchio) e parla con il server via HTTP. Rispetta il pulsante MUTO:
da muto non analizza l'audio. Serve il modello italiano in modelli/vosk-it (python scarica_modelli.py).
"""
import collections
import difflib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.parse
import urllib.request

from impostazioni import CARTELLA, PORTA, env, nome_utente, titolo

SERVER = os.environ.get("JARVIS_SERVER", f"http://127.0.0.1:{PORTA}").rstrip("/")
MODELLO = CARTELLA / "modelli" / "vosk-it"
HZ = 16000
VARIANTI = {"ultron": ("ultron", "ultro", "ultrone", "ultra on", "altron", "oltron", "ultra"),
            "jarvis": ("jarvis", "giarvis", "iarvis", "sei sveglio")}
CONGEDO = re.compile(r"\b(basta così|basta cosi|grazie (?:jarvis|ultron)|a dopo (?:jarvis|ultron)|puoi andare|torna in standby)\b")
SILENZI_MASSIMI = 2
ATTESA_COMANDO = 8.0
tace = threading.Event()          # acceso: smette di parlare subito


def log(*a):
    print("[orecchio]", *a, flush=True)


def normalizza(t):
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"[^a-z0-9 ]", " ", "".join(c for c in t if unicodedata.category(c) != "Mn"))


def parole_di_risveglio(parola):
    base = normalizza(parola).strip() or "ultron"
    varianti = list(VARIANTI.get(base, (base,)))
    return tuple(varianti + ["ehi " + base, "ciao " + base, "[unk]"])


def e_il_risveglio(testo, parola="ultron"):
    """True se tra le parole sentite ce n'è una molto simile alla parola di risveglio (il riconoscitore la storpia spesso)."""
    base = normalizza(parola).strip() or "ultron"
    for p in normalizza(testo).split():
        if len(p) >= 4 and difflib.SequenceMatcher(None, p, base).ratio() >= 0.72:
            return True
    return False


# ------------------------------------------------------------------------------------------- il server ---
def chiedi(percorso, dati=None, attesa=90):
    r = urllib.request.Request(SERVER + percorso, json.dumps(dati).encode() if dati is not None else None,
                               {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=attesa) as ris:
        return ris.read()


def segnala(stato):
    try:
        chiedi("/api/interazione", {"stato": stato})
    except Exception:
        pass


def info_server():
    """Dice al server «sono vivo» e legge: pulsante MUTO, registrazione della voce, parola di risveglio, voce solo mia."""
    try:
        return json.loads(chiedi("/api/orecchio", {}, 2))
    except Exception:
        return {}


# --------------------------------------------------------------------------------------------- l'audio ---
def suona(file):
    if tace.is_set():
        return
    if sys.platform == "win32":
        import winsound
        winsound.PlaySound(file, winsound.SND_FILENAME | winsound.SND_NODEFAULT)
        return
    if sys.platform == "darwin":
        comando = ["afplay", file]
    elif shutil.which("ffplay"):
        comando = ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", file]
    elif shutil.which("aplay"):
        comando = ["aplay", "-q", file]
    else:
        log("nessun programma per riprodurre l'audio (installa ffmpeg)")
        return
    subprocess.run(comando)


def ferma_voce():
    tace.set()
    if sys.platform == "win32":
        try:
            import winsound
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass


def parla(testo, pezzi=None):
    """Legge ad alta voce: prepara il pezzo successivo mentre suona il corrente."""
    tace.clear()
    pezzi = pezzi or [testo]
    segnala("parla")
    pronti = queue.Queue()

    def prepara():
        for p in pezzi:
            try:
                pronti.put(chiedi("/api/tts?t=" + urllib.parse.quote(p), None, 60))
            except Exception:
                pronti.put(None)
        pronti.put(b"")

    threading.Thread(target=prepara, daemon=True).start()
    while not tace.is_set():
        audio = pronti.get()
        if audio == b"":
            break
        if audio:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                f.write(audio)
            try:
                suona(f.name)
            finally:
                os.unlink(f.name)
    segnala("riposo")


# ------------------------------------------------------------------------------------------- ciclo principale ---
def main():
    import sounddevice as sd
    from vosk import KaldiRecognizer, Model, SetLogLevel
    SetLogLevel(-1)
    if not MODELLO.exists():
        log("manca il modello italiano:", MODELLO, "(python scarica_modelli.py)")
        return 1
    modello = Model(str(MODELLO))
    stato = {"muto": False, "t": 0.0, "parola": "ultron", "registra": False, "solo_mia": False}
    brevi = {}

    def riconoscitore_breve():
        """Il riconoscitore a poche parole per la parola di risveglio corrente (si ricrea se cambia dalle Impostazioni)."""
        if stato["parola"] not in brevi:
            brevi.clear()
            brevi[stato["parola"]] = KaldiRecognizer(modello, HZ, json.dumps(list(parole_di_risveglio(stato["parola"]))))
        return brevi[stato["parola"]]

    libero = KaldiRecognizer(modello, HZ)                                          # frase completa
    blocchi = queue.Queue()
    recenti = collections.deque(maxlen=12)            # gli ultimi 3 secondi di audio, per l'impronta vocale

    def monitor():                                    # legge MUTO e le altre richieste senza fermare l'audio
        while True:
            i = info_server()
            stato["muto"] = bool(i.get("muto"))
            stato["registra"] = bool(i.get("registra"))
            stato["solo_mia"] = bool(i.get("solo_mia"))
            stato["parola"] = (i.get("parola") or stato["parola"]).strip().lower()
            time.sleep(0.7)

    threading.Thread(target=monitor, daemon=True).start()

    def e_proprietario(pcm):
        try:
            import impronta
            ok, d = impronta.e_il_proprietario(pcm)
            log("impronta vocale: distanza %.1f -> %s" % (d, "ok" if ok else "altra voce"))
            return ok
        except Exception as e:
            log("impronta vocale non disponibile:", str(e)[:60])
            return True

    def scarta():
        while not blocchi.empty():
            blocchi.get_nowait()
        riconoscitore_breve().Reset()
        libero.Reset()

    def ascolta_comando():
        """Dopo il risveglio: ascolta una frase; ritorna il testo o '' se silenzio."""
        scarta()
        segnala("ascolto")
        inizio, ultimo_suono = time.time(), time.time()
        audio = bytearray()
        while time.time() - inizio < 25 and not stato["muto"]:
            try:
                dati = blocchi.get(timeout=0.5)
            except queue.Empty:
                continue
            audio += dati
            if libero.AcceptWaveform(dati):
                t = json.loads(libero.Result()).get("text", "").strip()
                if t:
                    if stato["solo_mia"] and not e_proprietario(bytes(audio[-HZ * 2 * 8:])):
                        log("voce non riconosciuta: ignoro «%s»" % t[:40])
                        return ""
                    return t
                if time.time() - ultimo_suono > ATTESA_COMANDO:
                    break
            else:
                if json.loads(libero.PartialResult()).get("partial"):
                    ultimo_suono = time.time()
                elif time.time() - ultimo_suono > ATTESA_COMANDO:
                    break
        return ""

    def conversazione(saluto):
        parla(saluto)
        silenzi = 0
        while silenzi < SILENZI_MASSIMI and not stato["muto"]:
            frase = ascolta_comando()
            if not frase:
                silenzi += 1
                continue
            silenzi = 0
            log("sentito:", frase)
            if CONGEDO.search(normalizza(frase)):
                parla("A sua disposizione, %s." % titolo())
                return
            segnala("elabora")
            try:
                r = json.loads(chiedi("/api/chat", {"messaggio": frase}, 150))
            except Exception as e:
                log("server non raggiungibile:", str(e)[:60])
                parla("Non riesco a raggiungere il mio cervello.")
                return
            parla(r.get("risposta", ""), r.get("pezzi"))
            scarta()
        segnala("riposo")

    def ricevi(dati, frames, tempo, stato_audio):
        blocchi.put(bytes(dati))

    registrazione = bytearray()
    with sd.RawInputStream(samplerate=HZ, blocksize=4000, dtype="int16", channels=1, callback=ricevi):
        log("in ascolto della parola di risveglio")
        while True:
            try:
                dati = blocchi.get(timeout=10)
            except queue.Empty:
                log("il microfono non manda più audio: esco")
                os._exit(1)
            if stato["muto"]:                         # MUTO: nessuna analisi, quindi nessun consumo
                scarta()
                continue
            if stato["registra"]:                     # registrazione dell'impronta vocale: si accumula l'audio
                registrazione += dati
                continue
            if registrazione:
                pronta, registrazione = bytes(registrazione), bytearray()
                try:
                    import impronta
                    ref = impronta.registra(pronta)
                except Exception as e:
                    log("registrazione voce non riuscita:", str(e)[:80])
                    ref = None
                try:
                    chiedi("/api/impronta/firma", {"impronta": ref}, 10)
                except Exception:
                    pass
                continue
            breve = riconoscitore_breve()
            recenti.append(bytes(dati))
            testo = ""
            if breve.AcceptWaveform(dati):
                testo = json.loads(breve.Result()).get("text", "")
            else:
                testo = json.loads(breve.PartialResult()).get("partial", "")
            if testo and e_il_risveglio(testo, stato["parola"]):
                if stato["solo_mia"] and not e_proprietario(b"".join(recenti)):
                    log("risveglio da un'altra voce: ignoro")
                    breve.Reset()
                    continue
                log("risveglio:", testo)
                breve.Reset()
                saluto = "Sono qui, %s. Dimmi." % (nome_utente() or titolo())
                if re.search(r"\b(sono a casa|sono tornat\w+|siamo a casa)\b", normalizza(testo)):
                    try:
                        saluto = json.loads(chiedi("/api/rientro", None, 60)).get("testo") or saluto
                    except Exception:
                        pass
                conversazione(saluto)
                scarta()


if __name__ == "__main__":
    sys.exit(main() or 0)
