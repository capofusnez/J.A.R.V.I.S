"""Il motore del cervello: sceglie da solo tra cloud (Groq, Gemini) e locale (Ollama).

Regole della scelta automatica (MOTORE=auto):
  - normale: prima il cloud (veloce e leggero per il PC), se manca la rete o la chiave si passa al locale;
  - dati riservati (posta, appunti): prima il locale, così non escono dal computer;
  - senza nessuna chiave: solo locale.
MOTORE=cloud usa solo il cloud, MOTORE=locale solo Ollama.
Tiene traccia di cosa sta usando, per mostrarlo nella pagina.
"""
import threading
import time

import eventi
import ollama_locale
from impostazioni import env

_stato = {"tipo": "—", "nome": "—", "modello": "", "pensa": False, "dal": 0.0, "ultimo": 0.0}
_blocco = threading.Lock()


def stato():
    with _blocco:
        s = dict(_stato)
    s["modalita"] = modalita()
    s["cloud_chiavi"] = [n for n, k in (("Groq", "GROQ_API_KEY"), ("Gemini", "GEMINI_API_KEY")) if env.get(k)]
    s["locale_modello"] = ollama_locale.scegli_modello() if ollama_locale.disponibile() else None
    return s


def modalita():
    m = env.get("MOTORE", "auto").strip().lower()
    return m if m in ("auto", "cloud", "locale") else "auto"


def _inizio(tipo, nome):
    with _blocco:
        _stato.update(tipo=tipo, nome=nome, pensa=True, dal=time.time())
    eventi.registra("cervello", f"Penso con {nome} ({tipo})", tipo_motore=tipo)


def _fine(tipo, nome, modello=""):
    with _blocco:
        _stato.update(tipo=tipo, nome=nome, modello=modello, pensa=False, ultimo=time.time())
    eventi.registra("cervello", f"Risposto con {nome}{(' · ' + modello) if modello else ''}", tipo_motore=tipo)


def _storia_ollama(storia):
    return [{"role": "user" if t["ruolo"] == "user" else "assistant", "content": t["testo"]}
            for t in storia]


def rispondi(sistema, storia, cloud, riservato=False, massimo=None):
    """sistema: istruzioni complete; storia: lista di turni; cloud: [(nome, funzione senza argomenti)] in ordine di
    preferenza. Ritorna il testo oppure None."""
    m = modalita()
    ha_cloud = bool(cloud)

    def prova_cloud():
        for nome, fn in cloud:
            _inizio("cloud", nome)
            try:
                testo = fn()
            except Exception as e:
                testo = None
                eventi.registra("errore", f"{nome}: {str(e)[:100]}")
            if testo:
                _fine("cloud", nome)
                return testo
        return None

    def prova_locale():
        _inizio("locale", "Ollama")
        testo, modello = ollama_locale.chat(sistema, _storia_ollama(storia), massimo)
        if testo:
            _fine("locale", "Ollama", modello)
            return testo
        return None

    if m == "cloud":
        ordine = [prova_cloud]
    elif m == "locale":
        ordine = [prova_locale]
    elif riservato or not ha_cloud:
        ordine = [prova_locale, prova_cloud]
    else:
        ordine = [prova_cloud, prova_locale]
    for passo in ordine:
        testo = passo()
        if testo:
            return testo
    with _blocco:
        _stato["pensa"] = False
    eventi.registra("errore", "Nessun cervello ha risposto")
    return None
