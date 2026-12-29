---
name: collaudo-correzione
description: Corregge i difetti di un collaudo già smistati, un giro alla volta (Prima, Poi, Infine), su un ramo a parte. Divide i lotti tra agenti leggeri, in parallelo quando non toccano gli stessi file e a ondate quando li toccano, prova tutto una volta sola e fa ricontrollare i difetti nell'app. Tiene d'occhio il limite settimanale e si ferma al tetto scelto dall'utente. Caricala quando l'utente la chiede (/collaudo-correzione, /collaudo-correzione 1.1.7 prima, correggi il giro Poi) o accetta la proposta fatta a fine smistamento. Non caricarla di tua iniziativa.
---

# collaudo-correzione
Obiettivo: chiudere un **giro** dello smistamento. Un giro è chiuso quando ogni suo difetto è corretto e riprovato, oppure ha scritto perché non lo è. Poi ci si ferma: il giro dopo parte solo se lo chiede l'utente.

`<S>` è la cartella di questa skill. I giri vanno in fila, perché ognuno parte dal codice già corretto e ricontrollato di quello prima.

## Il consumo
Il costo viene dal contesto riletto a ogni passo, non dal numero di difetti. Nella prima correzione misurata (44 difetti) ogni agente generico partiva da 67.000 token e li rileggeva a ogni comando: circa un quarto della spesa degli agenti. Un agente avviato per uno o due difetti è costato, a difetto, circa il triplo di uno con un gruppo. Per questo:
- **Tu coordini e resti leggero.** Non leggi il codice, i difetti per intero né il file degli esiti: lavori con le uscite degli script e con le risposte degli agenti. Se la tua sessione ha già più di 150.000 token di contesto (`get_usage`), proponi di partire in una sessione nuova.
- **Ogni agente è un `minchiate:correttore`**: pochi strumenti, contesto vuoto, un gruppo di lotti. Sonnet per i giri «Poi» e «Infine»; Opus per «Prima» e per ogni lotto con un difetto bloccante o alto.
- **I test completi e il ritest si fanno una volta per giro**, non per lotto.

## 1. Cosa correggere
- L'argomento è una versione, un giro o tutti e due. Senza argomento è lo smistamento più recente (`* - Smistamento.md`) e il primo giro con lotti aperti. Senza smistamento proponi `/collaudo-smistamento` e fermati.
- `python3 <S>/scripts/lots.py plan "<esito.md>" "<smistamento.md>" <giro>` dà ondate, agenti, modello e file. I difetti già corretti non compaiono.
- Le domande ancora in «Decidere» restano fuori dal giro: dillo.
- Se il ramo `collaudo/<versione>-correzioni` esiste già è una **ripresa**: `git log --oneline` dice quali lotti (`L-NN` nel messaggio) sono fatti, e si riparte dagli altri.

## 2. Prepara
- **Il ramo:** `collaudo/<versione>-correzioni`, in un worktree suo, dal commit provato nel collaudo. La cartella dell'utente non si tocca. Se il collaudo ha provato anche modifiche non committate, la base deve contenerle: vedi la domanda del passo 3.
- **Le regole del progetto:** un file temporaneo di 40 righe al massimo, con quello che chi corregge deve sapere: copie da tenere allineate, stile dei commit, testi dell'interfaccia, divieti. Prendile da `CLAUDE.md` e dalla memoria del progetto. Gli agenti non le caricano da soli.
- **I test:** il comando per un file solo e quello per tutti, provati sulla base, così i fallimenti che c'erano già non sembrano nuovi. Se i test usano un servizio condiviso (un database locale, una porta), gli agenti li scrivono e li lanci tu a fine ondata, uno alla volta.
- **I dati del collaudo:** se un test o una migrazione azzera il database locale, prima salvane una copia e scrivi come ripristinarla. Account e spazi di prova servono al ritest.

## 3. Chiedi prima di partire
Leggi il limite settimanale (nell'app desktop di Claude, `get_usage`). Una sola domanda a scelta (`AskUserQuestion`), con il giro, quanti difetti, agenti e ondate, e il limite già usato:
- **tetto di consumo:** quanti punti del limite settimanale spendere al massimo per questo giro. Se nello smistamento c'è già la misura di un giro, stima da quella;
- **modifiche non committate** nella cartella dell'utente, solo se il collaudo le ha provate: le committa lui prima (consigliato), oppure entrano nella base come primo commit del ramo;
- **commit:** uno per lotto sul ramo delle correzioni, senza push e senza unire al ramo principale.

## 4. Le ondate
Per ogni ondata, tutti gli agenti insieme, ognuno nel suo worktree che parte dal ramo delle correzioni aggiornato. Un'ondata con un agente solo lavora direttamente nel worktree delle correzioni. Collega le dipendenze già installate invece di reinstallarle.

Un lotto con più di otto difetti si divide per file tra due agenti solo se le correzioni non hanno codice in comune: altrimenti la stessa regola nasce due volte.

Il messaggio contiene tutto, perché l'agente parte da zero:

```
Cartella: <worktree> · Ramo: <ramo> · Il tuo nome: agente <1.2>
Lotti: python3 <S>/scripts/lots.py brief "<esito.md>" "<smistamento.md>" <L-03 L-07>
Prenota i file: python3 <S>/scripts/lots.py claim "<cartella temporanea>/ondata-<1>" "agente <1.2>" <file dalla radice del repository>
Regole del progetto: <file temporaneo> · Sicurezza: <S>/../security-basics/SKILL.md
Test: <comando per un file> | scrivili e non lanciarli, li lancio io
Schermate dei difetti: <cartella>, da aprire solo per i difetti grafici
Già cambiato dalle ondate prima: <una riga, se tocca gli stessi file>
```

Se quel tipo di agente non c'è, usa un agente generico con lo stesso modello e fagli leggere per prima cosa `<S>/../../agents/correttore.md`.

Alla fine dell'ondata:
1. Unisci i rami nel ramo delle correzioni. Un conflitto lo risolve l'agente dell'ultimo ramo unito (`SendMessage`): conosce le sue righe.
2. Lancia lint e controllo dei tipi, e i test che gli agenti non potevano lanciare. Un errore torna all'agente che l'ha causato, che ha ancora il contesto.
3. Leggi tu solo le modifiche che possono fare danni: migrazioni, permessi, pagamenti, cancellazioni.
4. I lotti fermati da un file occupato vanno nell'ondata dopo. Un lotto non riuscito su Sonnet si riprova una volta su Opus, poi si lascia aperto.
5. Rileggi il limite settimanale. Al tetto ci si ferma qui: il ramo è coerente e la ripresa sa da dove partire.

## 5. Le prove
Alla fine dell'ultima ondata lancia tutti i test una volta. Con i test verdi si passa al ritest: segui il passo 7 di `../collaudo/SKILL.md`, con l'app avviata dal worktree delle correzioni e le prove scritte dagli agenti.
- Un difetto basso «coperto da» un test che prima falliva e ora passa si chiude senza riaprire l'app. Tutti gli altri si riprovano.
- Raggruppa le prove per schermata, non per lotto: aprire la stessa pagina una volta sola costa meno.
- Un difetto ancora aperto, o nuovo e **causato dalle correzioni di questo giro**, torna all'agente del lotto. Al massimo due ritest per giro.
- Un difetto nuovo che c'era già prima si aggiunge agli esiti e aspetta il prossimo `/collaudo-smistamento`.

## 6. Chiudi il giro
- Togli i worktree degli agenti; resta quello delle correzioni. Ferma i server avviati da te e ripristina il database del collaudo.
- Aggiungi una riga in fondo allo smistamento, nella sezione `## Giri` (creala se manca). La colonna «Punti» serve a stimare il giro dopo:

```markdown
| Giro | Data | Corretti | Rimasti aperti | Nuovi | Agenti | Punti |
|---|---|---|---|---|---|---|
```

- Rispondi con: difetti corretti su totale e come provarli; quelli rimasti, con il motivo; i difetti nuovi; i passi in produzione nell'ordine giusto, nessuno dei quali è stato fatto; il ramo; i punti usati («circa N, da A% a B%», avvertendo se altre sessioni lavoravano nello stesso tempo).
- L'ultima riga è una sola domanda a scelta numerata: le domande lasciate dagli agenti, ognuna con un consiglio; se unire il ramo; se passare al giro dopo, in una sessione nuova. Migrazioni e pubblicazioni si chiedono una per una e si fanno solo dopo il sì.
