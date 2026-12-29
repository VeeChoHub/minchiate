# Formato del file degli esiti

`scripts/outcome.py` unisce qui i file dei singoli percorsi e `scripts/build_report.py` ne ricava la pagina. Titoli, righe «Esito» e colonne vanno scritti come qui: se qualcosa non torna, gli script lo elencano.

Chi esegue un percorso scrive un **file di lavoro** con le sole sezioni che lo riguardano, nello stesso formato: `### 2.1 · …` e, se servono, `## Difetti` (con l'intestazione della tabella), `## Osservazioni`, `## Dati di prova creati`. Niente intestazione e niente `## Parte`: le mette lo script. Nella prima colonna della tabella vanno i numeri dei passi del documento (`3`, `4-6`, `7, 9`): ognuno deve comparire.

Più percorsi girano insieme, quindi ognuno numera i suoi difetti da un numero provvisorio tutto suo (`D-20101` per il 2.1), anche nei nomi delle schermate. `outcome.py add` li cambia nei primi numeri liberi.

## Simboli
- ✅ come l'atteso.
- ❌ diverso dall'atteso: c'è sempre un difetto `D-NN` nella tabella «Difetti».
- ⚠️ fatto in modo adattato (altro spazio, altro dispositivo, dati diversi dal documento): si scrive cosa è cambiato e perché.
- ⏸ non fatto: si scrive cosa mancava.

Un passo che cita un difetto non è mai ✅. In fondo alla tabella ci sono le tre prove libere, righe che cominciano con «Libera:».

L'esito di un percorso è il peggiore dei suoi passi, prove libere comprese: ❌ se un passo è fallito, ⚠️ se un passo è adattato o non fatto, ✅ se sono tutti come l'atteso, ⏸ se il percorso non è stato fatto.

## Schermate
Nome del file: `<percorso>-<numero><lettera>-<cosa-si-vede>.jpg` (o `.png`), numerate nell'ordine in cui si fanno: `2.1-02-carrello-tre-articoli.jpg`, `2.1-12a-indirizzo-proposto.jpg`. Due prefissi speciali:
- `D-07-<cosa-si-vede>`: la prova di un difetto;
- `R-D07-<cosa-si-vede>`: il ritest di quel difetto.

Il nome diventa la didascalia nella pagina, quindi dice cosa si vede. Nel testo si cita il codice tra apici inversi, uno per schermata: `2.1-02`, `2.1-12a`.

## Il file

```markdown
# Esito collaudo <App> <versione> · giro del <gg-gg/mm/aaaa>

Documento: `<nome del documento dei test>` · Schermate: `<cartella>/`

| | |
|---|---|
| **<Versione nuova>** | <indirizzo, ramo e commit, tipo di build, simulatore> |
| **<Versione precedente>** | <indirizzo e versione> |
| **Server** | <quale ambiente; passi fatti e da chi> |
| **Account** | <quanti e con quali ruoli, senza email né password> |
| **Dispositivi** | <larghezze, simulatore, telefono> |

## Parte 2 · <Area>

### 2.1 · <titolo del percorso, come nel documento>
Preparazione: <cosa è stato creato o cambiato rispetto al documento>.

| Passo | Esito | Schermata |
|---|---|---|
| 1-2 <in breve> | ✅ <valori letti, testi visti> | `2.1-02` |
| 3 <in breve> | ❌ D-01: <cosa si vede invece dell'atteso> | `2.1-03`, `D-01` |
| 4 <in breve> | ⚠️ <cosa è stato adattato e perché> | `2.1-04` |
| 5 <in breve> | ⏸ <cosa mancava> | |
| Libera: <cosa hai provato fuori dai passi> | ✅ <cosa succede> | `2.1-05` |

**Esito 2.1:** ❌ D-01 (<in tre parole>); il resto come l'atteso.

## Difetti

| D | Gravità | Percorso | Cosa si vede | Cosa doveva succedere | Stato | Schermata |
|---|---|---|---|---|---|---|
| D-01 | alto | 2.1 | <fatto osservato, con i numeri; causa `file:riga` se trovata> | <atteso e fonte> | aperto | `D-01` |

## Osservazioni
<Cose viste che non sono difetti dell'app: problemi dell'ambiente, sospetti non riprodotti, dubbi del documento con quello che fa l'app.>

## Dati di prova creati
<Spazi, conti, file, con lo stato: da togliere, svuotati, tolti.>
```

Regole delle tabelle:
- nelle celle il carattere `|` non si usa: scrivi «/»;
- **Gravità**: bloccante, alto, medio, basso, come in `../../qa-test/references/contract.md`;
- **Percorso**: tutti i percorsi dove il difetto si vede, separati da virgola;
- **Stato**: `aperto`, `corretto`, `con riserva` (corretto, ma resta qualcosa: si dice cosa in «Cosa si vede») oppure `accettato` (limite noto, deciso dall'utente). È lo stato di **oggi** e si aggiorna a ogni ritest: la testata della pagina si calcola da qui.

## Dopo le correzioni
L'esito dei percorsi resta quello del primo giro. Si aggiorna la colonna «Stato» dei difetti e si aggiunge in fondo una sezione per ogni ritest:

```markdown
## Ritest · <gg/mm/aaaa>
Codice: <ramo e commit con le correzioni>.

| D | Prova | Esito | Schermata |
|---|---|---|---|
| D-01 | 2.1 passo 3, <spazio e file usati> | ✅ <cosa si vede ora, con i valori> | `R-D01` |
```

Lo stato si cambia con `outcome.py state`. Nella pagina un percorso ❌ con tutti i difetti chiusi diventa «superato» con l'etichetta «corretto al ritest»; se uno è `con riserva`, o se nel percorso ci sono passi ⚠️ o ⏸, diventa «con riserva».
