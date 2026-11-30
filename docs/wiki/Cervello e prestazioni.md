# Cervello e prestazioni

## Scelta automatica
- Di norma usa il **cloud** (Groq, poi Gemini): è veloce e non pesa sul PC.
- Se manca la rete o la chiave passa a **Ollama** in locale.
- **Posta e appunti** vanno prima al locale, così non escono dal computer.
- Senza nessuna chiave funziona solo con Ollama.

La mappa **Motore** (colonna destra) mostra in tempo reale se sta ragionando in cloud o in locale e con quale modello.
Il pannello **Elaborazione dati** elenca cosa succede: richieste, motore usato, moduli, errori.

## Modalità leggera
Scatta da sola con 8 GB di RAM o meno, oppure 4 core fisici o meno. Cambia: contesto 4096, risposte brevi (160 token),
cronologia di 6 turni, un core lasciato al sistema, modello locale più piccolo (fino a circa 4,6 GB).
Si forza da ⚙ › Cervello › Prestazioni.

## Modelli consigliati per PC datati
`qwen2.5:1.5b` (1 GB) · `llama3.2:3b` (2 GB) · `gemma2:2b` (1,6 GB).
