"""L'orecchio di Jarvis: ascolta il microfono con Vosk (offline) e attende la parola di risveglio.

Funziona come processo separato (avvia.py --orecchio) e parla con il server via HTTP. Rispetta il pulsante MUTO:
da muto non analizza l'audio. Serve il modello italiano in modelli/vosk-it (python scarica_modelli.py).
"""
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
PAROLE_DI_RISVEGLIO = ("jarvis", "giarvis", "ehi jarvis", "ciao jarvis", "svegliati jarvis", "sei sveglio", "[unk]")
CONGEDO = re.compile(r"\b(basta così|basta cosi|grazie jarvis|a dopo jarvis|puoi andare|torna in standby)\b")
SILENZI_MASSIMI = 2
ATTESA_COMANDO = 8.0
tace = threading.Event()          # acceso: smette di parlare subito


def log(*a):
    print("[orecchio]", *a, flush=True)


def normalizza(t):
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"[^a-z0-9 ]", " ", "".join(c for c in t if unicodedata.category(c) != "Mn"))


def e_il_risveglio(testo):
    """True se tra le parole sentite ce n'è una molto simile a «jarvis» (il riconoscitore la storpia spesso)."""
    for parola in normalizza(testo).split():
        if len(parola) >= 4 and difflib.SequenceMatcher(None, parola, "jarvis").ratio() >= 0.72:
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


def e_muto():
    """Dice al server «sono vivo» e legge dal pulsante MUTO se deve restare a riposo."""
    try:
        return bool(json.loads(chiedi("/api/orecchio", {}, 2)).get("muto"))
    except Exception:
        return False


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
    breve = KaldiRecognizer(modello, HZ, json.dumps(list(PAROLE_DI_RISVEGLIO)))   # poche parole: leggero
    libero = KaldiRecognizer(modello, HZ)                                          # frase completa
    blocchi = queue.Queue()
    stato = {"muto": False, "t": 0.0}

    def monitor():                                    # legge il pulsante MUTO senza fermare l'audio
        while True:
            stato["muto"] = e_muto()
            time.sleep(0.7)

    threading.Thread(target=monitor, daemon=True).start()

    def scarta():
        while not blocchi.empty():
            blocchi.get_nowait()
        breve.Reset()
        libero.Reset()

    def ascolta_comando():
        """Dopo il risveglio: ascolta una frase; ritorna il testo o '' se silenzio."""
        scarta()
        segnala("ascolto")
        inizio, ultimo_suono = time.time(), time.time()
        while time.time() - inizio < 25 and not stato["muto"]:
            try:
                dati = blocchi.get(timeout=0.5)
            except queue.Empty:
                continue
            if libero.AcceptWaveform(dati):
                t = json.loads(libero.Result()).get("text", "").strip()
                if t:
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
            testo = ""
            if breve.AcceptWaveform(dati):
                testo = json.loads(breve.Result()).get("text", "")
            else:
                testo = json.loads(breve.PartialResult()).get("partial", "")
            if testo and e_il_risveglio(testo):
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
