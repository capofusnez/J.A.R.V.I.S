"""Crea l'eseguibile (Windows .exe, Mac/Linux binario) con PyInstaller:  python compila.py
Il risultato è in dist/. Accanto all'eseguibile vanno messi (se li vuoi) modelli/ e .env.
Per Windows e Mac si compila sul sistema stesso: un .exe si crea solo da Windows."""
import subprocess
import sys

NASCOSTI = ["server", "agente", "cloud", "meteo", "voce", "appunti", "posta", "canale_telegram", "orecchio", "eventi",
            "motore", "moduli", "ollama_locale", "prestazioni", "aggiornamenti", "versione", "pc", "impostazioni",
            "sounddevice", "vosk", "kokoro_onnx", "psutil", "numpy", "azioni", "promemoria", "schermo", "impronta",
            "servizi_google", "PIL", "PIL.ImageGrab"]
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--name", "Ultron", "--add-data",
       "web" + (";" if sys.platform == "win32" else ":") + "web"]
for n in NASCOSTI:
    cmd += ["--hidden-import", n]
for n in ("vosk", "kokoro_onnx", "onnxruntime", "espeakng_loader", "phonemizer", "language_tags", "sounddevice", "_sounddevice_data"):
    cmd += ["--collect-all", n]            # librerie con file nativi/dati: vanno incluse per intero
cmd.append("avvia.py")
sys.exit(subprocess.call(cmd))
