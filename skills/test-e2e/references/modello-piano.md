# Modello del documento

Le parti tra `< >` si sostituiscono. Titoli, ordine e simboli restano questi: `/collaudo` dà a ogni agente solo il suo percorso, e lo ritaglia dai titoli `## <parte>. <area>`, `### <parte>.<numero> · <titolo>` e, nell'Appendice A, `### Parte <parte>`. Il punto a metà altezza (`·`) c'è solo nei titoli dei percorsi: le sezioni 0.x non ce l'hanno, quindi non contano come percorsi.

## Formato di un percorso

```markdown
### 2.1 · <Dove>: <cosa si fa, in parole dell'utente>

**Copre:** <casi, punti delle note, paragrafi delle specifiche>
**Serve:** <spazio e tipo, ruolo, dispositivo, percorsi da fare prima, dati già presenti con i valori, file con il percorso relativo>
**Corsia:** cambia <account e dati che modifica>; usa <servizi comuni che gli servono>; dopo <percorsi>; attesa <minuti> min
**Passi:**
- [ ] 1. <un'azione, con le voci tra « »>
  - [ ] **Atteso:** <il risultato esatto> (<fonte>)
- [ ] 2. <un'azione>
- [ ] 3. <un'azione>
  - [ ] **Atteso:** <il risultato esatto> (<fonte>; dubbio 4)
```

Un'azione per passo, numerata da 1 in ogni percorso: gli esiti citano il numero, e `/collaudo` controlla che non ne manchi nessuno. Un percorso si legge da solo: quello che serve sapere sta in «Serve», nelle note della sua Parte o nella sua preparazione, non in un altro percorso. L'atteso sta sotto il passo che lo produce. Se un valore va annotato per dopo, il passo finisce con `________`.

Esempio di atteso che si può controllare: «3 articoli · Totale 128,40 €», pulsante «Paga» grigio e spento, nello storico c'è una riga sola con lo stato «In preparazione». Esempio che non si può controllare: «la tabella si carica correttamente».

## La riga «Corsia»
`/collaudo` fa girare più percorsi insieme e sceglie quali da questa riga: due percorsi si escludono quando uno **cambia** quello che l'altro cambia o usa. Conta il nome alla lettera, quindi ogni account e ogni servizio si chiama nello stesso modo in tutto il documento. «cambia» c'è sempre, le altre voci solo se servono.

| Voce | Cosa ci va, separato da virgole |
|---|---|
| `cambia` | gli account con cui si entra, gli spazi e i dati che il percorso modifica, i servizi comuni che ferma. `cambia niente` se legge soltanto o ha un database suo. `cambia tutto` se deve girare da solo: un'operazione su tutti i dati, un atteso che conta i dati di tutti, un blocco per indirizzo di rete |
| `usa` | quello che deve restare com'è mentre lavora: le notifiche di pagamento accese, l'account amministratore con cui guarda soltanto |
| `dopo` | i percorsi di cui usa il risultato, anche `Parte 3` per tutti quelli di una Parte. Ogni vincolo d'ordine scritto nel documento sta anche qui |
| `attesa` | i minuti in cui si aspetta e basta (una scadenza): questi percorsi partono per primi |

Esempio: `**Corsia:** cambia Business 2, Anna, notifiche di pagamento; usa Amministratore; dopo 2.1; attesa 45 min`.

## Scheletro del documento

```markdown
# Test plan · <App> <versione>, collaudo end-to-end a mano (ramo `<ramo>`)

<Tre-cinque righe: cosa porta la versione, in parole dell'utente.>

Questo documento è per chi prova l'app **a mano**, senza leggere il codice. Ogni percorso dice cosa preparare, cosa toccare e cosa si deve vedere.

> **<L'invariante della versione: la frase che deve restare vera sempre, ad esempio «un ordine pagato non si perde e non si addebita due volte».>** Se un percorso la rompe, fermati e segnalalo subito: è il difetto più grave che si può trovare qui.

Le Parti sono ordinate **per rischio decrescente**.

| Parte | Cosa | Perché in questa posizione |
|---|---|---|
| **0** | Prima di iniziare | <…> |
| **1** | Non regressione e convivenza con la <versione precedente> | <…> |

🔴 <Solo se è vero: l'ambiente di prova usa il database di produzione. Solo account di prova e file finti.>

⚠️ Prima di iniziare, leggi l'Appendice D: ogni dubbio cambia un atteso.

## 0. Prima di iniziare

### 0.1 Cosa si prova, e dove
<Tabella: build con il commit atteso e lo spazio per scrivere quello trovato; computer e larghezze; telefono; versione precedente; date in cui gli attesi valgono.>

### 0.2 Server
<Caselle: migrazioni, funzioni, processi pianificati, versione minima, nell'ordine in cui vanno fatti. Chi prova controlla che siano fatti, non li fa.>

### 0.3 Account
<Tabella: sigla, chi è e con quale ruolo, in quali Parti serve, email da scrivere. Mai password.>

### 0.4 File di prova
<Pacchetti già esistenti e dove sono; file creati con questo documento; file che mancano ancora e quali percorsi bloccano.>

### 0.5 Come segnare l'esito
- Casella spuntata: il passo dà **esattamente** l'atteso.
- Altrimenti la casella resta vuota, accanto si scrive **❌ D-NN** e il difetto va in fondo, con una schermata.
- Un difetto che cambia un numero si segnala subito, senza aspettare la fine.
- Un passo che non si può fare: **⏸** e il motivo.
- Se l'atteso sembra sbagliato, si segnala lo stesso e si scrive il dubbio.

## 1. Non regressione e convivenza con la <versione precedente>

### 1.1 · <…>

## 2. <Area>
<Account e spazi della Parte; ordine di esecuzione, se non è quello dei numeri.>

### 2.1 · <…>

## Fuori da questo giro
<Limiti già noti, decisioni che si aspettano dal cliente: non sono difetti nuovi.>

## Esito finale

| Parte | Percorsi | ✅ | ❌ | ⏸ | Note |
|---|---|---|---|---|---|

### Difetti trovati

| D | Percorso e passo | Dispositivo, account, ora | Cosa si vede | Cosa doveva succedere | Schermata |
|---|---|---|---|---|---|

## Appendice A. Preparazione di ogni Parte

### Parte 2
<Spazi e utenti, dati già presenti con i loro valori, impostazioni, contenuto dei file creati.>

## Appendice B. Copertura
| Caso o punto | Percorso |
|---|---|

## Appendice C. Casi lasciati ai test automatici
<Caso, motivo per cui a mano non si può fare.>

## Appendice D. Dubbi da chiudere prima di iniziare
### Possibili difetti visti scrivendo questo documento
1. **<Titolo> (percorso <N.M>):** <cosa vuole la fonte, cosa fa oggi l'app>. `Decisione: ________`

### Fonti che non bastano o si contraddicono
1. **<Titolo> (percorso <N.M>):** <fonte A dice…, fonte B dice…>. Qui è scritto: <la scelta>. `Decisione: ________`
```
