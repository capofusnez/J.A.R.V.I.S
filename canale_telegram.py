"""Telegram: Jarvis risponde ai messaggi del tuo bot e può inviarti testi (long polling, nessun server pubblico)."""
import json
import threading
import time
import urllib.parse
import urllib.request

import eventi
from impostazioni import env

_avviato = threading.Event()


def configurato():
    return bool(env.get("TELEGRAM_BOT_TOKEN") and env.get("TELEGRAM_CHAT_ID"))


def _api(metodo, dati=None, attesa=40):
    url = f"https://api.telegram.org/bot{env['TELEGRAM_BOT_TOKEN']}/{metodo}"
    corpo = urllib.parse.urlencode(dati or {}).encode()
    with urllib.request.urlopen(urllib.request.Request(url, corpo), timeout=attesa) as r:
        return json.load(r)


def invia(testo):
    """Manda un testo alla chat configurata (a pezzi se è lungo). Ritorna True se è partito."""
    if not configurato():
        return False
    try:
        for i in range(0, len(testo), 3800):
            _api("sendMessage", {"chat_id": env["TELEGRAM_CHAT_ID"], "text": testo[i:i + 3800]}, 20)
        return True
    except Exception as e:
        eventi.registra("errore", "Telegram: " + str(e)[:80])
        return False


def _ciclo(rispondi):
    ultimo = 0
    while True:
        if not configurato():
            time.sleep(10)
            continue
        try:
            r = _api("getUpdates", {"offset": ultimo + 1, "timeout": 30}, 45)
            for u in r.get("result", []):
                ultimo = u["update_id"]
                m = u.get("message") or {}
                if str((m.get("chat") or {}).get("id")) != str(env.get("TELEGRAM_CHAT_ID")) or not m.get("text"):
                    continue                                 # solo la tua chat: gli altri vengono ignorati
                eventi.registra("ascolto", "Telegram: " + m["text"][:80])
                invia(rispondi(m["text"]))
        except Exception:
            time.sleep(8)


def avvia(rispondi):
    """Parte in un thread; rispondi(testo) -> testo. Si ferma da solo se Telegram non è configurato."""
    if _avviato.is_set():
        return
    _avviato.set()
    threading.Thread(target=_ciclo, args=(rispondi,), daemon=True).start()
