"""Impostazioni di Jarvis Plus.

Due fonti, la seconda vince sulla prima:
  1. il file .env (facoltativo, vedi .env.example);
  2. il file impostazioni.json, che si modifica dalla pagina "Impostazioni" senza toccare file a mano.

Senza nessuna chiave Jarvis parte lo stesso: usa il cervello locale (Ollama) se c'è.
Ogni programma fa:  from impostazioni import env, nome_utente
"""
import json
import os
import sys
import threading
from pathlib import Path

if getattr(sys, "frozen", False):                    # eseguibile compilato: i dati stanno accanto all'exe
    CARTELLA = Path(sys.executable).resolve().parent
else:
    CARTELLA = Path(__file__).resolve().parent
FILE_ENV = CARTELLA / ".env"
FILE_JSON = CARTELLA / "impostazioni.json"
_blocco = threading.Lock()

# Chiavi che la pagina può modificare (e solo queste): nome -> descrizione breve
CHIAVI_MODIFICABILI = {
    "NOME", "TITOLO", "LAT", "LON", "GROQ_API_KEY", "GEMINI_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
    "MOTORE", "PRESTAZIONI", "MODELLO_LOCALE", "OLLAMA_URL", "VOCE_LOCALE", "JARVIS_HOST", "JARVIS_PORTA",
    "AGGIORNAMENTI_AUTO", "TAVILY_API_KEY",
}
SEGRETE = {"GROQ_API_KEY", "GEMINI_API_KEY", "TELEGRAM_BOT_TOKEN", "TAVILY_API_KEY"}


def _leggi_env():
    valori = {}
    if FILE_ENV.exists():
        for riga in FILE_ENV.read_text(encoding="utf-8").splitlines():
            riga = riga.strip()
            if "=" in riga and not riga.startswith("#"):
                chiave, valore = riga.split("=", 1)
                valore = valore.split(" #", 1)[0].split("\t#", 1)[0]
                valori[chiave.strip()] = valore.strip().strip('"').strip("'")
    return valori


def _leggi_json():
    try:
        dati = json.loads(FILE_JSON.read_text(encoding="utf-8"))
        return {k: str(v) for k, v in dati.items() if k in CHIAVI_MODIFICABILI}
    except (OSError, ValueError, AttributeError):
        return {}


class _Env(dict):
    """Dizionario che si può ricaricare a caldo quando cambiano le impostazioni."""

    def ricarica(self):
        nuovo = _leggi_env()
        nuovo.update(_leggi_json())
        for k in list(os.environ):                   # le variabili d'ambiente JARVIS_* hanno la precedenza
            if k in CHIAVI_MODIFICABILI:
                nuovo[k] = os.environ[k]
        self.clear()
        self.update(nuovo)


env = _Env()
env.ricarica()


def salva(modifiche):
    """Scrive in impostazioni.json le chiavi permesse. Un valore vuoto cancella la chiave. Ritorna le chiavi cambiate."""
    with _blocco:
        try:
            attuali = json.loads(FILE_JSON.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            attuali = {}
        cambiate = []
        for k, v in (modifiche or {}).items():
            if k not in CHIAVI_MODIFICABILI:
                continue
            v = str(v).strip()
            if v == "" and k not in attuali:
                continue
            if v == "":
                attuali.pop(k, None)
            else:
                attuali[k] = v
            cambiate.append(k)
        tmp = FILE_JSON.with_suffix(".tmp")
        tmp.write_text(json.dumps(attuali, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(FILE_JSON)
        env.ricarica()
    return cambiate


def pubbliche():
    """Impostazioni per la pagina: i segreti non escono mai, si vede solo se sono presenti."""
    out = {}
    for k in sorted(CHIAVI_MODIFICABILI):
        if k in SEGRETE:
            out[k] = {"presente": bool(env.get(k))}
        else:
            out[k] = env.get(k, "")
    return out


def nome_utente():
    return env.get("NOME", "").strip()


def titolo():
    return env.get("TITOLO", "signore").strip() or "signore"


def porta():
    try:
        return int(env.get("JARVIS_PORTA", "8765"))
    except ValueError:
        return 8765


PORTA = porta()
HOST = env.get("JARVIS_HOST", "127.0.0.1")
