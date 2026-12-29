#!/usr/bin/env python3
"""Controllo dello script dello smistamento: python3 test_triage.py"""
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).with_name('triage.py')
OUTCOME = '''# Esito collaudo Negozio 2.0 · giro del 1/2/2030

## Parte 1 · Ordini

## Difetti

| D | Gravità | Percorso | Cosa si vede | Cosa doveva succedere | Stato | Schermata |
|---|---|---|---|---|---|---|
| D-01 | alto | 1.1 | totale 9, come in D-02 | totale 10 | aperto | `D-01` |
| D-02 | basso | 1.1, 1.2 | «1 articoli» | «1 articolo» | aperto | `D-02` |
| D-03 | medio | 1.2 | manca «Acquista» | c'è | con riserva | `D-03` |
| D-04 | medio | 1.2 | avviso scuro | avviso rosso | aperto | `D-04` |
| D-05 | basso | 1.3 | menu lento | menu rapido | aperto | `D-05` |
| D-06 | alto | 1.3 | ordine perso | ordine salvato | corretto | `D-06` |

## Osservazioni
- D-99 non è un difetto.
'''
TRIAGE = '''# Smistamento Negozio 2.0 · 2/2/2030

## Correggere

### Prima · dati, soldi, sicurezza e accesso
| Lotto | Difetti | Proposta |
|---|---|---|
| L-01 Totali | D-01 | il totale torna, a differenza di D-04 |

### Infine · rifiniture
| Lotto | Difetti | Proposta |
|:---|---|---|
| L-02 Testi | D-2 | singolare e plurale |

## Cambiare il documento
| Difetti | Percorso e passo | Atteso giusto | Perché |
|---|---|---|---|
| D-04 | 1.2 passo 3 | avviso scuro | è come nel mockup |

## Decidere
| Domanda | Difetti | Perché serve l'utente | Consiglio |
|---|---|---|---|
| A. «Acquista» | D-03 | tolto apposta | rimetterlo |

## Rimandare
| Difetti | Perché può aspettare |
|---|---|
| D-05 | si nota appena |
'''

with tempfile.TemporaryDirectory() as temporary:
    outcome, triage = Path(temporary) / 'outcome.md', Path(temporary) / 'triage.md'
    outcome.write_text(OUTCOME, encoding='utf-8')

    def run(*arguments):
        result = subprocess.run([sys.executable, str(SCRIPT), *map(str, arguments)], capture_output=True, text=True)
        assert not result.stderr, result.stderr
        return result.returncode, result.stdout

    def check(text):
        triage.write_text(text, encoding='utf-8')
        return run('check', outcome, triage)

    code, text = run('defects', outcome)
    assert code == 0 and 'difetti aperti 5 su 6: 0 bloccante, 1 alto, 2 medio, 2 basso' in text, text
    assert 'D-03 · medio · con riserva · 1.2' in text and 'Atteso: totale 10' in text and 'D-06' not in text, text

    # D-2 vale D-02, i codici fuori dalla colonna «Difetti» non contano, il difetto già corretto può mancare
    code, text = check(TRIAGE)
    assert code == 0 and 'DA SISTEMARE' not in text, text
    assert '| Correggere | 2 | 2 | 0 | 1 | 0 | 1 |' in text and '| **Totale** | 5 | 5 | 0 | 1 | 2 | 2 |' in text, text

    for broken, expected in [(TRIAGE.replace('| D-05 |', '| |'), 'D-05 (basso) non è nello smistamento'),
                             (TRIAGE.replace('| D-05 |', '| |'), 'nessun codice nella colonna'),
                             (TRIAGE.replace('| D-05 |', '| D-05, D-03 |'), 'D-03 compare 2 volte'),
                             (TRIAGE.replace('| D-05 |', '| D-05, D-77 |'), 'D-77 non è tra i difetti'),
                             (TRIAGE.replace('| rimetterlo |', '| |'), '«Consiglio» è vuota'),
                             (TRIAGE.replace('| Proposta |', '| Idea |'), '«Proposta» è vuota o manca'),
                             (TRIAGE.replace('| D-05 |', '| D-01, D-05 |').replace('| L-01 Totali | D-01 |', '| L-01 Totali | D-05 |'),
                              'D-01 è alto: non si può rimandare'),
                             (TRIAGE.replace('## Rimandare', '## Dopo'), 'D-05 (basso) non è nello smistamento'),
                             ('testo', 'D-01 (alto) non è nello smistamento')]:
        code, text = check(broken)
        assert code == 1 and expected in text, (expected, text)

    # una riga degli esiti che non si può contare si segnala, non si salta
    for broken, expected in [(OUTCOME.replace('| D-05 | basso', '| D-5a | basso'), 'codice «D-5a» non leggibile'),
                             (OUTCOME.replace('| D-05 | basso', '| D-04 | basso'), 'D-04 è su due righe')]:
        outcome.write_text(broken, encoding='utf-8')
        for code, text in (run('defects', outcome), check(TRIAGE)):
            assert code == 1 and expected in text, (expected, text)

    assert run()[0] == 2 and run('check', outcome)[0] == 2

print('ok')
