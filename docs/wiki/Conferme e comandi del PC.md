# Conferme e comandi del PC

Tutti i comandi del computer funzionano **solo se la richiesta arriva dal computer stesso** (non da telefono o Telegram).

## Comandi
- Programmi e siti: «apri la calcolatrice», «apri YouTube»…
- Media: «pausa la musica», «riprendi», «prossima canzone», «canzone precedente», «alza il volume», «abbassa il volume».
- Alimentazione: «spegni il computer», «riavvia il computer», «metti in sospensione il computer», «blocca il computer».
- Schermo: «cosa c'è sullo schermo?» (serve Pillow; modello locale con visione, per esempio `ollama pull moondream`, oppure Gemini).

## Conferma
Le azioni rischiose non partono mai da sole: Ultron dice cosa sta per fare e chiede «Confermi?». Parte solo se rispondi **sì**
(«sì», «ok», «procedi»…). Un **no**, un'altra frase o 60 secondi di silenzio annullano. Lo spegnimento e il riavvio partono dopo 20 secondi:
«annulla spegnimento» li ferma. Mandare lo schermo a Gemini chiede sempre conferma, perché l'immagine lascerebbe il PC.
