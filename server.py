"""Il server di Jarvis: serve la pagina web e le API JSON. Solo libreria standard.

Si avvia con avvia.py (o `python server.py`). Le operazioni di gestione (impostazioni, modelli, moduli, aggiornamenti)
sono accettate solo dal computer stesso; chat e voce anche dai dispositivi di casa se JARVIS_HOST lo permette.
"""
import json
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import agente
import aggiornamenti
import appunti
import canale_telegram
import cloud
import eventi
import impostazioni
import meteo
import moduli
import motore
import ollama_locale
import prestazioni
import versione
import voce
from impostazioni import CARTELLA, HOST, PORTA

PAGINA = Path(getattr(sys, "_MEIPASS", CARTELLA)) / "web"
TIPI = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
        ".png": "image/png", ".ico": "image/x-icon", ".json": "application/manifest+json", ".svg": "image/svg+xml"}
DURATE = {"ascolto": 15, "elabora": 120, "parla": 120}

stato_interazione = {"stato": "riposo", "fino": 0.0}
muto = {"attivo": False}
orecchio = {"visto": 0.0}          # l'orecchio (microfono) manda un segnale ogni secondo circa


def imposta_interazione(nuovo, secondi=None):
    stato_interazione.update(stato=nuovo, fino=time.time() + (secondi if secondi is not None else DURATE.get(nuovo, 0)))


def interazione():
    if stato_interazione["stato"] != "riposo" and time.time() > stato_interazione["fino"]:
        imposta_interazione("riposo")
    return stato_interazione["stato"]


def imposta_muto(valore):
    muto["attivo"] = bool(valore)
    eventi.registra("ascolto", "MUTO: a riposo" if valore else "Microfono attivo: attendo la parola di risveglio")
    if valore:
        imposta_interazione("riposo")


def stato_generale():
    return {
        "versione": versione.VERSIONE, "muto": muto["attivo"], "interazione": interazione(),
        "profondo": agente.modalita_profonda(), "motore": motore.stato(),
        "orecchio": time.time() - orecchio["visto"] < 5,
        "servizi": [
            {"nome": "Cloud", "ok": bool(cloud.ha_chiavi()), "nota": ", ".join(cloud.ha_chiavi()) or "nessuna chiave"},
            {"nome": "Locale", "ok": ollama_locale.disponibile(), "nota": ollama_locale.scegli_modello() or "Ollama spento"},
            {"nome": "Telegram", "ok": canale_telegram.configurato(), "nota": "" if canale_telegram.configurato() else "non configurato"},
        ],
        "appunti_usati": agente.ultimo_uso["appunti"],
        "nome": impostazioni.nome_utente(), "titolo": impostazioni.titolo(),
    }


def dati_modelli():
    inst = ollama_locale.installati()
    nomi = {m["nome"] for m in inst}
    consigliati = [dict(m, installato=m["nome"] in nomi or m["nome"] + ":latest" in nomi) for m in ollama_locale.SUGGERITI]
    return {"ollama": ollama_locale.disponibile(), "installati": inst, "suggeriti": consigliati,
            "scarichi": ollama_locale.stato_scarichi(), "attivo": ollama_locale.scegli_modello(),
            "motore": motore.stato(), "hardware": prestazioni.hardware(), "profilo": prestazioni.profilo()}


def gestione(percorso, d):
    """POST di gestione (solo dal computer stesso)."""
    azione = d.get("azione", "")
    if percorso == "/api/impostazioni":
        toccate = impostazioni.salva(d.get("valori", {}))
        eventi.registra("sistema", "Impostazioni salvate: " + (", ".join(toccate) or "nessuna modifica"))
        if any(k.startswith("TELEGRAM") for k in toccate):
            canale_telegram.avvia(lambda t: agente.rispondi(t))
        return {"ok": True, "toccate": toccate, "riavvio": any(k in toccate for k in ("JARVIS_HOST", "JARVIS_PORTA"))}
    if percorso == "/api/modelli":
        nome = str(d.get("nome", ""))[:80]
        if not nome or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:/-" for c in nome):
            return {"ok": False, "errore": "nome non valido"}
        if azione == "scarica":
            ollama_locale.scarica(nome)
        elif azione == "annulla":
            ollama_locale.annulla(nome)
        elif azione == "cancella":
            return {"ok": ollama_locale.cancella(nome)}
        elif azione == "usa":
            impostazioni.salva({"MODELLO_LOCALE": nome})
        return {"ok": True}
    if percorso == "/api/moduli":
        nome = str(d.get("nome", ""))
        if azione == "installa":
            return {"ok": moduli.installa(nome)}
        if azione == "rimuovi":
            return {"ok": moduli.rimuovi(nome, bool(d.get("in_attesa")))}
        if azione == "crea":
            return moduli.crea(str(d.get("descrizione", ""))[:400],
                               lambda sis, ric: agente.pensa(turni=[{"ruolo": "user", "testo": ric}], sistema=sis,
                                                             massimo=900, attesa=60))
    if percorso == "/api/aggiornamenti" and azione == "installa":
        ok, messaggio, riavvio = aggiornamenti.installa()
        if riavvio and aggiornamenti.CONGELATO:
            threading.Timer(1.0, aggiornamenti.riavvia_subito).start()
        return {"ok": ok, "messaggio": messaggio, "riavvio": riavvio}
    return {"ok": False}


class Gestore(BaseHTTPRequestHandler):
    def _dal_computer(self):
        return self.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

    def _json(self, dati, codice=200):
        corpo = json.dumps(dati, ensure_ascii=False).encode()
        self.send_response(codice)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def _file(self, percorso):
        relativo = "index.html" if percorso in ("/", "") else percorso.lstrip("/")
        file = (PAGINA / relativo).resolve()
        if PAGINA.resolve() not in file.parents or not file.is_file():
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", TIPI.get(file.suffix, "application/octet-stream"))
        self.end_headers()
        self.wfile.write(file.read_bytes())

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(url.query)
        p = url.path
        if not p.startswith("/api/"):
            return self._file(p)
        if p == "/api/ping":
            return self._json({"ok": True})
        if p == "/api/stato":
            return self._json(stato_generale())
        if p == "/api/eventi":
            ultimo = int((q.get("dopo") or ["0"])[0] or 0)
            return self._json({"eventi": eventi.dopo(ultimo), "motore": motore.stato(), "muto": muto["attivo"]})
        if p == "/api/meteo":
            return self._json(meteo.dati() or {})
        if p == "/api/appunti":
            return self._json(appunti.collegamenti())
        if p == "/api/rientro":
            return self._json({"testo": agente.benvenuto_a_casa()})
        if p == "/api/tts":
            try:
                audio = voce.wav((q.get("t") or [""])[0])
            except Exception as e:
                eventi.registra("errore", "Voce: " + str(e)[:80])
                self.send_response(503)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.end_headers()
            self.wfile.write(audio)
            return
        if p == "/api/impostazioni":
            return self._json({"valori": impostazioni.per_la_pagina(), "voci": list(voce.VOCI), "voce": voce.scelta(),
                               "versione": versione.VERSIONE, "modificabile": self._dal_computer()})
        if p == "/api/modelli":
            return self._json(dati_modelli())
        if p == "/api/moduli":
            return self._json({"moduli": moduli.elenco(), "modificabile": self._dal_computer()})
        if p == "/api/aggiornamenti":
            r = aggiornamenti.controlla()
            r.pop("_rel", None)
            return self._json(dict(r, repo=versione.REPO_AGGIORNAMENTI, congelato=aggiornamenti.CONGELATO))
        self.send_response(404)
        self.end_headers()

    def do_POST(self):
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            return self._json({"errore": "richiesta non valida"}, 400)
        p = self.path
        if p in ("/api/impostazioni", "/api/modelli", "/api/moduli", "/api/aggiornamenti"):
            if not self._dal_computer():
                return self._json({"errore": "Questa operazione si fa solo dal computer su cui gira Jarvis."}, 403)
            return self._json(gestione(p, d))
        if p == "/api/chat":
            imposta_interazione("elabora")
            try:
                testo = agente.rispondi(d.get("messaggio", ""), locale=self._dal_computer())
            finally:
                imposta_interazione("riposo")
            return self._json({"risposta": testo, "pezzi": voce.a_pezzi(testo), "appunti": agente.ultimo_uso["appunti"]})
        if p == "/api/orecchio":
            orecchio["visto"] = time.time()
            return self._json({"muto": muto["attivo"]})
        if p == "/api/muto":
            imposta_muto(d.get("muto", not muto["attivo"]))
            return self._json({"muto": muto["attivo"]})
        if p == "/api/interazione":
            nuovo = d.get("stato")
            if nuovo == "fine_ascolto":
                if interazione() == "ascolto":
                    imposta_interazione("riposo")
            elif nuovo in DURATE or nuovo == "riposo":
                imposta_interazione(nuovo, float(d["secondi"]) if d.get("secondi") else None)
            return self._json({})
        if p == "/api/profondo":
            agente.imposta_profonda(d.get("attiva", False))
            return self._json({"profondo": agente.modalita_profonda()})
        self.send_response(404)
        self.end_headers()

    def log_message(self, *a):
        pass


def avvia():
    threading.Thread(target=voce.precarica, daemon=True).start()
    threading.Thread(target=ollama_locale.disponibile, daemon=True).start()
    canale_telegram.avvia(lambda t: agente.rispondi(t))
    aggiornamenti.avvia_automatico()
    eventi.registra("sistema", f"Jarvis {versione.VERSIONE} acceso · prestazioni {prestazioni.profilo()['nome']}")
    print(f"Jarvis è pronto su http://localhost:{PORTA}" + (" (aperto alla rete di casa)" if HOST != "127.0.0.1" else ""), flush=True)
    ThreadingHTTPServer((HOST, PORTA), Gestore).serve_forever()


if __name__ == "__main__":
    avvia()
