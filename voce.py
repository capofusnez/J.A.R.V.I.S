"""La voce di Jarvis: prima Kokoro in locale (gratuito, offline), altrimenti la voce di Gemini.

wav(testo) ritorna i byte di un file WAV; i file già generati restano in cache_voce/ per non rifarli.
"""
import base64
import hashlib
import io
import json
import re
import threading
import urllib.request
import wave
from pathlib import Path

import eventi
from impostazioni import CARTELLA, env

MODELLO = CARTELLA / "modelli" / "kokoro-v1.0.onnx"
VOCI_FILE = CARTELLA / "modelli" / "voices-v1.0.bin"
CACHE = CARTELLA / "cache_voce"
VOCI = {                                   # nome nella pagina -> miscela (voce, peso)
    "mista": (("im_nicola", 0.6), ("bm_george", 0.4)),
    "nicola": (("im_nicola", 1.0),),
    "sara": (("if_sara", 1.0),),
}
VELOCITA = 1.1
HZ = 24000
MODELLI_TTS_GEMINI = ("gemini-3.8-flash-lite-tts", "gemini-3.1-flash-tts-preview", "gemini-3.8-flash-tts")
_stato = {"kokoro": None, "scelta": None, "stile": None}
_lucchetto = threading.Lock()


def scelta():
    v = env.get("VOCE_LOCALE", "mista").strip().lower()
    return v if v in VOCI else "mista"


def _kokoro():
    if not (MODELLO.exists() and VOCI_FILE.exists()):
        raise RuntimeError("modelli della voce non scaricati")
    with _lucchetto:
        if _stato["kokoro"] is None:
            from kokoro_onnx import Kokoro
            _stato["kokoro"] = Kokoro(str(MODELLO), str(VOCI_FILE))
        if _stato["scelta"] != scelta():
            stile = None
            for nome, peso in VOCI[scelta()]:
                parte = _stato["kokoro"].get_voice_style(nome) * peso
                stile = parte if stile is None else stile + parte
            _stato["stile"], _stato["scelta"] = stile, scelta()
    return _stato["kokoro"], _stato["stile"]


def precarica():
    try:
        _kokoro()
    except Exception as e:
        eventi.registra("voce", "Voce locale non attiva: " + str(e)[:60])


def _wav(pcm):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(HZ)
        w.writeframes(pcm)
    return buf.getvalue()


def _locale(testo):
    import numpy as np
    k, stile = _kokoro()
    with _lucchetto:
        campioni, _ = k.create(testo, voice=stile, speed=VELOCITA, lang="it")
    return _wav((np.clip(campioni, -1, 1) * 32767).astype(np.int16).tobytes())


def _gemini(testo):
    chiave = env.get("GEMINI_API_KEY")
    if not chiave:
        raise RuntimeError("nessuna voce disponibile: scarica i modelli locali o inserisci la chiave Gemini")
    corpo = json.dumps({"contents": [{"parts": [{"text": "Say calmly and naturally, in Italian: " + testo}]}],
                        "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {
                            "prebuiltVoiceConfig": {"voiceName": "Alnilam"}}}}}).encode()
    ultimo = None
    for modello in MODELLI_TTS_GEMINI:
        try:
            r = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{modello}:generateContent", corpo,
                {"Content-Type": "application/json", "x-goog-api-key": chiave})
            with urllib.request.urlopen(r, timeout=60) as ris:
                dati = json.load(ris)
            return _wav(base64.b64decode(dati["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]))
        except Exception as e:
            ultimo = e
    raise RuntimeError(str(ultimo)[:80])


def wav(testo):
    testo = (testo or "").strip()[:600]
    if not testo:
        raise ValueError("testo vuoto")
    CACHE.mkdir(exist_ok=True)
    impronta = hashlib.sha1(f"{scelta()}|{testo}".encode()).hexdigest()
    file = CACHE / (impronta + ".wav")
    if file.exists():
        return file.read_bytes()
    try:
        audio = _locale(testo)
    except Exception:
        audio = _gemini(testo)
    file.write_bytes(audio)
    return audio


def a_pezzi(testo, massimo=140):
    """Divide un testo in frasi brevi, così la prima si sente subito mentre le altre si preparano."""
    frasi = [f.strip() for f in re.split(r"(?<=[.!?;:])\s+", (testo or "").strip()) if f.strip()]
    pezzi, corrente = [], ""
    for f in frasi:
        if corrente and len(corrente) + len(f) > massimo:
            pezzi.append(corrente)
            corrente = f
        else:
            corrente = (corrente + " " + f).strip()
    if corrente:
        pezzi.append(corrente)
    return pezzi
