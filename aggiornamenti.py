"""Aggiornamenti da GitHub Releases.

- Se Ultron gira come programma compilato (.exe su Windows, binario su Mac/Linux): scarica l'asset della release
  adatto al sistema e lo sostituisce al riavvio.
- Se gira dal codice: scarica il pacchetto della release e sovrascrive solo i file del programma; impostazioni, chiavi,
  moduli creati, modelli e appunti non si toccano mai.
Il controllo non scarica niente da solo: l'installazione parte solo da un comando esplicito.
"""
import hashlib
import io
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

import eventi
from impostazioni import CARTELLA, env
from versione import REPO_AGGIORNAMENTI, VERSIONE

API = os.environ.get("JARVIS_GITHUB_API", "https://api.github.com")
PROTETTI = {".env", "impostazioni.json", "moduli_utente", "modelli", "cervello", "cache_voce", "server.log",
            "posta_importanti.json", "sveglia_voce.txt", ".git", "server_jarvis.txt"}
CONGELATO = bool(getattr(sys, "frozen", False))
PRIMA_DI_RIAVVIARE = []          # funzioni da chiamare prima di chiudere (es. fermare i processi figli che bloccano l'exe)
OGNI_ORE = 6


def _numeri(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:4]) or (0,)


def _get(url, attesa=15):
    r = urllib.request.Request(url, headers={"User-Agent": "ultron", "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(r, timeout=attesa)


def controlla():
    """Ritorna dict: versione, ultima, nuova (bool), note, errore."""
    out = {"versione": VERSIONE, "ultima": VERSIONE, "nuova": False, "note": "", "errore": ""}
    try:
        rel = json.load(_get(f"{API}/repos/{REPO_AGGIORNAMENTI}/releases/latest"))
    except Exception as e:
        out["errore"] = "nessuna release raggiungibile" if "404" in str(e) else "GitHub non raggiungibile"
        return out
    out["ultima"] = (rel.get("tag_name") or "").lstrip("vV")
    out["note"] = (rel.get("body") or "")[:600]
    out["nuova"] = _numeri(out["ultima"]) > _numeri(VERSIONE)
    out["_rel"] = rel
    return out


def _asset_adatto(rel):
    s = platform.system().lower()
    chiavi = {"windows": (".exe",), "darwin": ("mac", "macos", "darwin"), "linux": ("linux",)}.get(s, ())
    adatti = [a for a in rel.get("assets", []) if any(k in a["name"].lower() for k in chiavi)
              and not a["name"].lower().endswith((".sha256", ".txt", ".md"))]
    mio = Path(sys.executable).name.lower() if CONGELATO else ""
    return next((a for a in adatti if a["name"].lower() == mio), adatti[0] if adatti else None)


def _scarica(url, atteso=None):
    dati = _get(url, 120).read()
    if atteso and hashlib.sha256(dati).hexdigest() != atteso.lower().replace("sha256:", ""):
        raise ValueError("controllo sha256 fallito")
    return dati


def installa():
    """Ritorna (ok, messaggio, riavvio_necessario)."""
    info = controlla()
    if info["errore"]:
        return False, info["errore"], False
    if not info["nuova"]:
        return True, "Sei già all'ultima versione.", False
    rel = info["_rel"]
    try:
        if CONGELATO:
            a = _asset_adatto(rel)
            if not a:
                return False, "nella release non c'è un file per questo sistema", False
            atteso = a.get("digest")
            if not atteso:                                   # file Ultron.exe.sha256 accanto all'exe
                for x in rel.get("assets", []):
                    if x["name"] == a["name"] + ".sha256":
                        atteso = _get(x["browser_download_url"]).read().decode().strip().split()[0]
            dati = _scarica(a["browser_download_url"], atteso)
            nuovo = Path(sys.executable).with_suffix(".nuovo")
            nuovo.write_bytes(dati)
            _scambia_eseguibile(nuovo)
            eventi.registra("sistema", f"Aggiornamento a {info['ultima']} pronto: riavvio")
            return True, f"Aggiornato alla {info['ultima']}. Riavvio in corso.", True
        dati = _scarica(rel["zipball_url"])
        n = _sovrascrivi(dati)
        eventi.registra("sistema", f"Aggiornamento a {info['ultima']}: {n} file")
        return True, f"Aggiornato alla {info['ultima']} ({n} file). Riavvia Ultron per usarla.", True
    except Exception as e:
        return False, "aggiornamento non riuscito: " + str(e)[:100], False


def _sovrascrivi(zip_bytes):
    n = 0
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        nomi = [i for i in z.infolist() if not i.is_dir()]
        radice = nomi[0].filename.split("/")[0] + "/" if nomi else ""
        for i in nomi:
            rel = i.filename[len(radice):] if i.filename.startswith(radice) else i.filename
            if not rel or rel.split("/")[0] in PROTETTI or ".." in Path(rel).parts:
                continue
            dest = (CARTELLA / rel).resolve()
            if CARTELLA.resolve() not in dest.parents:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(z.read(i))
            n += 1
    return n


def _scambia_eseguibile(nuovo):
    """Un programma non può sovrascrivere se stesso mentre gira: uno script lo fa dopo l'uscita e lo riavvia."""
    exe = Path(sys.executable)
    if platform.system() == "Windows":
        bat = Path(tempfile.gettempdir()) / "jarvis_aggiorna.bat"
        bat.write_text(f'@echo off\r\nset n=0\r\n:r\r\ntimeout /t 2 /nobreak >nul\r\nmove /y "{nuovo}" "{exe}" >nul 2>&1\r\n'
                       f'if errorlevel 1 (set /a n+=1 & if %n% LSS 30 goto r)\r\nstart "" "{exe}"\r\ndel "%~f0"\r\n')
        subprocess.Popen(["cmd", "/c", str(bat)], creationflags=0x08000000)
    else:
        sh = Path(tempfile.gettempdir()) / "jarvis_aggiorna.sh"
        sh.write_text(f'#!/bin/sh\nsleep 2\nmv -f "{nuovo}" "{exe}"\nchmod +x "{exe}"\n"{exe}" &\nrm -- "$0"\n')
        subprocess.Popen(["sh", str(sh)], start_new_session=True)


def riavvia_subito():
    """Chiude questo programma (dopo aver fermato i figli) così lo script può sostituire l'eseguibile."""
    for f in PRIMA_DI_RIAVVIARE:
        try:
            f()
        except Exception:
            pass
    os._exit(0)


def _ciclo_automatico():
    time.sleep(25)                                  # lascia partire tutto prima di controllare
    while True:
        try:
            if env.get("AGGIORNAMENTI_AUTO", "si").strip().lower() not in ("no", "0", "off", "spento"):
                info = controlla()
                if info["nuova"]:
                    if CONGELATO:
                        eventi.registra("sistema", f"Nuova versione {info['ultima']}: la scarico")
                        ok, msg, riavvio = installa()
                        eventi.registra("sistema", msg)
                        if ok and riavvio:
                            riavvia_subito()
                    else:
                        eventi.registra("sistema", f"Disponibile la versione {info['ultima']}: aggiorna da Impostazioni")
        except Exception as e:
            eventi.registra("errore", "Controllo aggiornamenti: " + str(e)[:80])
        time.sleep(OGNI_ORE * 3600)


def avvia_automatico():
    """Controlla GitHub all'avvio e ogni 6 ore. Con l'eseguibile scarica e installa da solo; dal codice avvisa soltanto."""
    threading.Thread(target=_ciclo_automatico, daemon=True).start()
