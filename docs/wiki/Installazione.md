# Installazione

## Windows (consigliato)
1. Scarica `Jarvis.exe` dalla [pagina delle release](https://github.com/capofusnez/J.A.R.V.I.S/releases/latest).
2. Mettilo in una cartella tua (es. `C:\Jarvis`): accanto a lui verranno salvati impostazioni, moduli e appunti.
3. Doppio clic. Si apre la pagina nel browser. Se Windows mostra un avviso, scegli *Maggiori informazioni › Esegui comunque*.

## Dal codice (Windows, Mac, Linux)
- Serve Python 3.10 o più recente.
- Windows: `avvia.bat`. Mac e Linux: `./avvia.sh`. La prima volta installa il necessario.
- Solo server e pagina, senza microfono: `python avvia.py --senza-orecchio`.

## Voce e ascolto locali (facoltativo)
`python scarica_modelli.py` scarica circa 400 MB: la voce Kokoro e il riconoscimento Vosk. Con l'exe metti la cartella
`modelli/` accanto a `Jarvis.exe`.

## Cervello locale (facoltativo)
Installa [Ollama](https://ollama.com), poi da ⚙ › Modelli locali scarica un modello.
