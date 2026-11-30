"""Accende Jarvis su Windows, Mac e Linux (anche dall'eseguibile compilato).

    python avvia.py              server + pagina nel browser + orecchio col microfono (se i modelli ci sono)
    python avvia.py --senza-orecchio   solo server e pagina (utile sui PC più vecchi o senza microfono)

Le parti secondarie (orecchio, Telegram, posta) partono come processi separati di questo stesso programma
(--orecchio, --telegram, --posta) e si spengono con lui.
"""
import atexit
import os
import runpy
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
            import ascolta_sveglia
            return ascolta_sveglia.main()
        if a == "--telegram":
            return runpy.run_module("telegram_bot", run_name="__main__")
        if a == "--posta":
            return runpy.run_module("controlla_posta", run_name="__main__")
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
            urllib.request.urlopen(url + "/config", timeout=1)
            break
        except Exception:
            time.sleep(0.3)
    if "--senza-orecchio" not in sys.argv and (CARTELLA / "modelli" / "vosk-it").exists():
        figli.append(_figlio("--orecchio"))
    if env.get("TELEGRAM_BOT_TOKEN") and env.get("TELEGRAM_CHAT_ID"):
        figli.append(_figlio("--telegram"))
    if env.get("GMAIL_INDIRIZZO") and env.get("GMAIL_PASSWORD_APP"):
        figli.append(_figlio("--posta"))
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
