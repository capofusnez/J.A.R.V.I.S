"""Impostazioni di Ultron: un solo file, impostazioni.json, che si modifica dalla pagina (ingranaggio).

Chi preferisce può mettere le stesse chiavi in un file .env accanto al programma (NOME=Mario): vale come valore di
partenza, e quello che si salva dalla pagina ha la precedenza. Anche le variabili d'ambiente con lo stesso nome valgono.
Senza nessuna chiave Ultron parte lo stesso e usa il cervello locale (Ollama).
"""
import json
import os
import sys
import threading
from pathlib import Path

CARTELLA = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
FILE_JSON = CARTELLA / "impostazioni.json"
FILE_ENV = CARTELLA / ".env"

MODIFICABILI = (
    "NOME", "TITOLO", "LAT", "LON",
    "MOTORE", "PRESTAZIONI", "MODELLO_LOCALE", "OLLAMA_URL",
    "GROQ_API_KEY", "GEMINI_API_KEY", "TAVILY_API_KEY",
    "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
    "GMAIL_INDIRIZZO", "GMAIL_PASSWORD_APP",
    "VOCE_LOCALE", "JARVIS_HOST", "JARVIS_PORTA", "AGGIORNAMENTI_AUTO",
    "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "PAROLA_RISVEGLIO", "VOCE_SOLO_MIA", "SOGLIA_VOCE",
)
SEGRETE = ("GROQ_API_KEY", "GEMINI_API_KEY", "TAVILY_API_KEY", "TELEGRAM_BOT_TOKEN", "GMAIL_PASSWORD_APP", "GOOGLE_CLIENT_SECRET")
_lucchetto = threading.Lock()


def _da_env_file():
    out = {}
    try:
        for riga in FILE_ENV.read_text(encoding="utf-8").splitlines():
            chiave, sep, valore = riga.partition("=")
            chiave = chiave.strip()
            if sep and chiave in MODIFICABILI and not chiave.startswith("#"):
                out[chiave] = valore.split(" #")[0].strip().strip("\"'")
    except OSError:
        pass
    return out


def _da_json():
    try:
        dati = json.loads(FILE_JSON.read_text(encoding="utf-8"))
        return {k: str(v) for k, v in dati.items() if k in MODIFICABILI}
    except (OSError, ValueError, AttributeError):
        return {}


class Valori(dict):
    def ricarica(self):
        tutto = _da_env_file()
        tutto.update(_da_json())
        tutto.update({k: os.environ[k] for k in MODIFICABILI if k in os.environ})
        self.clear()
        self.update(tutto)


env = Valori()
env.ricarica()


def salva(modifiche):
    """Salva i valori permessi (stringa vuota = cancella). Ritorna l'elenco delle chiavi toccate."""
    toccate = []
    with _lucchetto:
        try:
            dati = json.loads(FILE_JSON.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            dati = {}
        for chiave, valore in (modifiche or {}).items():
            if chiave not in MODIFICABILI:
                continue
            valore = str(valore).strip()
            if valore:
                dati[chiave] = valore
            elif chiave in dati:
                del dati[chiave]
            else:
                continue
            toccate.append(chiave)
        provvisorio = FILE_JSON.with_name(FILE_JSON.name + ".tmp")
        provvisorio.write_text(json.dumps(dati, ensure_ascii=False, indent=2), encoding="utf-8")
        provvisorio.replace(FILE_JSON)
        env.ricarica()
    return toccate


def per_la_pagina():
    """I valori per la pagina: dei segreti si dice solo se ci sono."""
    return {k: ({"presente": bool(env.get(k))} if k in SEGRETE else env.get(k, "")) for k in MODIFICABILI}


def nome_utente():
    return env.get("NOME", "").strip()


def titolo():
    return env.get("TITOLO", "").strip() or "signore"


def _numero(chiave, predefinito):
    try:
        return int(env.get(chiave, predefinito))
    except ValueError:
        return predefinito


PORTA = _numero("JARVIS_PORTA", 8765)
HOST = env.get("JARVIS_HOST", "127.0.0.1") or "127.0.0.1"
