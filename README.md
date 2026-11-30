# J.A.R.V.I.S. Plus

Assistente personale **in italiano**: pagina web con il nucleo animato, ascolto sempre attivo con parola di
risveglio, cervello **cloud + locale a scelta automatica**, e pensato per girare anche su **PC molto datati**.
Funziona su **Windows, Mac e Linux**, dal telefono (stessa rete) e da Telegram.

> Derivato da [jarvis-base](https://github.com/AndreaBuzzatti/jarvis-base) (MIT). Vedi `NOTICE`.

## Scarica

**[⬇ Jarvis.exe per Windows](https://github.com/capofusnez/J.A.R.V.I.S/releases/latest)** — doppio clic e parte, niente da installare.
Si aggiorna da solo: all'avvio e ogni 6 ore controlla le nuove versioni, le scarica, ne verifica l'integrità (SHA-256) e
si sostituisce. Si spegne da ⚙ › Aggiornamenti. Guida completa nella [Wiki](https://github.com/capofusnez/J.A.R.V.I.S/wiki).

## Come si presenta

<p align="center"><img src="docs/img/principale.jpg" alt="Pagina principale: nucleo animato, motore e pannello Elaborazione dati" width="900"></p>

**Pagina principale.** Il nucleo cambia stato (standby, ascolto, elaboro, parla). A destra la mappa **Motore** e il pannello
**Elaborazione dati**. In basso il pulsante **MIC/MUTO**, la chat e l'ingranaggio delle Impostazioni.

### Si vede quando ragiona, e con quale cervello
<p align="center"><img src="docs/img/ragiona-locale.jpg" alt="Jarvis sta ragionando in locale con Ollama" width="900"></p>

Mentre pensa, la mappa accende **CLOUD** o **LOCALE** e mostra il modello in uso; il pannello sotto racconta ogni passaggio.

### MIC / MUTO
<p align="center"><img src="docs/img/muto.jpg" alt="Microfono in MUTO: Jarvis è a riposo" width="900"></p>

In **MUTO** Jarvis è a riposo e non analizza l'audio. Si torna ad ascoltare premendo di nuovo il pulsante.

### Sul telefono
<p align="center"><img src="docs/img/telefono.jpg" alt="Jarvis sul telefono" width="300"></p>

Con `JARVIS_HOST=0.0.0.0` la stessa pagina si apre dal telefono, sulla rete di casa.

### Impostazioni
| | |
|---|---|
| <img src="docs/img/imp-generale.png" alt="Impostazioni: Generale"> **Generale** | <img src="docs/img/imp-cervello.png" alt="Impostazioni: Cervello"> **Cervello** e prestazioni |
| <img src="docs/img/imp-modelli.png" alt="Impostazioni: Modelli locali"> **Modelli locali**, con peso e download | <img src="docs/img/imp-voce.png" alt="Impostazioni: Voce"> **Voce** |
| <img src="docs/img/imp-moduli.png" alt="Impostazioni: Moduli"> **Moduli** | <img src="docs/img/imp-aggiornamenti.png" alt="Impostazioni: Aggiornamenti"> **Aggiornamenti** automatici |

## Cosa c'è di nuovo rispetto alla base

| | |
|---|---|
| 🧠 **Cervello a scelta automatica** | Groq e Gemini (cloud) **oppure** Ollama (locale). Di norma il cloud; se manca rete o chiave passa al locale. Posta e appunti vanno prima al locale, così non escono dal PC. Senza nessuna chiave funziona solo con Ollama. |
| 🪶 **Modalità leggera** | Su PC con ≤ 8 GB di RAM o ≤ 4 core si attiva da sola: contesto corto, risposte brevi, poca cronologia, un core libero, modello locale più piccolo. Si forza da ⚙ › Cervello. |
| 🎙️ **MIC / MUTO** | Un solo pulsante. Acceso: ascolta sempre la parola di risveglio. MUTO: l'audio non viene nemmeno analizzato (zero CPU) e Jarvis resta a riposo. Vale per la pagina e per l'orecchio Vosk. |
| ⚙ **Impostazioni** | Una pagina con tutto: nome, chiavi, cervello, prestazioni, modelli locali (peso in GB, scarica con avanzamento, annulla, cancella), voce, moduli, aggiornamenti. Si modifica solo dal computer su cui gira Jarvis. |
| 🗺️ **Motore dinamico** | Una mappa mostra se sta ragionando in **cloud** o in **locale**, e con quale modello. |
| 📟 **Elaborazione dati** | Un pannello in tempo reale: cosa ha sentito, con che cervello pensa, moduli eseguiti, errori. |
| 🧩 **Moduli** | «Crea un modulo che tira un dado»: il codice viene scritto, controllato e provato, poi si attiva con «installa dado» o dal pulsante. |
| 💻 **Comandi del PC** | «Apri la calcolatrice», «apri YouTube»: elenco chiuso e solo dal computer stesso. |
| 🔄 **Aggiornamenti** | Da GitHub Releases, con un clic. Non toccano chiavi, impostazioni, moduli e appunti. |

## Avvio rapido

1. Installa **Python 3.10+** e (facoltativo) [Ollama](https://ollama.com).
2. Windows: doppio clic su `avvia.bat`. Mac/Linux: `./avvia.sh`. La prima volta installa il necessario.
3. Si apre la pagina: premi ⚙ e inserisci nome e, se vuoi, le chiavi gratuite
   ([Groq](https://console.groq.com/keys), [Gemini](https://aistudio.google.com/apikey)). Oppure vai su
   *Modelli locali* e scarica un modello piccolo.
4. Facoltativo, per la voce e l'ascolto a microfono: `python scarica_modelli.py` (circa 400 MB).

PC molto vecchio? Avvia con `python avvia.py --senza-orecchio` e usa la pagina scrivendo.

## Eseguibile e release

L'exe lo compila GitHub da solo: basta creare un tag (`git tag v2.0.1 && git push origin v2.0.1`) e il flusso
`.github/workflows/release.yml` pubblica la release con `Jarvis.exe`. A mano: `python compila.py` (da Windows).
Metti accanto all'exe la cartella `modelli/` se vuoi voce e ascolto locali. Il repository degli aggiornamenti è in `versione.py`.

## Sicurezza

- Impostazioni, moduli, aggiornamenti e comandi del PC rispondono solo a richieste dal computer stesso.
- `JARVIS_HOST=0.0.0.0` apre la pagina alla rete di casa (solo chat e voce): mai a internet.
- I moduli generati passano un controllo (niente file, sistema o processi) e una prova in un processo a parte.
  È un filtro prudente, **non una sandbox perfetta**: installa solo moduli di cui capisci l'effetto.

## Cartelle

`server.py` cervello e pagina · `motore.py` scelta cloud/locale · `ollama_locale.py` modelli ·
`prestazioni.py` modalità leggera · `moduli.py` · `aggiornamenti.py` · `pc.py` · `ascolta_sveglia.py` orecchio ·
`web/` pagina · `jarvis_hud.py` HUD per Mac (versione della base, senza le novità)

Licenza MIT.
