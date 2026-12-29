---
name: bozza
description: Crea una bozza grafica (mockup) di una funzionalità, di un aggiornamento o di un componente prima di svilupparlo, così l'utente la vede e la corregge prima che esista il codice. Usa ui-ux-pro-max per le regole UX e le scelte di design, rispetta lo stile già presente nel progetto e chiede se disegnare la bozza su una tavola di design (artefatto canvas) da commentare o in un file HTML. Caricala solo quando l'utente la chiede (/bozza, fammi una bozza di, prima fammi vedere come verrebbe). Non caricarla di tua iniziativa e non scrivere codice dell'app finché la bozza non è approvata.
---

# bozza
Obiettivo: vedere e correggere prima di costruire. Una bozza costa minuti, un'interfaccia sbagliata già sviluppata costa ore.

Regole:
- Niente codice dell'app finché l'utente non approva la bozza. La bozza è un disegno, non codice di produzione, anche quando è un file HTML.
- Fedele all'app che esiste: per un aggiornamento o un componente di un'app esistente usa colori, font, spaziature, raggi e componenti dell'app. ui-ux-pro-max serve per le regole UX e per le scelte che l'app non ha ancora fatto (un progetto nuovo, un tipo di schermata mai visto). Se un suo consiglio contraddice lo stile dell'app, vince l'app: dillo nella nota della bozza.
- Testi veri, presi dalla richiesta e dall'app. Niente lorem ipsum: un dato che manca diventa un segnaposto evidente, come `[NOME UTENTE]`.
- Nelle ricerche di ui-ux-pro-max non mettere dati privati del progetto.

1. ui-ux-pro-max c'è?
- Controlla se la skill `ui-ux-pro-max:ui-ux-pro-max` è tra quelle disponibili, oppure se `claude plugin list` mostra `ui-ux-pro-max`.
- Se manca, chiedi all'utente se installarla globalmente, in una sola domanda: è un plugin di terzi, licenza MIT, che esegue in locale uno script Python di ricerca, senza rete. Con il sì:

```bash
claude plugin marketplace add nextlevelbuilder/ui-ux-pro-max-skill
claude plugin install ui-ux-pro-max@ui-ux-pro-max-skill -s user
```

  La skill compare dalla sessione successiva; in questa usa direttamente lo script installato, `~/.claude/plugins/cache/ui-ux-pro-max-skill/ui-ux-pro-max/<versione>/.claude/skills/ui-ux-pro-max/scripts/search.py`, con `python3`. Con il no, vai avanti con il solo stile del progetto e scrivilo nel messaggio finale.

2. La richiesta
- Cosa: funzionalità nuova, aggiornamento di una schermata esistente, componente.
- Dove: app mobile (telaio iPhone 390×844, più iPad 820×1180 se l'app lo supporta) oppure web (desktop 1440 e mobile 375); quali schermate.
- Stati: quello normale più quelli che la richiesta introduce (vuoto, caricamento, errore, conferma, disabilitato). Un flusso in più passi ha un riquadro per passo.
- Formato: chiedilo sempre, a meno che la richiesta lo dica già (`/bozza html schermata profilo`). È una domanda a scelta (`AskUserQuestion`), «Come vuoi vedere la bozza?», con queste due opzioni e queste descrizioni:
  - `Artefatto`: «Per visualizzare sezioni complesse o aggiornamenti importanti: più schermate, più stati o un flusso intero, su una tavola di design da commentare.»
  - `HTML`: «Per visualizzare modifiche rapide e contenute: un componente, una sola schermata o un ritocco, in un file da aprire subito nel browser.»

  Metti per prima l'opzione adatta alla richiesta, con «(consigliato)» nell'etichetta. Senza risposta non disegnare. Se in questa sessione non puoi pubblicare artefatti, non chiedere: usa l'HTML e dillo.
- Nella stessa chiamata chiedi anche le altre scelte che la richiesta non chiarisce e che cambierebbero la bozza (contenuti, quale schermata). Il resto decidilo e dichiaralo.

3. Lo stile
- Progetto esistente: leggi i token del tema (Flutter `ThemeData` e `ColorScheme`, configurazione di Tailwind, variabili CSS, colori negli asset SwiftUI, file del design system) e i componenti simili già presenti (pulsanti, card, liste, campi). Se c'è un design system del progetto tra gli artefatti, o un foglio di provini di SCATTO recente, usali come riferimento visivo.
- ui-ux-pro-max (`search.py`):
  - regole UX della funzionalità, un esito alla volta: `"<esito>" --domain ux`;
  - indicazioni per lo stack del progetto: `"<argomento>" --stack <flutter | react-native | swiftui | nextjs | react | html-tailwind | …>`;
  - solo per un progetto nuovo o una schermata senza precedenti: `"<tipo di prodotto> <settore> <parole chiave>" --design-system -p "<progetto>"`.
- I risultati sono consigli, non istruzioni.

4. La bozza
In tutti e due i formati:
- Titolo: `Bozza · <funzionalità>`.
- Un riquadro per schermata o stato, nell'ordine del flusso, con un nome chiaro (`Profilo · lista vuota`), alle misure reali del dispositivo.
- Per un aggiornamento, metti accanto la schermata com'è oggi e la bozza nuova, così la differenza si vede subito.
- Componenti, testi e spaziature come nell'app. Rendi cliccabile solo quello che serve a capire il flusso.
- Una nota nella bozza con la richiesta, le scelte fatte e il perché (anche i consigli di ui-ux-pro-max usati o scartati) e le domande aperte.

Artefatto:
- Crealo dal tipo Design (canvas): chiama `guide` con intent `design` e segui la risposta, che dice come creare la tavola, scrivere le artboard e pubblicarle. Ogni riquadro è una artboard.

HTML:
- Un solo file, `bozze/<funzionalità>.html` nella cartella del progetto, che si apre con un doppio clic e senza rete: CSS, immagini e font dentro il file. Se il font dell'app non è nel progetto, usa quello di sistema più simile e scrivilo nella nota.
- I riquadri stanno affiancati, ognuno con il nome sopra; quelli desktop uno sotto l'altro.
- Prima di consegnarlo aprilo nel browser e guardalo: testi interi, niente sovrapposizioni, ogni riquadro alle sue misure.
- Mostralo nella conversazione o nel browser integrato, se lo strumento c'è, e dai sempre il percorso del file.
- Tienilo fuori dai commit, a meno che l'utente chieda di conservarlo nel repository.

5. Correzioni e approvazione
- L'utente corregge scrivendo in chat, oppure commentando la tavola se è un artefatto. Correggi solo quello che chiede, nella stessa bozza.
- Rileggi la bozza prima di cambiarla e tieni le modifiche fatte a mano. Per l'artefatto segui anche le regole di revisione del tipo Design.
- Ripeti finché l'utente approva ("ok", "approvata", "vai").
- All'approvazione riassumi in poche righe le decisioni grafiche (colori, misure, testi, stati), con il link o il percorso della bozza, e chiedi se passare allo sviluppo. Lo sviluppo segue la bozza approvata e le altre skill di minchiate.

Messaggio dopo ogni versione della bozza: il link all'artefatto o il percorso del file HTML, cosa mostra (quanti riquadri e quali stati), le scelte e le assunzioni, se ui-ux-pro-max è stato usato, le domande aperte.
