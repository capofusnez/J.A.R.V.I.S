"""Cervelli in cloud: Groq e Gemini. Ognuno prende (istruzioni, turni) e ritorna il testo della risposta o None."""
import json
import re
import urllib.request

import eventi
from impostazioni import env

MODELLI_GROQ = ("openai/gpt-oss-120b", "openai/gpt-oss-20b")
MODELLI_GEMINI = ("gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.5-flash")
URL_GROQ = "https://api.groq.com/openai/v1/chat/completions"
URL_GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"


def _post(url, corpo, intestazioni, attesa):
    richiesta = urllib.request.Request(url, json.dumps(corpo).encode(), intestazioni)
    with urllib.request.urlopen(richiesta, timeout=attesa) as r:
        return json.load(r)


def groq(istruzioni, turni, sforzo="low", massimo=800, attesa=20):
    chiave = env.get("GROQ_API_KEY")
    if not chiave:
        return None
    messaggi = [{"role": "system", "content": istruzioni}]
    for t in turni:
        if not t.get("riservato"):                 # posta e appunti non vanno mai a questo servizio
            messaggi.append({"role": "user" if t["ruolo"] == "user" else "assistant", "content": t["testo"]})
    for modello in MODELLI_GROQ:
        try:
            r = _post(URL_GROQ, {"model": modello, "messages": messaggi, "max_completion_tokens": massimo,
                                 "reasoning_effort": sforzo},
                      {"Content-Type": "application/json", "Authorization": "Bearer " + chiave,
                       "User-Agent": "jarvis-plus"}, attesa)
            testo = re.sub(r"<think>.*?</think>", "", r["choices"][0]["message"].get("content") or "", flags=re.S).strip()
            if testo:
                return testo
        except Exception as e:
            eventi.registra("errore", f"Groq {modello}: {str(e)[:80]}")
    return None


def gemini(istruzioni, turni, attesa=25):
    chiave = env.get("GEMINI_API_KEY")
    if not chiave:
        return None
    corpo = {"system_instruction": {"parts": [{"text": istruzioni}]},
             "contents": [{"role": t["ruolo"], "parts": [{"text": t["testo"]}]} for t in turni]}
    for modello in MODELLI_GEMINI:
        try:
            r = _post(URL_GEMINI.format(modello), corpo, {"Content-Type": "application/json", "x-goog-api-key": chiave}, attesa)
            parti = r["candidates"][0]["content"].get("parts", [])
            testo = "".join(p.get("text", "") for p in parti if not p.get("thought")).strip()
            if testo:
                return testo
        except Exception as e:
            eventi.registra("errore", f"Gemini {modello}: {str(e)[:80]}")
    return None


def ha_chiavi():
    return [nome for nome, k in (("Groq", "GROQ_API_KEY"), ("Gemini", "GEMINI_API_KEY")) if env.get(k)]
