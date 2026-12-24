# Aggiornamenti

## Automatici
Con `Ultron.exe` all'avvio e ogni 6 ore Ultron controlla l'ultima release. Se è più nuova: scarica `Ultron.exe`,
verifica l'impronta SHA-256, ferma i processi collegati, sostituisce il file e si riavvia. Impostazioni, chiavi, moduli
e appunti non vengono toccati. Si disattivano da ⚙ › Aggiornamenti.

Dal codice sorgente non installa da solo: avvisa e aggiorna con il pulsante *Aggiorna ora*.

## Pubblicare una nuova versione (per chi sviluppa)
```
git tag v2.0.1
git push origin v2.0.1
```
GitHub compila `Ultron.exe` su Windows, lo prova e pubblica la release con `Ultron.exe` e `Ultron.exe.sha256`.
Il numero di versione viene preso dal tag.
