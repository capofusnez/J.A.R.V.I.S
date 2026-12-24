"""Azioni sul computer con conferma e controllo dei media.

Le azioni «rischiose» (spegnere, riavviare, sospendere, mandare lo schermo a un servizio in cloud, scrivere sul calendario)
non partono mai da sole: Ultron chiede «Confermi?» e agisce solo se la risposta successiva è un sì. Una frase diversa,
un no o 60 secondi di silenzio annullano. I comandi del computer funzionano solo se la richiesta arriva dal computer stesso.
"""
import ctypes
import platform
import re
import subprocess
import threading
import time

import eventi
from impostazioni import titolo

_ctx = threading.local()
_in_attesa = {"fn": None, "scade": 0.0}
RE_SI = re.compile(r"^\s*(?:jarvis[, ]+|ultron[, ]+)?(?:s[iì]|certo|conferm\w*|ok|okay|va bene|procedi|esegui|fallo|vai|affermativo)\b")
RE_NO = re.compile(r"^\s*(?:jarvis[, ]+|ultron[, ]+)?(?:no|annulla\w*|lascia stare|fermati|ferma|stop|negativo|niente)\b")


def imposta_locale(si):
    _ctx.locale = bool(si)


def e_locale():
    return getattr(_ctx, "locale", False)


def chiedi_conferma(descrizione, fn):
    """Mette in attesa `fn` e ritorna la domanda da pronunciare."""
    _in_attesa.update(fn=fn, scade=time.time() + 60)
    return f"{descrizione} Confermi, {titolo()}? Dica sì o no."


def gestisci_conferma(messaggio):
    """Se c'è un'azione in attesa risponde al sì/no; con altre frasi annulla e ritorna None (si prosegue normalmente)."""
    fn = _in_attesa["fn"]
    if not fn:
        return None
    _in_attesa["fn"] = None
    if time.time() > _in_attesa["scade"]:
        return None
    basso = messaggio.lower()
    if RE_NO.match(basso):
        return "D'accordo, annullato."
    if RE_SI.match(basso):
        try:
            return fn() or "Fatto."
        except Exception as e:
            eventi.registra("errore", "Azione: " + str(e)[:80])
            return "Non ci sono riuscito: " + str(e)[:80]
    return None


# --------------------------------------------------------------------------------------- alimentazione ---
RE_ALIM = re.compile(r"^\s*(?:jarvis[, ]+|ultron[, ]+)?(?:per favore |puoi |potresti )?(spegni|riavvia|metti in (?:sospensione|stand ?by)|sospendi|blocca)\s+(?:il |lo )?(?:computer|pc|portatile|schermo|sistema)\b")
RE_ANNULLA_SPEGNIMENTO = re.compile(r"\b(annulla|ferma|interrompi)\s+(?:lo\s+)?(spegnimento|riavvio)\b")


def _lancia(comando):
    subprocess.Popen(comando)


def _alimentazione(verbo):
    s = platform.system()
    tabella = {
        "spegni": ({"Windows": ["shutdown", "/s", "/t", "20"], "Darwin": ["osascript", "-e", 'tell app "System Events" to shut down'],
                    "Linux": ["systemctl", "poweroff"]}, "Spengo il computer tra venti secondi. Dica «annulla spegnimento» per fermarmi.", "Spegnimento"),
        "riavvia": ({"Windows": ["shutdown", "/r", "/t", "20"], "Darwin": ["osascript", "-e", 'tell app "System Events" to restart'],
                     "Linux": ["systemctl", "reboot"]}, "Riavvio il computer tra venti secondi. Dica «annulla riavvio» per fermarmi.", "Riavvio"),
        "sospendi": ({"Windows": ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], "Darwin": ["pmset", "sleepnow"],
                      "Linux": ["systemctl", "suspend"]}, "Metto il computer in sospensione.", "Sospensione"),
        "blocca": ({"Windows": ["rundll32.exe", "user32.dll,LockWorkStation"], "Darwin": ["pmset", "displaysleepnow"],
                    "Linux": ["loginctl", "lock-session"]}, "Blocco lo schermo.", "Blocco"),
    }
    comando, frase, nome = tabella[verbo]
    c = comando.get(s)
    if not c:
        return "Non so farlo su questo sistema."
    _lancia(c)
    eventi.registra("sistema", nome + " richiesto")
    return frase


def alimentazione(messaggio):
    """Ritorna la risposta (di solito la domanda di conferma) o None se non è un comando di alimentazione."""
    basso = messaggio.lower()
    if RE_ANNULLA_SPEGNIMENTO.search(basso):
        if not e_locale():
            return "Posso gestirlo solo dal computer stesso."
        if platform.system() == "Windows":
            subprocess.Popen(["shutdown", "/a"])
            return "Annullato."
        subprocess.Popen(["shutdown", "-c"])
        return "Annullato."
    m = RE_ALIM.match(basso)
    if not m:
        return None
    if not e_locale():
        return "Questo comando lo eseguo solo dal computer stesso, non da remoto."
    verbo = {"spegni": "spegni", "riavvia": "riavvia", "blocca": "blocca"}.get(m.group(1), "sospendi")
    domanda = {"spegni": "Sta per spegnere il computer.", "riavvia": "Sta per riavviare il computer.",
               "sospendi": "Sta per mettere il computer in sospensione.", "blocca": "Sta per bloccare lo schermo."}[verbo]
    return chiedi_conferma(domanda, lambda: _alimentazione(verbo))


# ----------------------------------------------------------------------------------------------- media ---
VK = {"play": 0xB3, "avanti": 0xB0, "indietro": 0xB1, "su": 0xAF, "giu": 0xAE, "muto": 0xAD}
RE_MEDIA = [
    ("play", re.compile(r"\b(metti in pausa|pausa|riprendi|riproduci|fai partire|metti la musica|ferma la musica|stoppa la musica)\b.*?(?:musica|canzone|video|brano|traccia|riproduzione)?")),
    ("avanti", re.compile(r"\b(prossim[ao]|success\w+|salta|avanti)\b.*\b(canzone|brano|traccia|musica)\b")),
    ("indietro", re.compile(r"\b(precedente|indietro|torna)\b.*\b(canzone|brano|traccia|musica)\b")),
    ("su", re.compile(r"\b(alza|aumenta|più forte|sali|volume su)\b.*?(volume|musica|audio)?")),
    ("giu", re.compile(r"\b(abbassa|diminuisci|più piano|scendi|volume giù)\b.*?(volume|musica|audio)?")),
    ("muto", re.compile(r"\b(silenzia|togli l'audio del)\s+(il\s+)?(computer|pc)\b")),
]


def _tasto_windows(vk, volte=1):
    u = ctypes.windll.user32
    for _ in range(volte):
        u.keybd_event(vk, 0, 0, 0)
        u.keybd_event(vk, 0, 2, 0)


def _media(cmd, volte):
    s = platform.system()
    if s == "Windows":
        _tasto_windows(VK[cmd], volte if cmd in ("su", "giu") else 1)
        return True
    if s == "Darwin":
        delta = {"su": "+ 10", "giu": "- 10"}.get(cmd)
        if delta:
            subprocess.run(["osascript", "-e", f"set volume output volume ((output volume of (get volume settings)) {delta} * {volte})"])
            return True
        if cmd == "muto":
            subprocess.run(["osascript", "-e", "set volume with output muted"])
            return True
        return False
    azioni = {"play": ["playerctl", "play-pause"], "avanti": ["playerctl", "next"], "indietro": ["playerctl", "previous"],
              "su": ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "+8%"], "giu": ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "-8%"],
              "muto": ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"]}
    try:
        for _ in range(volte if cmd in ("su", "giu") else 1):
            subprocess.run(azioni[cmd], check=True, timeout=5)
        return True
    except Exception:
        return False


def media(messaggio):
    basso = messaggio.lower().strip()
    if len(basso.split()) > 9:
        return None
    for cmd, rx in RE_MEDIA:
        if rx.search(basso):
            if cmd == "play" and not re.search(r"\b(musica|canzone|video|brano|traccia|riproduzione|pausa|riprendi|riproduci)\b", basso):
                continue
            if not e_locale():
                return "I comandi per la musica e il volume li eseguo solo dal computer stesso."
            volte = 3 if re.search(r"\b(molto|tanto|di più)\b", basso) else 1
            return {"play": "Ecco.", "avanti": "Prossimo brano.", "indietro": "Brano precedente.", "su": "Alzo il volume.",
                    "giu": "Abbasso il volume.", "muto": "Audio silenziato."}[cmd] if _media(cmd, volte) else "Non riesco a controllare i media su questo computer."
    return None
