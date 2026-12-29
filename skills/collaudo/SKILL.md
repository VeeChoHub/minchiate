---
name: collaudo
description: Esegue nell'app vera il documento dei test end-to-end scritto da test-e2e (o uno simile). Segue ogni percorso nel browser e nel simulatore iOS, salva una schermata per ogni cosa provata, scrive l'esito passo per passo e i difetti con gravità e stato, poi pubblica un artefatto con esiti, difetti e tutte le schermate. Riprende da dove si era fermato e rifà le prove dopo le correzioni. Caricala quando l'utente la chiede (/collaudo, /collaudo 1.1.7, esegui i test del documento, riprendi il collaudo, rifai le prove dei difetti corretti). Per il QA del diff di un branch senza un documento c'è qa-test. Non caricarla di tua iniziativa.
---

# collaudo
Obiettivo: eseguire il documento dei test come farebbe una persona e lasciare una prova di ogni passo. Alla fine l'utente apre un artefatto e vede, percorso per percorso, cosa è stato provato, com'è andato e la schermata che lo dimostra.

Tre cose restano su disco, accanto al documento dei test:
- `TEST v<versione> - Esito collaudo.md`: gli esiti, nel formato di `references/formato-esito.md` (leggilo prima di iniziare: il report si genera da qui);
- `TEST v<versione> - schermate/`: le immagini;
- il documento dei test, che non si modifica.

**Il file degli esiti è la memoria del collaudo**: quello che non è scritto lì è perso.

## Chi fa cosa
- **Tu coordini**: prepari l'ambiente, avvii un agente per percorso, unisci gli esiti, parli con l'utente, pubblichi.
- **Un agente `collaudatore` nuovo per ogni percorso** usa il browser e il simulatore. È un agente del plugin (`agents/collaudatore.md`): Sonnet, pochi strumenti, contesto vuoto.
- **Lo stesso agente su Opus** ricontrolla quello che non torna e un campione di quello che torna.
- **Ogni agente ha la finestra di contesto più grande del suo modello** (1M di token per Opus 5.6 e Sonnet 5.6, `autoCompactWindow` nell'agente). Con un limite più basso l'agente riassume il proprio contesto a metà percorso, perde dettagli e rallenta: il costo si tiene basso con un agente nuovo per percorso, non stringendo la finestra. Se avvii un altro tipo di agente, non dargli limiti di contesto e usa un modello con la finestra da 1M.

Il motivo è il costo. Il primo collaudo, fatto in una sessione sola, ha speso il 79% per rileggere il proprio contesto: 540.000 token in media a ogni clic. Per questo tieni il tuo leggero: durante i percorsi non usare il browser, non aprire le schermate e non leggere per intero il documento, gli esiti o i file dei percorsi. Le domande su cosa è fatto e cosa manca le risolve `scripts/outcome.py`.

## Regole
- Stati, forza delle prove, conferma di un difetto e gravità: `../qa-test/references/contract.md` (relativo alla cartella di questa skill). Una schermata si affianca sempre a un valore letto.
- **L'atteso è quello del documento.** Se l'app fa diversamente è ❌, anche quando l'app sembra avere ragione: il dubbio si scrive nel difetto e decide l'utente.
- **Si segnala, non si corregge.** Il codice dell'app non si tocca durante il collaudo.
- **Solo dati finti, solo negli spazi creati per il collaudo.** I dati che c'erano prima non si modificano.
- **Mai dati veri nelle schermate.** Se l'account vede dati di clienti (un backoffice, un account amministratore), quelle pagine non si aprono e non si fotografano. Vale anche per te: dopo una ricarica leggi l'indirizzo prima di fotografare.
- Gli accessi li fa l'utente. Le cancellazioni definitive si chiedono prima, con l'elenco esatto di cosa sparisce.
- I processi avviati da altri (un server già acceso, un'altra sessione) si usano e non si fermano.

## 1. Il documento
- Con un argomento è quello: un file, una versione, una Parte (`/collaudo 1.1.7 parte 3`) o un percorso. Senza, è il documento più recente che trovi dove il progetto tiene i piani di test. Se non ce n'è nessuno, proponi `/test-e2e` e fermati.
- Se esiste già il file degli esiti, è una **ripresa**: `outcome.py next` dice quali percorsi mancano, gli altri non si rifanno. Se tutti i percorsi hanno un esito e ci sono difetti corretti da allora, è un **ritest** (passo 7).
- Leggi la Parte 0, l'elenco dei titoli (`grep -n '^##'`) e i dubbi. Il testo dei percorsi lo leggono gli agenti.

## 2. L'ambiente
Controlla, senza fidarti di quello che dice il documento:
- la versione in prova gira, ed è compilata dal commit atteso; se il server è già acceso, da quale cartella e da quale commit;
- la versione precedente è raggiungibile, se il documento la usa;
- i passi sul server della Parte 0 sono fatti;
- quale database c'è dietro: se è quello di produzione, va detto nella domanda del passo 3;
- i file di prova citati esistono;
- le date di validità degli attesi non sono passate. Se lo sono, elenca i passi che cambiano.

Poi prepara gli strumenti come dice `references/strumenti.md`: schede del browser, simulatore, server dei file di prova, cartella delle schermate, cartella temporanea per i file di lavoro degli agenti. Mostra il pannello del browser e lascialo in vista: nascosto, l'app ridisegna circa 3 volte al secondo e ogni passo dura di più.

Prepara anche la **mappa dell'app**, il file `TEST - Mappa dell'app.md` accanto al documento: strade per arrivare alle schermate, nomi esatti delle voci, trappole. Ogni agente la legge all'inizio e ci aggiunge quello che ha scoperto, così il successivo non riparte da zero. Vale anche per le versioni dopo: se c'è già, si usa. Se manca, creala con quattro sezioni vuote: «Strade», «Nomi esatti», «Trappole», «Copioni di preparazione».

**Gli spazi di prova si chiamano come nel documento**, alla lettera. L'app può usare il nome per decidere qualcosa (riconoscere un titolare, proporre una domanda), e un nome cambiato spegne un difetto senza che nessuno se ne accorga. Se il nome è già preso, cambia il meno possibile e cerca nel codice dove il nome dello spazio viene confrontato; quello che scopri va nel messaggio agli agenti, e i passi che ne dipendono sono ⚠️.

**La preparazione si paga una volta sola.** Rifare a mano spazi, conti e contatti è costato tra il 18% e il 33% di un percorso. Preferisci, nell'ordine: lo spazio lasciato da un percorso della stessa Parte, se il documento lo permette; un import o uno script del progetto che crea i dati; il copione di preparazione che il primo agente lascia nella mappa.

## 3. Chiedi, poi aspetta gli accessi
Leggi il limite settimanale del piano (nell'app desktop di Claude, `get_usage`) e annota la percentuale. Una sola domanda a scelta (`AskUserQuestion`), solo con quello che resta aperto dopo il passo 2:
- account: quanti e con quali ruoli. Con uno solo, i passi che chiedono una seconda persona sono ⏸, quelli «due dispositivi, stesso account» si fanno;
- passi sul server non fatti: li fa l'utente prima, oppure i passi che ne dipendono sono ⏸;
- database di produzione dietro l'ambiente: procedere solo con account di prova, dati finti e spazi nuovi, oppure fermarsi;
- telefono: simulatore iOS o finestra stretta;
- i dubbi del documento che cambiano un numero.

Poi apri le schede e il simulatore, di' all'utente dove accedere, uno per riga, e aspetta il suo «fatto». Dopo il «fatto» controlla che ogni scheda sia nell'account e nella versione giusti.

Crea il file degli esiti con l'intestazione e le risposte dell'utente.

## 4. I percorsi
Un percorso alla volta, perché il browser è uno solo, nell'ordine di esecuzione scritto nel documento. `<S>` è la cartella di questa skill.

1. **Avvia l'agente** `minchiate:collaudatore` con il messaggio qui sotto. Se quel tipo di agente non c'è, usa un agente generico con modello Sonnet e fagli leggere per prima cosa `<S>/../../agents/collaudatore.md`. Senza agenti, segui tu quel file.
2. **Fai ricontrollare su Opus** i passi ❌ e ⚠️, subito, finché lo stato dell'app è quello: un `collaudatore` con `model: "opus"`, in modalità controllo, solo su quei passi. Se un difetto non è confermato, correggi il file di lavoro. Se il passo non è ripetibile perché ha già scritto i dati, apri tu la schermata del difetto e giudica da quella.
3. **Unisci l'esito**: `python3 <S>/scripts/outcome.py add "<esito.md>" "<documento.md>" "<file di lavoro>" "<schermate>"`. Lo script respinge il file se mancano passi, prove libere o schermate, e se un passo ✅ cita un difetto: rimanda le righe «DA SISTEMARE» allo stesso agente (`SendMessage`), che ha ancora il contesto.
4. **Vai avanti** con il percorso dopo. All'utente dici subito, in una riga, un difetto che perde dati, cambia un numero o rompe l'invariante in testa al documento.

Il messaggio per l'agente contiene tutto, perché parte da zero:

```
Percorso: <2.1> · Modalità: <esecuzione | controllo dei passi 7 e 12: atteso «…», trovato «…» | ritest di D-07, D-12>
Testo del percorso: python3 <S>/scripts/outcome.py path "<documento.md>" <2.1>
Formato: <S>/references/formato-esito.md · Strumenti: <S>/references/strumenti.md (<browser, Flutter web, simulatore: le sezioni che servono>)
Mappa dell'app: <percorso>
File di lavoro: <cartella temporanea>/<2.1>.md · Schermate: <cartella>
App: <scheda e indirizzo della versione in prova; della precedente; UDID del simulatore; dimensioni della finestra>
File di prova: <cartella>, serviti su <http://127.0.0.1:8799> · Codice, per le cause: <cartella e commit>
Account e spazio: <sigla, ruolo, spazio dove lavorare con il nome esatto; già pronto o da creare; mai password>
Pagine da non aprire: <backoffice e simili, e come uscirne se l'app si apre lì>
Decisioni dell'utente: <dubbi chiusi, passi da segnare ⏸>
Stato lasciato dal percorso prima: <una riga>
Primo difetto libero: <D-08>
```

**Il primo percorso è la prova generale.** Prima di avviare il secondo leggi il suo file di lavoro e apri due o tre schermate: gli esiti devono riportare valori letti, non «come atteso», e le immagini devono mostrare quello che dicono. Se non va, correggi il messaggio per gli agenti e rifai il percorso.

**Alla fine di ogni Parte**, un controllo a campione su Opus: cinque attesi segnati ✅, presi tra quelli con numeri e da percorsi diversi. Se anche uno solo è sbagliato, rifai quel percorso con Opus e fai eseguire a Opus anche i percorsi che restano. Poi di' all'utente a che punto sei: percorsi fatti su totale, difetti trovati.

Se un difetto blocca altri percorsi, segnali ⏸ con il suo codice e continua con quelli che non ne dipendono.

## 5. La chiusura
- Rileggi i ⏸ (`grep -n '⏸'` sugli esiti): quelli che ora si possono fare si fanno.
- In «Osservazioni» aggiungi i dubbi del documento con quello che l'app fa davvero.
- Chiedi se svuotare o togliere gli spazi di prova creati, con l'elenco. Ferma i server avviati da te, riporta il browser alla dimensione normale.

## 6. L'artefatto
1. Genera la pagina: `python3 <cartella di questa skill>/scripts/build_report.py "<esito.md>" "<schermate>" "<cartella temporanea>/collaudo" --piano "<documento dei test>"`.
2. Lo script elenca con «DA SISTEMARE» percorsi senza esito, schermate mancanti o non citate bene, difetti senza stato. Correggi il file degli esiti o i nomi delle immagini e rigenera, finché non elenca più niente.
3. Guarda i nomi delle schermate e cerca quelle con dati veri, email o pagine di amministrazione: non si pubblicano.
4. Controlla la pagina nel browser: servi la cartella con `python3 -m http.server --bind 127.0.0.1`, apri una galleria, ingrandisci una schermata, guarda la testata a 400 px.
5. Pubblica con lo strumento degli artefatti (`guide`, poi `publish_files`) un gruppo di `publish.json` alla volta, nell'ordine: il primo crea l'artefatto, gli altri aggiungono file allo stesso `slug`. Titolo `Collaudo <App> <versione>`, icona `checklist`. Senza lo strumento, lascia la cartella generata accanto al file degli esiti e indicane il percorso.

Scrivi il link dell'artefatto nell'intestazione del file degli esiti: serve ai ritest.

Rispondi con: il link; percorsi superati, non superati, con riserva e non fatti; i difetti bloccanti e alti in una riga ciascuno e quanti sono gli altri; cosa non è stato provato e perché; il limite settimanale usato («circa N punti, da A% a B%», avvertendo se altre sessioni lavoravano nello stesso tempo). Se i difetti sono più di una decina, o se anche uno solo è fuori dal documento e quindi da decidere, l'ultima riga propone `/collaudo-smistamento`, che li unisce per causa e lascia all'utente solo le scelte vere. Altrimenti è una sola domanda a scelta numerata su quali correggere (tutti; solo bloccanti e alti; nessuno). Le correzioni seguono il passo 7 di `../qa-test/SKILL.md`.

## 7. Il ritest
Dopo le correzioni si rifanno le prove dei difetti, non tutto il collaudo.
- Controlla che l'app in prova contenga le correzioni: commit, e server riavviato dopo.
- Raggruppa i difetti per percorso e avvia un agente per gruppo, in modalità ritest, con il messaggio del passo 4. Un difetto nuovo prende il numero successivo.
- Unisci con `outcome.py add` e **aggiorna lo stato di ogni difetto**: `python3 <S>/scripts/outcome.py state "<esito.md>" D-07 corretto`. La testata della pagina dice lo stato di oggi e si calcola da lì.
- Un difetto bloccante o alto si chiude solo dopo un controllo su Opus.
- Rigenera e ripubblica **lo stesso artefatto** (`slug` dal link nell'intestazione, `base_version` da `get_artifact`): bastano i file che lo script elenca come cambiati.
