"""Piccoli comandi del computer: aprire siti e programmi comuni. Funziona su Windows, Mac e Linux.

Solo azioni innocue e da un elenco chiuso (niente comandi liberi). Si attiva solo se la richiesta arriva dal computer
stesso (pagina aperta sul PC); da telefono o Telegram risponde che non è permesso.
"""
import platform
import re
import subprocess
import threading
import webbrowser

import eventi

_ctx = threading.local()
APP = {
    "calcolatrice": {"Windows": ["calc"], "Darwin": ["open", "-a", "Calculator"], "Linux": ["gnome-calculator"]},
    "blocco note": {"Windows": ["notepad"], "Darwin": ["open", "-a", "TextEdit"], "Linux": ["gedit"]},
    "esplora file": {"Windows": ["explorer"], "Darwin": ["open", "."], "Linux": ["xdg-open", "."]},
}
SITI = {"youtube": "https://www.youtube.com", "google": "https://www.google.com", "wikipedia": "https://it.wikipedia.org",
        "maps": "https://maps.google.com", "gmail": "https://mail.google.com"}


def imposta_locale(si):
    _ctx.locale = bool(si)


def esegui(messaggio):
    """Ritorna una risposta se il messaggio è un comando 'apri ...', altrimenti None."""
    m = re.match(r"^\s*(?:jarvis[, ]+|ultron[, ]+)?(?:apri|avvia|lancia)\s+(?:il |la |lo |l')?(.+?)[.!?]*\s*$", messaggio.lower())
    if not m:
        return None
    cosa = m.group(1).strip()
    sito = SITI.get(cosa)
    app = APP.get(cosa)
    if not sito and not app:
        return None
    if not getattr(_ctx, "locale", False):
        return "Posso aprire programmi solo dal computer stesso, non da remoto."
    try:
        if sito:
            webbrowser.open(sito)
        else:
            comando = app.get(platform.system())
            if not comando:
                return "Non so aprirlo su questo sistema."
            subprocess.Popen(comando)
        eventi.registra("sistema", f"Aperto {cosa}")
        return f"Apro {cosa}."
    except Exception as e:
        return f"Non ci sono riuscito: {str(e)[:60]}"
