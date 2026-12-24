# Ultron

Assistente personale **in italiano**: una pagina web con una **testa 3D fluttuante fatta solo di 0 e 1**, con luce e rilievi, che segue il puntatore e muove la bocca quando parla (si può leggere il labiale), ascolto sempre attivo con parola di
risveglio, cervello **cloud + locale a scelta automatica**, pensato per girare anche su **PC molto datati**.
Funziona su **Windows, Mac e Linux**, dal telefono (stessa rete di casa) e da Telegram.

## Scarica

**[⬇ Ultron.exe per Windows](https://github.com/capofusnez/J.A.R.V.I.S/releases/latest)**: doppio clic e parte, niente da installare.
Si aggiorna da solo: all'avvio e ogni 6 ore controlla le nuove versioni, le scarica, ne verifica l'integrità (SHA-256)
e si sostituisce. Si spegne da ⚙ › Aggiornamenti. La guida completa è nella [Wiki](https://github.com/capofusnez/J.A.R.V.I.S/wiki).

## Come si presenta

<p align="center"><img src="docs/img/principale.jpg" alt="Pagina principale: la faccia di cifre 0 e 1, motore e pannello Elaborazione dati" width="900"></p>

**Pagina principale.** Al centro una testa in 3D che fluttua, composta solo da cifre 0 e 1 minuscole: ha rilievi (sopracciglia, occhi, naso, labbra, mento), è illuminata da una luce,
si gira seguendo il mouse o il dito, ammicca e cambia espressione secondo lo stato (standby, ascolto, elaboro, parla, muto). A destra la mappa **Motore** e il pannello **Elaborazione dati**; in basso la chat,
il pulsante **MIC/MUTO** e l'ingranaggio delle Impostazioni. Intorno alla faccia si vede la rete dei tuoi appunti.

### Quando parla muove la bocca: il labiale si legge
<p align="center"><img src="docs/img/parla.jpg" alt="Ultron mentre parla" width="900"></p>
<p align="center"><img src="docs/img/labiale.png" alt="Le forme della bocca: A, E, I, O, U, M-P-B, F-V" width="900"></p>

La bocca segue le sillabe del testo (forme italiane: aperta per la **A**, larga per **E** e **I**, tonda per **O** e **U**,
chiusa per **M P B**, denti sul labbro per **F V**) ed è sincronizzata con l'audio.

### MIC / MUTO
<p align="center"><img src="docs/img/muto.jpg" alt="Microfono in MUTO: Ultron è a riposo" width="900"></p>

In **MUTO** Ultron è a riposo (grigio) e non analizza l'audio. Si torna ad ascoltare premendo di nuovo il pulsante.

### Sul telefono
<p align="center"><img src="docs/img/telefono.jpg" alt="Ultron sul telefono" width="300"></p>

Mettendo `0.0.0.0` in ⚙ › Generale › Accesso, la stessa pagina si apre dal telefono, sulla rete di casa.

### Impostazioni
| | |
|---|---|
| <img src="docs/img/imp-generale.png" alt="Impostazioni: Generale"> **Generale** | <img src="docs/img/imp-cervello.png" alt="Impostazioni: Cervello"> **Cervello** e prestazioni |
| <img src="docs/img/imp-modelli.png" alt="Impostazioni: Modelli locali"> **Modelli locali**, con peso e download | <img src="docs/img/imp-voce.png" alt="Impostazioni: Voce"> **Voce**, parola di risveglio, impronta vocale |
| <img src="docs/img/imp-google.png" alt="Impostazioni: Google"> **Google**: scegli tu i permessi | <img src="docs/img/imp-moduli.png" alt="Impostazioni: Moduli"> **Moduli** |
| <img src="docs/img/imp-aggiornamenti.png" alt="Impostazioni: Aggiornamenti"> **Aggiornamenti** automatici | |

## Cosa sa fare

| | |
|---|---|
| 🧠 **Cervello a scelta automatica** | Groq e Gemini (cloud) **oppure** Ollama (locale). Di norma il cloud; se manca rete o chiave passa al locale. Posta e appunti vanno prima al locale, così non escono dal PC. Senza nessuna chiave funziona solo con Ollama. |
| 🪶 **Modalità leggera** | Su PC con ≤ 8 GB di RAM o ≤ 4 core si attiva da sola: contesto corto, risposte brevi, poca cronologia, un core libero, modello locale più piccolo. Si forza da ⚙ › Cervello. |
| 🎙️ **MIC / MUTO** | Un solo pulsante. Acceso: ascolta sempre la parola di risveglio («Ultron…», oppure «Ultron» se preferisci: si sceglie in ⚙ › Voce). MUTO: l'audio non viene nemmeno analizzato (zero CPU). Vale per la pagina e per l'orecchio offline. |
| ⚙ **Impostazioni** | Nome, chiavi, cervello, prestazioni, modelli locali (peso in GB, scarica con avanzamento, annulla, cancella), voce, moduli, aggiornamenti. Si modificano solo dal computer su cui gira Ultron. |
| 🗂️ **Appunti** | «Appunta: …» e «cosa ho scritto sul latte?». Ricerca offline, nessun servizio esterno. |
| ☀️ **Meteo, posta, ricerca web** | Meteo reale (Open-Meteo), Gmail in sola lettura, ricerca con Tavily (facoltativa). |
| 📨 **Telegram** | Gli scrivi da ovunque e ti manda i testi lunghi («mandamelo su Telegram»). |
| 🧩 **Moduli** | «Crea un modulo che tira un dado»: il codice viene scritto, controllato e provato, poi si attiva con «installa dado». |
| 💻 **Comandi del PC** | «Apri la calcolatrice», «apri YouTube», «pausa la musica», «alza il volume», «prossima canzone»: elenco chiuso e solo dal computer stesso. |
| ✅ **Conferma sulle azioni rischiose** | «Spegni il computer», «riavvia», «sospendi», «aggiungi in calendario…», «leggi lo schermo» (se serve il cloud): Ultron chiede «Confermi?» e agisce solo dopo un sì. Un no, un'altra frase o 60 secondi annullano. |
| 🗣️ **Solo la tua voce** | Facoltativo: registri la voce una volta (⚙ › Voce) e Ultron ignora TV, video e altre persone. È un filtro leggero che gira sul PC e salva solo numeri; riconosce bene voci molto diverse, meno bene voci simili. |
| 📅 **Google a scelta** | ⚙ › Google: inserisci il tuo ID client, **spunti i permessi** (Calendario, Gmail in sola lettura) e premi Collega. Da telefono basta incollare l'indirizzo di ritorno. Si scollega quando vuoi. |
| ⏰ **Promemoria** | «Ricordami tra dieci minuti di chiamare Marco», «ricordami domani alle 9 di…»: all'ora giusta lo dice a voce (e su Telegram, se c'è). |
| 🖥️ **Lettura dello schermo** | «Cosa c'è sullo schermo?»: usa un modello locale con visione (es. moondream) oppure, **solo dopo la tua conferma**, Gemini. |

## Avvio rapido

1. Windows: scarica `Ultron.exe` e fai doppio clic. Oppure da codice (Python 3.10+): `avvia.bat` (Windows) o `./avvia.sh` (Mac, Linux).
2. Si apre la pagina: premi **AVVIA**, poi ⚙ e inserisci il nome e, se vuoi, le chiavi gratuite
   ([Groq](https://console.groq.com/keys), [Gemini](https://aistudio.google.com/apikey)). Oppure scarica un modello da ⚙ › Modelli locali (serve [Ollama](https://ollama.com)).
3. Facoltativo, per la voce e l'ascolto col microfono: `python scarica_modelli.py` (circa 400 MB).

PC molto vecchio? Avvia con `python avvia.py --senza-orecchio` e usa la pagina scrivendo.

## Eseguibile e release

L'exe lo compila GitHub da solo quando cambia il numero in `versione.py` sul ramo principale: lo prova e pubblica la release
con `Ultron.exe` (e una copia `Ultron.exe`, per far aggiornare da soli i vecchi exe) e le impronte. A mano: `python compila.py` (da Windows). Metti accanto all'exe la cartella `modelli/`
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


## App Android

Dalla pagina Releases scarichi anche **Ultron.apk**: app Android indipendente dal PC (chat, voce, faccia 0/1, promemoria con notifica, appunti, meteo, Google, Telegram). Il cervello usa le tue chiavi gratuite di Groq o Gemini. I comandi del PC restano nel programma per computer. Dettagli nella wiki, pagina «App Android».

## Crediti

Testa 3D: Lee Perry-Smith, [CC-BY 3.0](https://creativecommons.org/licenses/by/3.0/) (modello d'esempio di three.js).
