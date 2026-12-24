"""Lettura dello schermo: «cosa c'è sullo schermo?». Cattura una schermata e la fa descrivere a un modello con visione.

Prima sceglie un modello locale con visione (Ollama: llava, moondream, qwen2.5vl, minicpm-v, gemma3...). Se non c'è usa
Gemini, ma solo dopo la conferma esplicita, perché l'immagine lascerebbe il computer. Serve Pillow (ImageGrab).
"""
import base64
import io
import json
import re
import urllib.request

import cloud
import ollama_locale
from impostazioni import env

RE_SCHERMO = re.compile(r"\b(cosa c'è sullo schermo|cosa vedi sullo schermo|leggi (?:lo )?schermo|leggimi lo schermo|guarda lo schermo|"
                        r"descrivi lo schermo|cosa sto guardando|cosa sto vedendo|cosa c'è qui sullo schermo)\b")
VISIONE = ("llava", "moondream", "vl", "minicpm-v", "gemma3", "vision", "bakllava", "llama3.2-vision")


def cattura(max_lato=1280):
    from PIL import ImageGrab
    img = ImageGrab.grab().convert("RGB")
    if max(img.size) > max_lato:
        img.thumbnail((max_lato, max_lato))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=70)
    return buf.getvalue()


def modello_locale():
    for m in ollama_locale.installati():
        if any(k in m["nome"].lower() for k in VISIONE):
            return m["nome"]
    return None


def _con_ollama(modello, jpeg, domanda):
    corpo = json.dumps({"model": modello, "stream": False, "messages": [{"role": "user", "content": domanda,
                                                                         "images": [base64.b64encode(jpeg).decode()]}]}).encode()
    r = urllib.request.Request(ollama_locale.url() + "/api/chat", corpo, {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=180) as ris:
        return json.load(ris)["message"]["content"].strip()


def _con_gemini(jpeg, domanda):
    corpo = {"contents": [{"parts": [{"text": domanda}, {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(jpeg).decode()}}]}]}
    for modello in cloud.MODELLI_GEMINI:
        try:
            r = cloud._post(cloud.URL_GEMINI.format(modello), corpo,
                            {"Content-Type": "application/json", "x-goog-api-key": env["GEMINI_API_KEY"]}, 40)
            t = "".join(p.get("text", "") for p in r["candidates"][0]["content"].get("parts", []) if not p.get("thought")).strip()
            if t:
                return t
        except Exception:
            continue
    raise RuntimeError("Gemini non ha risposto")


DOMANDA = ("Descrivi in italiano, in tre frasi brevi e senza elenchi, cosa si vede in questa schermata: quale programma o sito è "
           "aperto e di cosa parla il contenuto principale. Se c'è testo importante, leggilo.")


def leggi(forza_cloud=False):
    """Ritorna il testo descrittivo. Solleva RuntimeError con un messaggio chiaro se non è possibile."""
    try:
        jpeg = cattura()
    except Exception as e:
        raise RuntimeError("Non riesco a catturare lo schermo (serve il pacchetto Pillow e un ambiente grafico): " + str(e)[:60])
    loc = None if forza_cloud else modello_locale()
    if loc:
        return _con_ollama(loc, jpeg, DOMANDA)
    if env.get("GEMINI_API_KEY"):
        return _con_gemini(jpeg, DOMANDA)
    raise RuntimeError("Per leggere lo schermo serve un modello locale con visione (per esempio «ollama pull moondream») o una chiave Gemini.")


def serve_il_cloud():
    return modello_locale() is None and bool(env.get("GEMINI_API_KEY"))
