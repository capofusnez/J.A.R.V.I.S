"""
Jarvis – dove si trova il server (per l'orecchio, ascolta_sveglia.py).
  1. se esiste la variabile JARVIS_SERVER, vale quella;
  2. altrimenti, se esiste il file server_jarvis.txt accanto a questi script, vale il suo contenuto;
  3. altrimenti è http://localhost:8765 (tutto sullo stesso computer).
Serve solo se il microfono è su un computer diverso da quello del server:
    echo http://indirizzo-del-server:8765 > server_jarvis.txt
"""
import os
from pathlib import Path


def indirizzo_server():
    valore = os.environ.get("JARVIS_SERVER", "").strip()
    if not valore:
        f = Path(__file__).resolve().parent / "server_jarvis.txt"
        try:
            valore = f.read_text().strip().splitlines()[0].strip()
        except Exception:
            valore = ""
    valore = (valore or "http://localhost:8765").rstrip("/")
    if not valore.startswith("http"):
        valore = "http://" + valore
    return valore


SERVER = indirizzo_server()
