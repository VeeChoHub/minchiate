---
name: collaudo-smistamento
description: Smista i difetti trovati da un collaudo, prima di correggerli. Prende il file degli esiti scritto dalla skill collaudo, unisce i difetti con la stessa causa e dà a ognuno una destinazione (correggere, cambiare il documento dei test, decidere, rimandare) con una proposta, così all'utente restano poche domande invece di centinaia di difetti. Non corregge niente. Caricala quando l'utente la chiede (/collaudo-smistamento, /collaudo-smistamento 1.1.7, smista i difetti del collaudo) o accetta la proposta fatta a fine collaudo. Non caricarla di tua iniziativa.
---

# collaudo-smistamento
Obiettivo: trasformare l'elenco dei difetti di un collaudo in un piano che l'utente approva rispondendo a poche domande. Ogni difetto aperto finisce in **una destinazione sola**, con una proposta.

Il risultato è `TEST v<versione> - Smistamento.md`, accanto al file degli esiti, più il riassunto in chat. `<S>` è la cartella di questa skill.

## Regole
- **Si propone, non si corregge.** Il codice dell'app si legge soltanto. Il documento dei test e gli stati dei difetti cambiano solo dopo la risposta dell'utente (passo 7).
- **Una domanda all'utente è l'ultima risorsa.** «Da decidere», scritto dal collaudo, vuol dire solo che il documento dei test non lo prevedeva: di solito una fonte, una regola del progetto o il resto dell'app danno già la risposta. Vale anche il contrario: un difetto senza quell'etichetta può nascondere una scelta che spetta all'utente.
- **Ogni proposta dice cosa succederà nell'app**, in parole che capisce chi non legge il codice.
- Quello che hai letto nel codice e non hai riprovato nell'app si dice così.

## 1. Il collaudo
- L'argomento è una versione, un file degli esiti o il link di un artefatto (il file degli esiti lo cita nell'intestazione: cercalo con `grep`). Senza argomento è il file `* - Esito collaudo.md` più recente del progetto. Se non ce n'è nessuno, proponi `/collaudo` e fermati.
- Se lo smistamento c'è già, è un **aggiornamento**: le decisioni scritte restano e si smistano solo i difetti nuovi.
- Estrai i difetti aperti in un file temporaneo e leggilo tutto, a pezzi: `python3 <S>/scripts/triage.py defects "<esito.md>" > <file temporaneo>`. Il file degli esiti può avere migliaia di righe: di quello leggi solo l'intestazione, con le decisioni già prese, e la sezione «Osservazioni», che indica cause comuni e dubbi confermati.

## 2. Le fonti
Prima di dare una destinazione raccogli quello che può rispondere al posto dell'utente:
- le regole del progetto: `CLAUDE.md`, memoria del progetto, glossario, decisioni di architettura, design system, mockup approvati. Una preferenza già espressa (testi brevi, stile dei pulsanti) chiude da sola i difetti che la riguardano;
- i dubbi del documento dei test citati dai difetti (Appendice D), con le fonti che riportano;
- le modifiche non committate (`git diff HEAD`) e i commit che hanno tolto quello che il documento si aspetta (`git log -S`). Se insieme al codice sono cambiati anche la regola, il commento o il mockup, la modifica è **voluta**; se glossario, testi o funzioni la contraddicono ancora, è rimasta a metà.

L'ordine tra le fonti è quello della sezione «Il metro» di `../revisione/SKILL.md`.

## 3. I lotti
Un **lotto** è un gruppo di difetti che si corregge con una regola sola, anche in schermate diverse: «il testo non salvato si conserva o si avvisa», non «i difetti della pagina ordini». Se l'app applica già la regola da qualche parte, il lotto la estende e la proposta dice dove.

Un difetto che non condivide la regola con nessuno è un lotto da solo. I difetti piccoli dello stesso tipo (testi, grafica, tastiera) stanno insieme.

## 4. La destinazione
- **Correggere:** l'atteso è scritto in una fonte, l'app ha già la regola altrove, oppure c'è un solo comportamento ragionevole.
- **Cambiare il documento:** ha ragione l'app. È uguale al mockup o alla fonte più forte, segue una regola del progetto, oppure l'atteso era troppo stretto.
- **Decidere:** nessuna fonte risponde e la scelta cambia il lavoro. Sono le modifiche volute che contraddicono una fonte, le fonti di pari forza in contrasto, le funzioni promesse e mai costruite (adesso o dopo il rilascio), i comandi finti rimasti in vista, i testi legali.
- **Rimandare:** caso raro o fastidio piccolo, senza rischi per dati, soldi, sicurezza e accesso. Mai un difetto bloccante o alto.

I lotti da correggere vanno in tre giri: **Prima** quelli che toccano dati, soldi, sicurezza e accesso, più ogni bloccante e alto; **Poi** quelli in cui l'app dice il falso o blocca il lavoro; **Infine** le rifiniture.

Le domande si uniscono come i lotti: difetti che dipendono dalla stessa scelta sono una domanda sola, sempre con un consiglio. Se superano la decina, rileggile una per una e cerca la fonte che risponde.

**Controlla nel codice** prima di scrivere, senza fidarti della sola causa riportata nel collaudo:
- ogni difetto bloccante o alto: la causa c'è ancora, e cosa serve per toglierla (una migrazione, un test che oggi pretende il comportamento sbagliato);
- ogni difetto che va in «Decidere» o in «Cambiare il documento»;
- ogni proposta che cambia una validazione: prova la regola nuova su esempi che deve accettare e su esempi che deve rifiutare.

## 5. Il file
Titoli e colonne si scrivono come qui, perché li legge lo script. Nella colonna «Difetti» vanno i codici per intero, separati da virgola; altrove un codice si può citare liberamente.

```markdown
# Smistamento <App> <versione> · <gg/mm/aaaa>

Esiti: `<nome del file degli esiti>` · Decisioni: <in attesa | date il gg/mm/aaaa>

<La tabella dei conteggi stampata dallo script.>

## Correggere

### Prima · dati, soldi, sicurezza e accesso
| Lotto | Difetti | Proposta |
|---|---|---|
| L-01 Testo non salvato perso | D-03, D-17 | si conserva o si avvisa, come fa già la pagina Ordini |

### Poi · l'app dice il falso o blocca il lavoro
### Infine · rifiniture

## Cambiare il documento
| Difetti | Percorso e passo | Atteso giusto | Perché |
|---|---|---|---|

## Decidere
| Domanda | Difetti | Perché serve l'utente | Consiglio |
|---|---|---|---|
| A. Pulsante «Acquista ora» in Home | D-08 | tolto apposta, ma il mockup lo vuole | rimetterlo: senza, niente dice come si compra |

## Rimandare
| Difetti | Perché può aspettare |
|---|---|
```

Poi controlla: `python3 <S>/scripts/triage.py check "<esito.md>" "<smistamento.md>"`. Il passo è finito quando lo script non stampa più «DA SISTEMARE»: ogni difetto aperto è nel file una volta sola. Copia nel file la tabella dei conteggi che stampa.

## 6. La risposta
In chat, nell'ordine:
1. una riga: quanti difetti sono diventati quante domande, e che niente è stato corretto;
2. la tabella dei conteggi;
3. **Correggere**, una tabella per giro con lotto, difetti e proposta. Di' che questi si fanno se l'utente non dice altro;
4. **Cambiare il documento** e **Rimandare**, una riga per difetto o per gruppo;
5. **Decidere** per ultimo, con le lettere: per ogni domanda la scelta in parole semplici e il consiglio;
6. il percorso del file.

Accanto al codice di un difetto c'è sempre cosa succede: `D-08` da solo non dice niente a chi legge. L'ultima riga è una sola domanda: se confermare tutti i consigli o quali cambiare.

## 7. Dopo la risposta
- «Decidere» contiene solo domande aperte: a ogni risposta sposta la riga. Se c'è da lavorare sul codice diventa un lotto in «Correggere», nel giro giusto, con la decisione come proposta («torna il pulsante, deciso il gg/mm»); se l'app resta com'è va in «Cambiare il documento», altrimenti in «Rimandare». Scrivi la data nell'intestazione e rilancia `check`.
- Dove l'utente ha deciso che l'app resta com'è («Cambiare il documento» compreso): correggi l'atteso nel documento dei test, compila il `Decisione: ________` del dubbio collegato e segna il difetto con `python3 <S>/../collaudo/scripts/outcome.py state "<esito.md>" D-08 accettato`. Così il prossimo collaudo non lo ritrova. I difetti rimandati restano `aperto`.
- Proponi `/collaudo-correzione` per il giro «Prima», in una sessione nuova: questa ha già letto tutti i difetti, e quel contesto si ripaga a ogni passo.
