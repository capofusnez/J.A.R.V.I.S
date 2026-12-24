"""Promemoria a voce: «ricordami tra dieci minuti di chiamare Marco», «ricordami domani alle 9 di pagare la bolletta».

Quando arriva l'ora, la pagina li legge ad alta voce (evento «promemoria») e, se c'è, li manda anche su Telegram.
Salvati in promemoria.json accanto al programma. Solo libreria standard.
"""
import json
import re
import threading
import time

import canale_telegram
import eventi
from impostazioni import CARTELLA

FILE = CARTELLA / "promemoria.json"
_lucchetto = threading.Lock()
_avviato = []

UNITA = {"zero": 0, "un": 1, "uno": 1, "una": 1, "due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "sette": 7, "otto": 8,
         "nove": 9, "dieci": 10, "undici": 11, "dodici": 12, "tredici": 13, "quattordici": 14, "quindici": 15, "sedici": 16,
         "diciassette": 17, "diciotto": 18, "diciannove": 19}
DECINE = {"venti": 20, "trenta": 30, "quaranta": 40, "cinquanta": 50, "sessanta": 60, "settanta": 70, "ottanta": 80, "novanta": 90}


def numero(parola):
    """«10», «dieci», «ventidue», «trentuno» -> intero; altrimenti None."""
    p = parola.lower().strip()
    if p.isdigit():
        return int(p)
    if p in UNITA:
        return UNITA[p]
    if p in DECINE:
        return DECINE[p]
    for d, v in DECINE.items():
        for inizio in (d, d[:-1]):
            resto = p[len(inizio):]
            if p.startswith(inizio) and resto in UNITA and 0 < UNITA[resto] < 10 and (inizio == d or resto in ("uno", "otto")):
                return v + UNITA[resto]
    return None


NUM = r"(\d+|[a-zàèéìòù]+)"
RE_TRA = re.compile(r"\b(?:tra|fra|entro)\s+(?:(un quarto d'ora|mezz'ora|mezzora|mezz ora|un'ora|un ora)|" + NUM + r"\s+(second[oi]|minut[oi]|or[ae]|giorn[oi]))\b")
RE_ALLE = re.compile(r"\b(?:alle|per le|all')\s*(?:ore\s+)?" + NUM + r"(?:\s*(?:[:.e]|e\s)\s*(mezza|mezzo|un quarto|tre quarti|" + NUM + r"))?(?!\s*(?:second|minut|ore\b|giorn))")


def _ora(testo):
    m = RE_ALLE.search(testo)
    if not m:
        return None, testo
    h = numero(m.group(1))
    if h is None or h > 24:
        return None, testo
    resto = m.group(2)
    mm = {"mezza": 30, "mezzo": 30, "un quarto": 15, "tre quarti": 45}.get(resto) if resto else 0
    if mm is None:
        mm = numero(m.group(3) or "") if m.group(3) else 0
    if mm is None or mm > 59:
        return None, testo
    return (h % 24, mm), (testo[:m.start()] + " " + testo[m.end():])


def interpreta(frase, adesso=None):
    """Ritorna (quando_epoch, testo) oppure None se non è una richiesta di promemoria completa."""
    adesso = adesso or time.time()
    basso = re.sub(r"\s+", " ", frase.lower().strip())
    m = re.match(r"^(?:jarvis[, ]+|ultron[, ]+)?(?:ricordami|ricordami di|ricorda(?:mi)?|fammi ricordare|avvisami|svegliami)\b[, ]*(.*)$", basso)
    if not m:
        return None
    corpo = m.group(1)
    quando = None
    t = RE_TRA.search(corpo)
    if t:
        if t.group(1):
            sec = 900 if "quarto" in t.group(1) else 3600 if "un" in t.group(1) and "ora" in t.group(1) and "mezz" not in t.group(1) else 1800
        else:
            n = numero(t.group(2))
            if n is None:
                return None
            u = t.group(3)
            sec = n * (1 if u.startswith("second") else 60 if u.startswith("minut") else 3600 if u.startswith("or") else 86400)
        quando = adesso + sec
        corpo = corpo[:t.start()] + " " + corpo[t.end():]
    else:
        hm, corpo2 = _ora(corpo)
        if hm:
            lt = time.localtime(adesso)
            giorni = 2 if "dopodomani" in corpo else 1 if re.search(r"\bdomani\b", corpo) else 0
            base = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday + giorni, hm[0], hm[1], 0, 0, 0, -1))
            if base <= adesso and not giorni:
                base += 86400
            quando = base
            corpo = re.sub(r"\b(dopodomani|domani|stasera|stamattina|stamani|oggi|alle ore)\b", " ", corpo2)
    if quando is None:
        return None
    testo = re.sub(r"\b(di|che|a)\s*$", "", re.sub(r"^(?:di|che|a)\s+", "", re.sub(r"\s+", " ", corpo).strip(" ,.;:!?"))).strip(" ,.;:!?")
    return quando, (testo or "è l'ora")


def _leggi():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _scrivi(dati):
    FILE.write_text(json.dumps(dati, ensure_ascii=False), encoding="utf-8")


def aggiungi(quando, testo):
    with _lucchetto:
        dati = _leggi()
        dati.append({"quando": quando, "testo": testo})
        _scrivi(dati)
    avvia()


def quanti():
    return len([p for p in _leggi() if p["quando"] > time.time() - 3600])


def descrivi_quando(q, adesso=None):
    adesso = adesso or time.time()
    d = q - adesso
    if d < 90:
        return "tra un minuto" if d > 45 else "tra pochi secondi"
    if d < 3600:
        return f"tra {round(d / 60)} minuti"
    return "alle " + time.strftime("%H:%M", time.localtime(q)) + ("" if time.strftime("%d", time.localtime(q)) == time.strftime("%d", time.localtime(adesso)) else " di domani")


def _ciclo():
    while True:
        time.sleep(5)
        scadute = []
        with _lucchetto:
            dati = _leggi()
            ora = time.time()
            scadute = [p for p in dati if p["quando"] <= ora]
            if scadute:
                _scrivi([p for p in dati if p["quando"] > ora])
        for p in scadute:
            eventi.registra("promemoria", p["testo"])
            if canale_telegram.configurato():
                try:
                    canale_telegram.invia("Promemoria: " + p["testo"])
                except Exception:
                    pass


def avvia():
    if not _avviato:
        _avviato.append(1)
        threading.Thread(target=_ciclo, daemon=True).start()
