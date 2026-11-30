"""Orecchio di Jarvis: ascolta sempre il microfono offline (Vosk), senza aprire Chrome.

Quando senti "Sveglia Jarvis" (o "Jarvis, sei sveglio?", "Svegliati Jarvis, sono a casa") risponde a voce,
poi ti ascolta, manda la domanda al cervello e legge la risposta con la voce Kokoro. La pagina web
reagisce da sola. Dopo tre silenzi di fila, oppure con "basta così", "grazie Jarvis", "torna in standby",
torna in attesa della frase di risveglio.

Uso:
  python ascolta_sveglia.py            # servizio normale (con il server già acceso)
  python ascolta_sveglia.py --prova    # stampa ciò che sente, senza rispondere
"""
import difflib, io, json, os, queue, re, shutil, subprocess, sys, tempfile, threading, time, unicodedata, wave
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from impostazioni import CARTELLA
MODELLO = CARTELLA / "modelli" / "vosk-it"
from jarvis_config import SERVER
from impostazioni import nome_utente, titolo
NOME = nome_utente() or titolo()                  # come ti chiama Jarvis (NOME nel .env)
VELOCITA = 1.15                                   # velocità della voce (afplay)
PAROLA_SVEGLIA = ("svegli", "ascolt")             # sveglia, svegliati, sveglio / ascolta, ascoltami
FRASI_SVEGLIA = ["svegliati jarvis", "sveglia jarvis"]   # il secondo orecchio conosce solo queste
NON_JARVIS = {"che", "e", "dai", "su", "forza", "amore", "tesoro", "presto"}   # "svegliati che è tardi" non è per me
NOMI =["jarvis", "giarvis", "jervis", "gervis", "garvis", "service", "charles", "jarvi", "giarvi", "travis", "davis"]
PAUSA_DOPO_SVEGLIA = 3                            # secondi in cui ignora una nuova sveglia
SECONDI_SILENZIO = 8                              # attesa di una tua frase prima di contare un silenzio
SILENZI_MASSIMI = 3
CHIUDI = re.compile(r"(basta cosi|grazie jarvis|a dopo jarvis|puoi andare|torna in standby)|^(basta|cosi)$")   # "così" da solo: spesso "basta" si perde
PAROLE_ATTESA = ("attesa", "standby")
PROVA = "--prova" in sys.argv


def log(*parti):
    print(time.strftime("[%d/%m %H:%M:%S]"), *parti, flush=True)


def norm(testo):
    t = unicodedata.normalize("NFD", testo.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\bstand by\b", "standby", t)          # Vosk scrive "stand by" staccato


def somiglia_a_jarvis(parola):
    return parola in NOMI or difflib.SequenceMatcher(None, parola, "jarvis").ratio() >= 0.6


def e_la_sveglia(testo):
    parole = testo.lower().split()
    for i, p in enumerate(parole):
        if p.startswith(PAROLA_SVEGLIA):
            if p.startswith("ascolt") and len(parole) > 4:      # "ascolta" dentro una frase lunga non è un risveglio
                continue
            vicine = parole[max(0, i - 2):i] + parole[i + 1:i + 3]
            if any(somiglia_a_jarvis(v) for v in vicine):
                return True
    return False


def conferma_sveglia(primo):
    """Il secondo orecchio sente "svegliati Jarvis" in quasi ogni frase con "svegliati": il primo deve
    aver sentito "svegli..." a inizio frase, non seguito da parole come "che" o "dai"."""
    parole = norm(primo).split()
    for i, p in enumerate(parole[:2]):
        if p.startswith("svegli"):
            return i + 1 == len(parole) or parole[i + 1] not in NON_JARVIS
    return False


ATTESA_SECCA = {"attesa", "in attesa", "vai in attesa", "metti in attesa", "mettiti in attesa",
                "standby", "in standby", "vai in standby", "mettiti in standby"}


def e_attesa(testo):
    """"Jarvis attesa", "Jarvis in standby", oppure la sola frase "vai in attesa"."""
    parole = norm(testo).split()
    if " ".join(parole) in ATTESA_SECCA:
        return True
    for i, p in enumerate(parole):
        if p in PAROLE_ATTESA:
            vicine = parole[max(0, i - 3):i] + parole[i + 1:i + 3]
            if len(parole) <= 5 and any(somiglia_a_jarvis(v) for v in vicine):
                return True
    return False


# ------------------------------------------------------------------ server ---
def chiama(percorso, dati=None, timeout=90):
    if dati is None:
        rich = urllib.request.Request(SERVER + percorso)
    else:
        rich = urllib.request.Request(SERVER + percorso, data=json.dumps(dati).encode(),
                                      headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(rich, timeout=timeout) as r:
        return r.read()


def segnala(stato, durata=None):
    """Dice al server cosa sta facendo Jarvis: lo leggono il nucleo e l'HUD."""
    try:
        d = {"stato": stato}
        if durata:
            d["durata"] = durata
        chiama("/interazione", d, timeout=2)
    except Exception:
        pass


# -------------------------------------------------------------------- voce ---
def scarica_voce(testo):
    try:
        return chiama("/tts", {"text": testo}, timeout=40)
    except Exception as e:
        log("Voce non disponibile dal server:", str(e)[:100])
        return None


MAC = sys.platform == "darwin"
WINDOWS = sys.platform == "win32"


RITARDO_ALTOPARLANTE = 0.7          # secondi di silenzio prima della voce se l'altoparlante USB era fermo (Linux)
_ultima_voce = [0.0]
INTERROMPI = threading.Event()      # acceso dai tasti ATTESA/ASCOLTA: Jarvis smette subito di parlare
_riproduzione = {"proc": None}


def ferma_voce():
    """Taglia al volo la voce in corso e quella dei pezzi ancora da dire."""
    INTERROMPI.set()
    if WINDOWS:
        try:
            import winsound
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass
    p = _riproduzione["proc"]
    if p and p.poll() is None:
        try:
            p.kill()
        except Exception:
            pass


def suona(percorso):
    """Riproduce un file audio: afplay sul Mac, ffplay (o aplay) su Linux."""
    if INTERROMPI.is_set():
        return
    if WINDOWS:                                       # Windows: audio integrato, nessun programma da installare
        import winsound
        winsound.PlaySound(percorso, winsound.SND_FILENAME | winsound.SND_NODEFAULT)
        _ultima_voce[0] = time.time()
        return
    if MAC:
        comando = ["/usr/bin/afplay", "-r", str(VELOCITA), percorso]
    elif shutil.which("ffplay"):
        filtro = "atempo=%s" % VELOCITA
        if time.time() - _ultima_voce[0] > 4:        # l'Anker si addormenta da fermo e perde l'inizio: lo sveglio con un attimo di silenzio
            filtro = "adelay=%d:all=1,%s" % (int(RITARDO_ALTOPARLANTE * 1000), filtro)
        comando = ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", "-af", filtro, percorso]
    elif shutil.which("aplay"):
        comando = ["aplay", "-q", percorso]
    else:
        log("Nessun programma per riprodurre l'audio (installa ffmpeg)")
        return
    _riproduzione["proc"] = subprocess.Popen(comando)
    _riproduzione["proc"].wait()
    _ultima_voce[0] = time.time()


def accendi_schermo():
    if MAC:
        subprocess.Popen(["/usr/bin/caffeinate", "-u", "-t", "5"])      # sul Mac sveglia lo schermo


def riproduci(wav):
    percorso = os.path.join(tempfile.gettempdir(), "jarvis_orecchio.wav")
    with open(percorso, "wb") as f:
        f.write(wav)
    try:
        with wave.open(io.BytesIO(wav)) as w:
            durata = w.getnframes() / w.getframerate() / VELOCITA
    except Exception:
        durata = 5
    segnala("parla", durata + 0.5)
    suona(percorso)


def parla(testo, pezzi=None):
    """Legge il testo a voce, a pezzi (il primo breve, così parte subito)."""
    pezzi = pezzi if pezzi else [testo]
    with ThreadPoolExecutor(max_workers=2) as ex:
        attese = [ex.submit(scarica_voce, p) for p in pezzi]
        for i, p in enumerate(pezzi):
            if INTERROMPI.is_set():
                break
            wav = attese[i].result()
            if wav:
                riproduci(wav)
            else:                                   # server senza voce: uso quella di sistema
                if MAC:
                    subprocess.run(["/usr/bin/say", "-v", "Alice", p])
                else:
                    log("Il server non ha la voce e questo computer non ne ha una di riserva")


def chiedi(domanda):
    try:
        d = json.loads(chiama("/chat", {"message": domanda}, timeout=120))
        return d.get("reply") or "Non ho ricevuto una risposta.", d.get("pezzi")
    except Exception:
        return "Il collegamento con il cervello non risponde.", None


# ---------------------------------------------------------------- risveglio ---
class AscoltaComandi(threading.Thread):
    """Ogni mezzo secondo guarda se dai tasti dello schermo è arrivato un comando (ascolta / attesa)."""

    def __init__(self):
        super().__init__(daemon=True)
        self.coda = queue.Queue()
        self.ultimo_id = None      # il comando già presente all'avvio non va eseguito
        self.muto_utente = False   # True = pulsante MUTO premuto: il microfono resta spento finché non si riprende
        self.voce = True           # False = la sveglia a voce è spenta: si risveglia solo col tasto ASCOLTA

    def run(self):
        while True:
            try:
                d = json.loads(chiama("/comando", timeout=2))
                self.voce = d.get("voce", True)
                self.muto_utente = bool(d.get("muto", False))
                if self.ultimo_id is None:
                    self.ultimo_id = d.get("id", 0)
                elif d.get("id", 0) != self.ultimo_id:
                    self.ultimo_id = d.get("id", 0)
                    azione = d.get("azione", "")
                    if azione in ("ascolta", "attesa"):
                        ferma_voce()                # non aspetta la fine della frase: taglia subito
                    self.coda.put(azione)
            except Exception:
                pass
            time.sleep(0.5)


def saluta(testo):
    log("Sveglia riconosciuta:", testo)
    accendi_schermo()                                               # sul Mac accende lo schermo
    segnala("ascolto")
    frase = "Sono qui, %s. Dimmi." % NOME
    if re.search(r"\b(sono a casa|sono tornat\w|siamo a casa|siamo tornati)\b", norm(testo)):   # "...sono a casa"
        try:
            frase = json.loads(chiama("/rientro", timeout=60)).get("testo") or frase
        except Exception:
            frase = "Bentornato a casa, %s." % titolo()
    parla(frase)


# ---------------------------------------------------------------------- main ---
def main():
    import sounddevice as sd
    from vosk import KaldiRecognizer, Model, SetLogLevel
    SetLogLevel(-1)
    if not MODELLO.exists():
        log("Manca il modello italiano in", MODELLO)
        sys.exit(1)
    modello = Model(str(MODELLO))
    rec = KaldiRecognizer(modello, 16000)
    rec_sveglia = KaldiRecognizer(modello, 16000, json.dumps(FRASI_SVEGLIA + ["[unk]"]))   # sbaglia molto meno su "Jarvis"
    coda = queue.Queue()

    def ricevi(dati, frame, tempo, stato):
        coda.put(bytes(dati))

    def svuota():                                   # scarta l'audio accumulato mentre Jarvis parlava
        while not coda.empty():
            coda.get_nowait()
        rec.Reset()
        rec_sveglia.Reset()

    modo, ultimo, silenzi, t_parlato, t_sveglia, testo_sveglia, muto = "attesa", 0.0, 0, 0.0, 0.0, "", 0
    frase, t_frase, t_dubbio = "", 0.0, 0.0         # ultima cosa sentita dal primo orecchio, per confermare il secondo
    comandi = AscoltaComandi()
    comandi.start()
    with sd.RawInputStream(samplerate=16000, blocksize=4000, dtype="int16", channels=1, callback=ricevi):
        log("In ascolto di \"Sveglia Jarvis\"" + (" (modalità prova)" if PROVA else ""))
        while True:
            try:
                dati = coda.get(timeout=10)
            except queue.Empty:                     # microfono staccato: esco e systemd mi riavvia sul microfono nuovo
                log("Il microfono non manda più audio (staccato?): riparto")
                os._exit(1)                         # non chiudo il flusso: su un microfono sparito potrebbe bloccarsi
            if not any(dati):                       # microfono muto (permesso negato): lo segnalo una volta
                muto += 1
                if muto == 40 and MAC:              # su Linux alcuni microfoni mandano zeri veri quando la stanza è zitta
                    log("Il microfono manda solo silenzio: controlla il permesso in Privacy e sicurezza > Microfono")
            else:
                muto = 0
            if comandi.muto_utente:                 # MUTO: non analizzo l'audio (zero CPU) e torno in attesa
                if modo != "attesa":
                    modo, silenzi = "attesa", 0
                    segnala("riposo")
                svuota()
                continue
            if rec.AcceptWaveform(dati):
                testo, finale = json.loads(rec.Result()).get("text", ""), True
            else:
                testo, finale = json.loads(rec.PartialResult()).get("partial", ""), False
            ora = time.time()
            if PROVA and finale and testo:
                log("Sentito:", testo)

            while not comandi.coda.empty():         # tasti ASCOLTA / ATTESA dello schermo
                azione = comandi.coda.get_nowait()
                INTERROMPI.clear()                  # da qui Jarvis può parlare di nuovo
                log("Comando dallo schermo:", azione)
                if PROVA:
                    continue
                if azione == "ascolta":
                    saluta("")
                    svuota()
                    modo, silenzi, t_parlato = "comando", 0, time.time()
                elif azione == "attesa" and modo != "attesa":
                    parla("D'accordo, signore. Resto in attesa.")
                    modo = "attesa"
                    segnala("riposo")
                    svuota()

            if modo == "attesa":
                if testo:
                    frase, t_frase = testo, ora
                presa = bool(testo) and e_la_sveglia(testo)
                if rec_sveglia.AcceptWaveform(dati):
                    sentita = json.loads(rec_sveglia.Result()).get("text", "")
                    if not presa and re.search(r"svegli\w* jarvis|jarvis svegli", sentita):
                        t_dubbio = ora              # decido quando il primo orecchio ha finito la frase
                if t_dubbio and not presa and (finale or ora - t_dubbio > 1.5):
                    primo = frase if ora - t_frase < 3 else ""
                    presa = conferma_sveglia(primo)
                    log("Secondo orecchio: svegliati jarvis / primo: %s -> %s" % (primo, "sveglio" if presa else "scarto"))
                    testo, t_dubbio = testo or primo, 0.0
                if finale and testo and not presa and any(p.startswith(PAROLA_SVEGLIA) or somiglia_a_jarvis(p)
                                                          for p in testo.split()):
                    log("Sveglia mancata? Ho sentito:", testo)     # per capire come Vosk storpia la frase
                if comandi.voce and presa and ora - ultimo > PAUSA_DOPO_SVEGLIA:
                    ultimo, t_dubbio = ora, 0.0
                    if PROVA:
                        log(">>> SVEGLIA RICONOSCIUTA (in prova non rispondo)")
                        rec.Reset()
                    else:                           # aspetto la fine della frase: potrebbe dire "...sono a casa"
                        modo, t_sveglia, testo_sveglia = "dopo_sveglia", ora, testo

            elif modo == "dopo_sveglia":
                testo_sveglia = testo or testo_sveglia
                if finale or ora - t_sveglia > 1.8:
                    saluta(testo_sveglia)
                    svuota()
                    modo, silenzi, t_parlato = "comando", 0, time.time()

            else:                                   # modo == "comando": conversazione attiva
                if testo and not finale:
                    t_parlato = ora                 # sta parlando: non conto silenzi
                if finale and testo:
                    log("Hai detto:", testo)
                    if e_la_sveglia(testo):         # "svegliati Jarvis" a conversazione già aperta
                        saluta(testo)
                        svuota()
                        silenzi, t_parlato = 0, time.time()
                        continue
                    if CHIUDI.search(norm(testo)) or e_attesa(testo):
                        parla("D'accordo, signore. Resto in attesa.")
                        modo = "attesa"
                        segnala("riposo")
                        svuota()
                        continue
                    risposta, pezzi = chiedi(testo)
                    log("Jarvis:", risposta[:120])
                    parla(risposta, pezzi)
                    svuota()
                    silenzi, t_parlato = 0, time.time()
                    segnala("ascolto")
                elif ora - t_parlato > SECONDI_SILENZIO:
                    silenzi += 1
                    t_parlato = ora
                    if silenzi >= SILENZI_MASSIMI:
                        log("Silenzio prolungato: torno in attesa della sveglia")
                        modo = "attesa"
                        segnala("fine_ascolto")
                        svuota()


if __name__ == "__main__":
    main()
