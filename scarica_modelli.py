"""Scarica i modelli gratuiti che girano sul computer (circa 400 MB). Funziona ovunque: python scarica_modelli.py
  - Kokoro (voce di Jarvis)         -> modelli/kokoro-v1.0.onnx, modelli/voices-v1.0.bin
  - Vosk italiano (parola di risveglio) -> modelli/vosk-it
"""
import shutil
import urllib.request
import zipfile
from pathlib import Path

M = Path(__file__).resolve().parent / "modelli"
K = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"


def scarica(url, dest):
    print("Scarico", dest.name, "...", flush=True)
    with urllib.request.urlopen(url, timeout=60) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)


M.mkdir(exist_ok=True)
for nome in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
    if not (M / nome).exists():
        scarica(K + nome, M / nome)
if not (M / "vosk-it").exists():
    zip_ = M / "vosk-it.zip"
    scarica("https://alphacephei.com/vosk/models/vosk-model-small-it-0.22.zip", zip_)
    with zipfile.ZipFile(zip_) as z:
        z.extractall(M)
    (M / "vosk-model-small-it-0.22").rename(M / "vosk-it")
    zip_.unlink()
print("Modelli pronti in", M)
