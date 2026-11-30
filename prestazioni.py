"""Prestazioni: Jarvis si adatta al computer su cui gira.

Tre modi (impostazione PRESTAZIONI): "auto" (default), "leggera", "normale".
In "leggera" tutto è più piccolo: contesto corto, risposte brevi, poca cronologia, un core lasciato al sistema.
In "auto" la scelta dipende da RAM e core: PC con <= 8 GB o <= 4 core fisici vanno in leggera.
"""
import os

from impostazioni import env

MODI = ("auto", "leggera", "normale")
GB_MAX_LEGGERO = 4.6          # in leggera non si scelgono da soli modelli locali più grandi di così


def hardware():
    try:
        import psutil
        ram = psutil.virtual_memory().total / 1024 ** 3
        logici = psutil.cpu_count(logical=True) or 4
        fisici = psutil.cpu_count(logical=False) or max(1, logici // 2)
    except Exception:
        logici = os.cpu_count() or 4
        fisici = max(1, logici // 2)
        ram = _ram_senza_psutil()
    return {"ram_gb": round(ram, 1), "core": fisici, "thread": logici}


def _ram_senza_psutil():
    try:                                              # Linux
        with open("/proc/meminfo") as f:
            return int(f.readline().split()[1]) / 1024 ** 2
    except Exception:
        return 8.0


def modo():
    m = env.get("PRESTAZIONI", "auto").strip().lower()
    return {"light": "leggera", "normal": "normale"}.get(m, m) if m in MODI + ("light", "normal") else "auto"


def leggero():
    m = modo()
    if m != "auto":
        return m == "leggera"
    hw = hardware()
    return hw["ram_gb"] <= 8.5 or hw["core"] <= 4


def profilo():
    hw = hardware()
    if leggero():
        return {"nome": "leggera", "leggera": True, "num_ctx": 4096, "risposta": 160, "risposta_max": 400,
                "storia": 6, "thread": max(1, hw["core"] - 1) if hw["core"] > 2 else hw["core"], "attesa_locale": 90}
    return {"nome": "normale", "leggera": False, "num_ctx": 8192, "risposta": 350, "risposta_max": 800,
            "storia": 14, "thread": 0, "attesa_locale": 60}
