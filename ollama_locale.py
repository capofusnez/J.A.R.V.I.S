"""Cervello locale: parla con Ollama (https://ollama.com) sul proprio computer.

Funzioni: elenco modelli installati, scarico (pull) con avanzamento e annullamento, cancellazione, chat.
Se Ollama non è installato o non è acceso tutto risponde "non disponibile" senza rompere nulla.
"""
import json
import threading
import urllib.error
import urllib.request

import eventi
import prestazioni
from impostazioni import env

SUGGERITI = [
    {"nome": "qwen2.5:1.5b", "gb": 1.0, "nota": "velocissimo, per PC molto vecchi"},
    {"nome": "llama3.2:3b", "gb": 2.0, "nota": "buon equilibrio, consigliato"},
    {"nome": "qwen2.5:3b", "gb": 1.9, "nota": "bravo in italiano"},
    {"nome": "gemma2:2b", "gb": 1.6, "nota": "leggero e preciso"},
    {"nome": "qwen2.5:7b", "gb": 4.7, "nota": "più capace, serve un PC recente"},
]


def url():
    return (env.get("OLLAMA_URL") or "http://127.0.0.1:11434").rstrip("/")


def _chiama(percorso, dati=None, attesa=5, metodo=None):
    corpo = json.dumps(dati).encode() if dati is not None else None
    r = urllib.request.Request(url() + percorso, corpo, {"Content-Type": "application/json"}, method=metodo)
    return urllib.request.urlopen(r, timeout=attesa)


def disponibile():
    try:
        _chiama("/api/tags", attesa=1.5).read()
        return True
    except Exception:
        return False


def installati():
    try:
        r = json.load(_chiama("/api/tags", attesa=4))
    except Exception:
        return []
    return [{"nome": m["name"], "gb": round(m.get("size", 0) / 1024 ** 3, 2)} for m in r.get("models", [])]


def scegli_modello():
    """Il modello impostato, se c'è; altrimenti il più adatto tra gli installati (in leggera: il più piccolo ammesso)."""
    voluto = env.get("MODELLO_LOCALE", "").strip()
    elenco = installati()
    nomi = [m["nome"] for m in elenco]
    if voluto and (voluto in nomi or voluto + ":latest" in nomi):
        return voluto
    if not elenco:
        return None
    if prestazioni.leggero():
        ok = [m for m in elenco if m["gb"] <= prestazioni.GB_MAX_LEGGERO] or elenco
        return min(ok, key=lambda m: m["gb"])["nome"]
    return max(elenco, key=lambda m: m["gb"])["nome"]


def chat(sistema, messaggi, massimo=None):
    """messaggi: [{"role": "user"|"assistant", "content": ...}]. Ritorna (testo, modello) oppure (None, None)."""
    modello = scegli_modello()
    if not modello:
        return None, None
    p = prestazioni.profilo()
    opzioni = {"num_ctx": p["num_ctx"], "num_predict": min(massimo, p["risposta_max"]) if massimo else p["risposta"]}
    if p["thread"]:
        opzioni["num_thread"] = p["thread"]
    msg = [{"role": "system", "content": sistema}] + messaggi[-(p["storia"]):]
    try:
        r = json.load(_chiama("/api/chat", {"model": modello, "messages": msg, "stream": False, "options": opzioni,
                                            "keep_alive": "10m"}, attesa=p["attesa_locale"]))
        testo = (r.get("message") or {}).get("content", "").strip()
        return (testo or None), modello
    except Exception as e:
        eventi.registra("errore", f"Ollama: {str(e)[:100]}")
        return None, None


# ------------------------------------------------------------------------ scarico modelli ---
_scarichi = {}                       # nome -> {"fatto": bool, "pct": int, "errore": str, "annulla": Event}
_blocco = threading.Lock()


def scarica(nome):
    with _blocco:
        s = _scarichi.get(nome)
        if s and not s["fatto"]:
            return
        s = _scarichi[nome] = {"fatto": False, "pct": 0, "errore": "", "annulla": threading.Event()}

    def lavoro():
        try:
            r = _chiama("/api/pull", {"name": nome, "stream": True}, attesa=30)
            for riga in r:
                if s["annulla"].is_set():
                    s["errore"] = "annullato"
                    r.close()
                    return
                d = json.loads(riga or b"{}")
                if d.get("error"):
                    s["errore"] = d["error"]
                    return
                if d.get("total"):
                    s["pct"] = int(100 * d.get("completed", 0) / d["total"])
            s["pct"] = 100
            eventi.registra("modello", f"Scaricato {nome}")
        except Exception as e:
            s["errore"] = str(e)[:150]
        finally:
            s["fatto"] = True

    threading.Thread(target=lavoro, daemon=True).start()


def annulla(nome):
    s = _scarichi.get(nome)
    if s:
        s["annulla"].set()


def stato_scarichi():
    return {k: {"fatto": v["fatto"], "pct": v["pct"], "errore": v["errore"]} for k, v in _scarichi.items()}


def cancella(nome):
    try:
        _chiama("/api/delete", {"name": nome}, attesa=15, metodo="DELETE").read()
        return True
    except Exception as e:
        eventi.registra("errore", f"Cancellazione {nome}: {str(e)[:80]}")
        return False
