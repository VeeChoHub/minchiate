# Strumenti: come si lavora e cosa si rompe

Leggi la parte che serve: copioni, browser, Flutter web, file di prova, simulatore iOS.

## Copioni
Gli helper di `scripts/browser_helpers.js` mettono nella pagina `window.qa`. Si caricano dal server dei file di prova e **si perdono a ogni ricarica**:

```js
eval(await (await fetch('http://127.0.0.1:8799/helpers.js')).text())
```

`qa.run([...])` esegue le voci nell'ordine, aspetta da solo che le cose compaiano e si ferma con un errore alla prima che non torna. Funziona su Flutter web e sulle pagine normali.

| Voce | Cosa fa |
|---|---|
| `{tap: 'Aggiungi'}` | tocca il pulsante con quel testo (prima quello identico, poi chi lo contiene). `index: 1` per il secondo; anche `/regex/` |
| `{fill: 'Quantità', text: '3'}` | scrive in un campo, trovato per etichetta, per valore attuale o per l'ultimo testo scritto con quel nome. Senza etichetta si usa il numero del campo dall'alto, da 0: `{fill: 1, text: '3'}`; se non lo trova, l'errore li elenca |
| `{point: [1295, 64]}` | tocca un punto, per le icone senza nome. Sono pixel della finestra: coordinata dello screenshot × larghezza della finestra / larghezza dello screenshot |
| `{scroll: 'Totale ordine'}` · `{scroll: 600}` | scorre in giù finché il testo compare · scorre di quei pixel, negativi in su |
| `{files: ['parte-2/a.csv']}` | dà i file al campo aperto dal tocco precedente |
| `{expect: ['3 articoli', '128,40 €']}` | ogni testo deve essere sullo schermo entro 8 secondi (`timeout` per cambiarli) |
| `{absent: 'Codice sconto'}` | il testo non c'è |
| `{disabled: 'Paga'}` · `{enabled: 'Paga'}` | il pulsante c'è ed è spento · attivo |
| `{read: /^Totale/}` | restituisce le righe che corrispondono, per annotare un valore |
| `{wait: 1000}` | attesa fissa, solo se non c'è un testo da aspettare |

**Dopo ogni `navigate`** l'azione seguente, nello stesso batch, rimette gli helper e aspetta un testo della pagina nuova; poi vengono screenshot e letture:

```js
eval(await (await fetch('http://127.0.0.1:8799/helpers.js')).text()); await qa.run([{expect: 'I tuoi ordini'}])
```

Riparte appena la pagina è pronta, e con Next.js il primo tocco aspetta da solo che React si colleghi. Un'attesa fissa al suo posto è costata 44 minuti in un collaudo solo.

Un passo tipico è un solo `browser_batch` con due azioni, copione e screenshot:

```js
await qa.run([{tap: 'Carrello'}, {fill: 'Quantità', text: '3'}, {tap: 'Aggiorna'},
  {expect: ['3 articoli', 'Totale 128,40 €']}, {disabled: 'Paga'}])
```

- Una risposta sola per molte azioni costa molto meno di un clic alla volta: ogni azione del browser ripete un blocco di testo di contorno che resta nel contesto.
- L'errore di `expect` riporta il testo più simile sullo schermo: di solito è il valore sbagliato da scrivere nel difetto.
- Se la risposta dice «toccato «…»», il testo non era identico: controlla che sia il pulsante giusto.
- Un copione dura al massimo 38 secondi: per un'operazione lunga, un secondo copione che aspetta il testo finale.
- `tap` chiama il pulsante, non muove il mouse. Le azioni di `computer` servono solo per trascinare, premere a lungo o passare sopra, con uno screenshot prima: tocchi, scorrimento e testo stanno nel copione.
- Dopo un'azione si aspetta il testo che deve comparire (`expect`). `computer` con `wait` serve solo sulle pagine esterne (il pagamento), dove gli helper non si caricano.
- Nel terminale si aspetta una condizione, con un limite: `for i in $(seq 30); do <controllo> && break; sleep 1; done`.
- Un `fill` andato bene dice che il campo contiene il testo, non che l'app l'ha usato: l'atteso si legge sempre da quello che l'app mostra dopo.

## Browser integrato
- La dimensione della finestra si perde quando il turno finisce: la prima azione di ogni turno è `resize_window` (1440×900 per il computer, 390×844 per il telefono). Dopo un cambio di dimensione le coordinate di prima non valgono più.
- Se il pannello è nascosto la pagina rallenta o si ferma (app Flutter bianca) e non riceve il focus: il coordinatore lo mostra con `show_pane` («preview»). I copioni funzionano lo stesso, più lenti. Il pannello del simulatore lo copre.
- Il risultato di uno screenshot dice dove è stato salvato il file (`[Image: source: …]`). Copialo subito nella cartella delle schermate con il nome giusto: `cp "<source>" "<schermate>/2.1-02-<cosa-si-vede>.jpg"`.
- Due schede sullo stesso indirizzo condividono l'accesso: bastano per «due dispositivi, stesso account».
- **Una sessione per corsia:** se l'app gira su localhost, ogni sottodominio ha il suo accesso: `http://corsia2.localhost:3000`, `http://corsia3.localhost:3000`, con lo stesso server dei file di prova. I link delle email riportano all'indirizzo principale: i percorsi che registrano un account vanno nella corsia che usa quello. Su un indirizzo https le schede hanno un accesso solo: una corsia nel browser, una nel simulatore, le altre da terminale.
- Una pagina che somma i dati di tutti gli spazi dell'account si fotografa ritagliata, con `zoom` sulla parte che serve.
- La console e la rete (`read_console_messages`, `read_network_requests`) si guardano quando un passo non dà l'atteso, per trovare la causa.

## Flutter web
La pagina è un canvas: `find` e `get_page_text` non vedono niente. I copioni leggono l'albero di accessibilità e lo accendono da soli; `qa.rows()` ne dà tutti i testi, quando serve capire dove sei.
- Dopo uno scorrimento l'albero resta indietro rispetto al disegno e un clic a coordinate finisce sulla riga sbagliata: tocca con `tap`, non a coordinate.
- Se l'app compilata per il rilascio parte ma ogni chiamata al server fallisce o va all'indirizzo della pagina stessa, mancano le variabili della build: sul web molti progetti le leggono solo da `--dart-define`. Cerca nel progetto il comando di build del web; se le variabili sono in un `.env`, `--dart-define-from-file=.env` le passa senza stamparle.
- Se `fill` non riesce, scrivi a mano: clic nel campo, un secondo, secondo clic, `End`, tanti `BackSpace`, testo. Poi rileggi il valore.
- Dopo una ricarica l'app può aprirsi altrove, anche su un altro spazio o su una pagina di amministrazione con dati veri. Prima di qualsiasi screenshot leggi `location.pathname`; se è una pagina da non aprire, esci con un copione. Poi controlla di essere nello spazio giusto prima di scrivere.
- Il server di debug può avviare l'app in una scheda sola: se la seconda resta bianca, il secondo dispositivo è il simulatore.
- Se l'app non riesce ad aprire i suoi dati locali e la console mostra errori di un worker, nel pannello falliscono le richieste fatte da uno `SharedWorker`: apri la pagina togliendo `window.SharedWorker` prima dell'avvio, così l'app usa il worker normale. È un limite del pannello, non un difetto dell'app.

## File di prova nel browser
Il selettore di file del sistema non si vede e non si comanda. Con gli helper caricati, il tocco su «Scegli il file» lascia il campo in attesa:
- **pagina locale (http):** il coordinatore avvia in background `python3 scripts/serve_files.py <cartella> <origine dell'app>`; nei copioni basta la voce `files`. Accetta più file insieme. Per usare più cartelle, mettine i collegamenti (`ln -s`) in una cartella temporanea e servi quella;
- **pagina https:** non può leggere dal server locale. Incolla il contenuto di `browser_helpers.js` con `javascript_tool`, tocca il pulsante, `qa.exposeInput()`, poi `find` con `type="file"` e lo strumento `file_upload` (un file alla volta, fino a 10 MB).

## Simulatore iOS
- `attach`, poi `launch` con l'app compilata dallo stesso commit della versione web. Una build della versione precedente si fa in un `git worktree` temporaneo.
- Un tocco alla volta, e si aspetta la schermata: tocchi ravvicinati si perdono o lasciano l'app bianca.
- Schermate: `xcrun simctl io <udid> screenshot "<schermate>/2.3-05-telefono-<cosa-si-vede>.png"`.
- I file di prova si copiano in «Su iPhone» dell'app File: `~/Library/Developer/CoreSimulator/Devices/<udid>/data/Containers/Shared/AppGroup/<id>/File Provider Storage/<cartella>/`.
