---
name: test-e2e
description: Scrive il documento dei test end-to-end di una versione o di un branch. Ogni percorso dice cosa preparare, cosa toccare e cosa si deve vedere (numeri al centesimo, testi esatti), con l'atteso preso dalle specifiche e dalle note del cliente e mai dal codice. Crea anche i file di prova finti, la tabella di copertura e l'elenco dei dubbi. Il documento lo esegue una persona oppure la skill collaudo. Caricala quando l'utente la chiede (/test-e2e, /test-e2e 1.1.7, scrivi i test end-to-end della versione, prepara il documento di collaudo). Non caricarla di tua iniziativa.
---

# test-e2e
Obiettivo: un documento con cui chi non conosce il codice prova a mano tutto quello che la versione ha portato, e sa dire a ogni passo se è giusto o no. Il documento si esegue poi con `/collaudo`, oppure lo esegue una persona.

L'unità del documento è il **percorso**: parte da uno stato noto, attraversa più casi come farebbe un utente vero e finisce su un risultato che si può controllare (carrello → indirizzo → pagamento di prova → conferma → ordine nello storico → stesso ordine di nuovo). Un percorso copre molti casi; un caso da solo non è un percorso.

## Regole
- **L'atteso viene dalle fonti**, nell'ordine della sezione «Il metro» di `../revisione/SKILL.md` (relativo alla cartella di questa skill); a parità vince la fonte più recente. Il codice si legge solo per sapere come si arriva a una schermata o per controllare un dubbio.
- **L'atteso è esatto**: importi al centesimo, testi copiati tra « », quante righe, quale stato, quale colore. Se non si può dire «sì» o «no» guardando lo schermo, non è un atteso.
- **Ogni atteso porta la sua fonte** tra parentesi (caso 12, nota del 15/12 punto 4).
- **Una contraddizione tra fonti diventa un dubbio**: scrivi l'atteso della fonte che vince, cita il dubbio nel passo e mettilo nell'Appendice D. Anche un comportamento del codice che contraddice le fonti va lì, tra i possibili difetti.
- Passi scritti per chi non conosce il codice: nomi di schermate, voci e pulsanti come li vede l'utente.
- Dati e file di prova solo finti. I file veri dei clienti restano fuori dal documento e dalla cartella dei file creati.
- Il codice dell'app non si tocca e non si fanno commit: qui si scrivono solo il documento e i file di prova.

## 1. Cosa collaudare e dove scrivere
- Il soggetto si sceglie come al passo 1 di `../scatto/SKILL.md`, ma senza argomento è la versione in lavorazione: dal tag della versione precedente (o dal commit che l'ha messa nel file di versione) a `HEAD`.
- Il documento va dove il progetto tiene già i suoi piani di test: cercali (`TEST*.md`, «collaudo», «piano di test» nei documenti del progetto, nel CLAUDE.md e nella memoria) e riprendi il loro formato dei nomi. Se non ce ne sono, `docs/collaudo/`.
- Nomi: `TEST v<versione> - Collaudo end-to-end.md` e, accanto, la cartella `TEST v<versione> - file creati/`. Per un branch, il suo nome al posto di `v<versione>`.

## 2. Le fonti
Raccogli tutto prima di scrivere:
- i commit dell'intervallo, contati per area, per non dimenticare le novità piccole;
- note di rilascio, passi del rilascio sul server, piano di sviluppo con le scelte già fatte;
- specifiche, disegni, casi di prova e file di prova con i loro risultati attesi;
- note e correzioni del cliente arrivate dopo le specifiche: di solito cambiano l'atteso, quindi vincono;
- piani di test già scritti per questa versione: si riusano, non si rifanno;
- quello che il cliente dice di non aver potuto provare.

Il passo è finito quando hai l'elenco numerato di tutti i casi e di tutti i punti da coprire, ognuno con la sua fonte: è la base della tabella di copertura.

## 3. Chiedi prima di scrivere
Un documento che chiede quattordici account a chi ne ha uno solo lascia metà dei passi bloccati. Una sola domanda a scelta (`AskUserQuestion`), saltando quello che il progetto dice già:
- **dove si prova**: staging, locale o altro, da quale commit; se il database è lo stesso della produzione va scritto in testa al documento;
- **quanti account di prova** ci sono, con quali ruoli, e se se ne possono creare altri (con uno script o dal sito). Il documento usa quelli; i passi che ne chiedono altri stanno in percorsi separati, così si saltano senza bloccare il resto;
- **quali dispositivi**: computer, telefono vero o simulatore, larghezze, secondo dispositivo, versione precedente dell'app;
- **quali fonti mancano** dall'elenco che hai trovato (scrivilo nella domanda).

## 4. Le Parti
Dividi i casi in Parti e ordinale **per rischio decrescente**: prima quello che, se è rotto, fa perdere dati o cambia un numero, poi il resto.
- La Parte 0 è sempre la preparazione: build e commit, passi sul server, account, file, come si segna l'esito.
- La Parte 1 è sempre la non regressione: aggiornamento dalla versione precedente con i dati già dentro, versione vecchia e nuova sugli stessi dati, stessi totali di prima.
- In mezzo, una Parte per area della versione.
- Verso la fine, solo se l'app ha queste cose: più utenti, permessi e più dispositivi (un indice, se i percorsi sono già nelle altre Parti); cancellazioni, e poi gli stessi dati inseriti di nuovo; le prove che il cliente non ha potuto fare.

Ogni Parte usa dati e nomi suoi (spazi, progetti, clienti, codici che devono essere unici): così le Parti si provano in qualsiasi ordine, anche con un account solo.

Anche dentro una Parte, due percorsi che non si servono l'uno dell'altro hanno **account e dati diversi**, finché gli account del passo 3 bastano: `/collaudo` può farli insieme. Se gli account li crea uno script di preparazione, averne uno per percorso non costa niente. In un documento vero quasi tutti i 20 percorsi dei pagamenti usavano lo stesso acquirente, e sono andati in fila.

## 5. Scrivere i percorsi
Prima leggi `references/modello-piano.md`: ha lo scheletro del documento e il formato di un percorso. `/collaudo` ritaglia i percorsi dai titoli e conta i passi dai numeri, quindi quei formati vanno rispettati alla lettera.

Le aree grandi (una specifica intera, decine di casi) si affidano a un subagente ciascuna, in parallelo; le altre le scrivi tu nel frattempo, con le Parti 0 e 1, le cancellazioni e l'esito finale. Il messaggio a ogni subagente contiene:
- il numero della sua Parte: numera già i percorsi `<parte>.1`, `<parte>.2`…;
- cosa è dentro e cosa è fuori, con chi lo fa;
- le fonti con i percorsi assoluti, in sola lettura, e quale vince;
- le scelte già fatte dagli sviluppatori, copiate dalla fonte e non a memoria;
- account, dispositivi e ambiente del passo 3;
- le regole di questa skill, il formato del percorso e «La riga «Corsia»», copiati per intero;
- i nomi dei servizi e degli account comuni a più Parti (notifiche di pagamento, Amministratore), da usare alla lettera nelle righe «Corsia»;
- il file dove scrivere la sua Parte (nella cartella temporanea) e la sua cartella dei file di prova. Risponde solo con il conteggio dei percorsi, i dubbi e i casi lasciati fuori.

Metti prima, dentro ogni Parte, i percorsi che cambiano un numero o perdono un dato. Dieci-venti percorsi per un'area grande sono la misura giusta. Se l'ordine di esecuzione non è quello dei numeri, scrivilo in testa alla Parte.

Un caso resta fuori dai percorsi solo se a mano non si può proprio fare (un cambio di data del server, un guasto a metà di una scrittura): va nell'Appendice C, con il motivo.

## 6. I file di prova
Crea davvero, nella cartella dei file creati e divisi per Parte, tutti i file che i percorsi citano e che non esistono già nei pacchetti delle fonti. Un file «da preparare» è un percorso che in collaudo resta bloccato.
- I testi semplici (CSV, XML, JSON) si scrivono direttamente. Per fogli Excel, PDF, zip e file grandi usa uno script temporaneo con le librerie già installate.
- Dopo averli creati, ricalcola con uno script le somme e i conteggi che i passi si aspettano, partendo dai file e non dall'app. Se non tornano, è sbagliato il file o l'atteso: correggi prima di andare avanti.
- Quello che non riesci a creare va nella 0.4, con cosa serve, chi lo prepara e quali percorsi blocca.

## 7. Unire e controllare
Unisci le Parti nel documento finale, poi controlla. Il documento è pronto quando:
- ogni caso e ogni punto dell'elenco del passo 2 è nell'Appendice B con il suo percorso, oppure nell'Appendice C con il motivo;
- ogni percorso ha «Copre», «Serve», «Corsia» e almeno un «Atteso»;
- `python3 <cartella di questa skill>/../collaudo/scripts/lanes.py check "<documento.md>"` non elenca niente da sistemare. Se i turni superano di metà il minimo, i nomi in «cambiati da più percorsi» dicono quali account dividere;
- ogni file citato esiste, nella cartella dei file creati o nel pacchetto indicato;
- i rimandi tra percorsi, appendici e dubbi puntano a qualcosa che esiste, e nessun numero di percorso è doppio;
- gli attesi delle Parti scritte dai subagenti non si contraddicono tra loro. Dove due Parti dicono cose diverse sulla stessa schermata, torna alla fonte;
- se gli attesi dipendono da «oggi» (scadenze, ultimo giorno di un file), la 0.1 dice in quali date il documento vale.

Con i controlli fatti da comandi, non a occhio: il documento può avere migliaia di righe.

## 8. Consegna
Rispondi con:
- il percorso del documento, quanti percorsi e quante caselle, in quanti turni si fa a corsie, e che nessun percorso è stato ancora provato;
- cosa serve prima di cominciare (server, build, file mancanti);
- i possibili difetti trovati scrivendo, uno per riga: si guardano prima del collaudo;
- i dubbi che cambiano più attesi, e quanti sono gli altri.

L'ultima riga è una sola domanda: se ci sono dubbi che cambiano un numero, la decisione su quelli; altrimenti se partire con `/collaudo`.
