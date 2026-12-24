# Google e promemoria

## Collegare Google (a tua scelta)
Ultron non vede nulla di Google finché non lo autorizzi tu, da ⚙ › **Google**.
1. Su console.cloud.google.com crea un progetto (gratis) e attiva **Google Calendar API** e **Gmail API**.
2. Schermata consenso OAuth: tipo *Esterno*, aggiungi il tuo indirizzo tra gli *utenti di test*.
3. Credenziali › Crea ID client › **App desktop**. Copia l'ID client (e il segreto, se Google lo mostra) in ⚙ › Google e premi **Salva ID**.
4. **Spunta i permessi** che vuoi concedere: Calendario (leggere e aggiungere eventi) e/o Gmail (solo lettura: non può scrivere né cancellare).
5. Premi **Collega Google**: si apre la pagina di Google dove approvi. Dal computer il collegamento si completa da solo.
   Dal telefono Google rimanda a un indirizzo che non si apre (comincia con `http://127.0.0.1…`): copialo e incollalo nel campo di Ultron, poi **Completa**.

Per cambiare i permessi basta ricollegare; **Scollega Google** revoca l'accesso e cancella il token (`google_token.json`).

## Cosa puoi chiedere
- «Che impegni ho domani?» · «cosa ho in agenda?»
- «Aggiungi in calendario dentista giovedì alle 15»: Ultron riepiloga e chiede conferma prima di scrivere.
- «Ho nuove email?» · «leggimi la posta»: usa Gmail se collegato, altrimenti la password per le app (⚙ › Cervello).

Calendario e posta vanno prima al cervello **locale**, così non lasciano il PC.

## Promemoria
- «Ricordami tra dieci minuti di chiamare Marco»
- «Ricordami domani alle 9 di pagare la bolletta»
- «Ricordami alle 18 e 30 di prendere il pane» · «ricordami fra mezz'ora di…»

All'ora giusta Ultron lo dice ad alta voce (pagina aperta) e lo manda su Telegram se è configurato. I promemoria stanno in `promemoria.json`.
