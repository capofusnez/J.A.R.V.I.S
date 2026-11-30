# Moduli

Un modulo è un piccolo programma che insegna una cosa nuova a Jarvis.

**Crearne uno:** di' o scrivi «crea un modulo che tira un dado». Jarvis scrive il codice, lo controlla, lo prova in un
processo separato e lo mette *in attesa*. Per attivarlo di': «installa dado» (o premi Installa in ⚙ › Moduli).

**A mano:** un file `.py` in `moduli_utente/` con `NOME`, `DESCRIZIONE`, `PAROLE` e una funzione `esegui(testo)`.

**Sicurezza:** niente file, sistema operativo, processi o `eval`. È un filtro prudente, non una sandbox perfetta:
installa solo moduli di cui capisci l'effetto.

**Comandi del PC:** «apri la calcolatrice», «apri YouTube»… (elenco chiuso, solo dal computer stesso).
