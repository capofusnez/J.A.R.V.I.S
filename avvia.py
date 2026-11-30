"""Accende Jarvis su Windows, Mac e Linux (anche dall'eseguibile compilato).

    python avvia.py              server + pagina nel browser + orecchio col microfono (se i modelli ci sono)
    python avvia.py --senza-orecchio   solo server e pagina (utile sui PC più vecchi o senza microfono)

L'orecchio parte come processo separato di questo stesso programma (--orecchio) e si spegne con lui.
Telegram e posta girano dentro il server.
"""
import atexit
import os
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser


def _figlio(argomento):
    if getattr(sys, "frozen", False):
        return subprocess.Popen([sys.executable, argomento])
    return subprocess.Popen([sys.executable, os.path.abspath(__file__), argomento])


def main():
    if len(sys.argv) > 1:
        a = sys.argv[1]
        if a == "--orecchio":
            import orecchio
            return orecchio.main()
    import server
    from impostazioni import CARTELLA, env

    figli = []
    def ferma_figli():
        for f in figli:
            if f.poll() is None:
                f.terminate()
        for f in figli:
            try:
                f.wait(timeout=5)
            except Exception:
                pass
    atexit.register(ferma_figli)
    import aggiornamenti
    aggiornamenti.PRIMA_DI_RIAVVIARE.append(ferma_figli)
    threading.Thread(target=server.avvia, daemon=True).start()
    url = f"http://localhost:{server.PORTA}"
    for _ in range(40):                                   # aspetta che il server risponda
        try:
            urllib.request.urlopen(url + "/api/stato", timeout=1)
            break
        except Exception:
            time.sleep(0.3)
    if "--senza-orecchio" not in sys.argv and (CARTELLA / "modelli" / "vosk-it").exists():
        figli.append(_figlio("--orecchio"))
    if "--senza-browser" not in sys.argv:
        webbrowser.open(url)
    print(f"Jarvis acceso su {url}  (chiudi questa finestra per spegnerlo)", flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
