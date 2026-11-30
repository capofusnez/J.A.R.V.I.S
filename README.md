# J.A.R.V.I.S. Plus

Assistente personale **in italiano**: una pagina web con il «reattore» animato, ascolto sempre attivo con parola di
risveglio, cervello **cloud + locale a scelta automatica**, pensato per girare anche su **PC molto datati**.
Funziona su **Windows, Mac e Linux**, dal telefono (stessa rete di casa) e da Telegram.

## Scarica

**[⬇ Jarvis.exe per Windows](https://github.com/capofusnez/J.A.R.V.I.S/releases/latest)**: doppio clic e parte, niente da installare.
Si aggiorna da solo: all'avvio e ogni 6 ore controlla le nuove versioni, le scarica, ne verifica l'integrità (SHA-256)
e si sostituisce. Si spegne da ⚙ › Aggiornamenti. La guida completa è nella [Wiki](https://github.com/capofusnez/J.A.R.V.I.S/wiki).

## Come si presenta

<p align="center"><img src="docs/img/principale.jpg" alt="Pagina principale: reattore animato, motore e pannello Elaborazione dati" width="900"></p>

**Pagina principale.** Il reattore cambia stato (standby, ascolto, elaboro, parla). A destra la mappa **Motore** e il pannello
**Elaborazione dati**. In basso la chat, il pulsante **MIC/MUTO** e l'ingranaggio delle Impostazioni. Intorno al reattore
si vede la rete dei tuoi appunti: quelli usati per rispondere si accendono.

### Si vede quando ragiona, e con quale cervello
<p align="center"><img src="docs/img/ragiona-locale.jpg" alt="Jarvis sta ragionando in locale con Ollama" width="900"></p>

Mentre pensa, la mappa accende **CLOUD** o **LOCALE** e mostra il modello in uso; il pannello sotto racconta ogni passaggio.

### MIC / MUTO
<p align="center"><img src="docs/img/muto.jpg" alt="Microfono in MUTO: Jarvis è a riposo" width="900"></p>

In **MUTO** Jarvis è a riposo (grigio) e non analizza l'audio. Si torna ad ascoltare premendo di nuovo il pulsante.

### Sul telefono
<p align="center"><img src="docs/img/telefono.jpg" alt="Jarvis sul telefono" width="300"></p>

Mettendo `0.0.0.0` in ⚙ › Generale › Accesso, la stessa pagina si apre dal telefono, sulla rete di casa.

### Impostazioni
| | |
|---|---|
| <img src="docs/img/imp-generale.png" alt="Impostazioni: Generale"> **Generale** | <img src="docs/img/imp-cervello.png" alt="Impostazioni: Cervello"> **Cervello** e prestazioni |
| <img src="docs/img/imp-modelli.png" alt="Impostazioni: Modelli locali"> **Modelli locali**, con peso e download | <img src="docs/img/imp-voce.png" alt="Impostazioni: Voce"> **Voce** |
| <img src="docs/img/imp-moduli.png" alt="Impostazioni: Moduli"> **Moduli** | <img src="docs/img/imp-aggiornamenti.png" alt="Impostazioni: Aggiornamenti"> **Aggiornamenti** automatici |

## Cosa sa fare

| | |
|---|---|
| 🧠 **Cervello a scelta automatica** | Groq e Gemini (cloud) **oppure** Ollama (locale). Di norma il cloud; se manca rete o chiave passa al locale. Posta e appunti vanno prima al locale, così non escono dal PC. Senza nessuna chiave funziona solo con Ollama. |
| 🪶 **Modalità leggera** | Su PC con ≤ 8 GB di RAM o ≤ 4 core si attiva da sola: contesto corto, risposte brevi, poca cronologia, un core libero, modello locale più piccolo. Si forza da ⚙ › Cervello. |
| 🎙️ **MIC / MUTO** | Un solo pulsante. Acceso: ascolta sempre la parola di risveglio («Jarvis…»). MUTO: l'audio non viene nemmeno analizzato (zero CPU). Vale per la pagina e per l'orecchio offline. |
| ⚙ **Impostazioni** | Nome, chiavi, cervello, prestazioni, modelli locali (peso in GB, scarica con avanzamento, annulla, cancella), voce, moduli, aggiornamenti. Si modificano solo dal computer su cui gira Jarvis. |
| 🗂️ **Appunti** | «Appunta: …» e «cosa ho scritto sul latte?». Ricerca offline, nessun servizio esterno. |
| ☀️ **Meteo, posta, ricerca web** | Meteo reale (Open-Meteo), Gmail in sola lettura, ricerca con Tavily (facoltativa). |
| 📨 **Telegram** | Gli scrivi da ovunque e ti manda i testi lunghi («mandamelo su Telegram»). |
| 🧩 **Moduli** | «Crea un modulo che tira un dado»: il codice viene scritto, controllato e provato, poi si attiva con «installa dado». |
| 💻 **Comandi del PC** | «Apri la calcolatrice», «apri YouTube»: elenco chiuso e solo dal computer stesso. |

## Avvio rapido

1. Windows: scarica `Jarvis.exe` e fai doppio clic. Oppure da codice (Python 3.10+): `avvia.bat` (Windows) o `./avvia.sh` (Mac, Linux).
2. Si apre la pagina: premi **AVVIA**, poi ⚙ e inserisci il nome e, se vuoi, le chiavi gratuite
   ([Groq](https://console.groq.com/keys), [Gemini](https://aistudio.google.com/apikey)). Oppure scarica un modello da ⚙ › Modelli locali (serve [Ollama](https://ollama.com)).
3. Facoltativo, per la voce e l'ascolto col microfono: `python scarica_modelli.py` (circa 400 MB).

PC molto vecchio? Avvia con `python avvia.py --senza-orecchio` e usa la pagina scrivendo.

## Eseguibile e release

L'exe lo compila GitHub da solo quando cambia il numero in `versione.py` sul ramo principale: lo prova e pubblica la release
con `Jarvis.exe` e la sua impronta. A mano: `python compila.py` (da Windows). Metti accanto all'exe la cartella `modelli/`
se vuoi voce e ascolto locali. Il repository degli aggiornamenti è in `versione.py`.

## Sicurezza

- Impostazioni, moduli, aggiornamenti e comandi del PC rispondono solo a richieste dal computer stesso.
- L'accesso `0.0.0.0` apre chat e voce alla rete di casa: mai a internet.
- Le chiavi stanno in `impostazioni.json` accanto al programma e non vengono mai mostrate dalla pagina.
- I moduli generati passano un controllo (niente file, sistema o processi) e una prova in un processo a parte.
  È un filtro prudente, **non una sandbox perfetta**: installa solo moduli di cui capisci l'effetto.

## Il codice

`server.py` pagina e API · `agente.py` cosa fare di ogni frase · `motore.py` scelta cloud/locale · `cloud.py` Groq e Gemini ·
`ollama_locale.py` modelli locali · `prestazioni.py` modalità leggera · `voce.py` · `orecchio.py` microfono e parola di
risveglio · `appunti.py` · `meteo.py` · `posta.py` · `canale_telegram.py` · `moduli.py` · `pc.py` · `aggiornamenti.py` ·
`web/` la pagina.

Licenza MIT.
