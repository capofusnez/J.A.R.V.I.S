# Ascolto e MUTO

Il pulsante **MIC / MUTO** vicino al campo di scrittura è l'unico comando del microfono.
- **MIC**: Ultron ascolta sempre e attende la parola di risveglio («Ultron, sei sveglio?»).
- **MUTO**: Ultron va a riposo; l'audio non viene nemmeno analizzato, quindi non usa processore.

Il microfono può essere ascoltato in due modi: dalla pagina (Chrome o Edge) oppure dall'**orecchio** offline (Vosk), che
parte da solo se esiste la cartella `modelli/vosk-it`. Se l'orecchio è attivo, la pagina non ascolta per conto suo: così
Ultron non risponde due volte. Il pulsante MUTO vale per entrambi. Con `--senza-orecchio` l'orecchio non parte.

La parola di risveglio è «Ultron» (si può passare a «Jarvis» da ⚙ › Voce): il riconoscimento accetta anche pronunce storpiate.
