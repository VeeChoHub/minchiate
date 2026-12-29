#!/usr/bin/env python3
"""Controllo dello script degli esiti: python3 test_outcome.py"""
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).with_name('outcome.py')
PLAN = '''# Test plan · Prova 2.0

## 0. Prima di iniziare
### 0.1 Cosa si prova

## 1. Import
Ordine: 1.10 per ultimo.

### 1.1 · Primo
- [ ] 1. Apri
  - [ ] **Atteso:** «Uno»
- [ ] 2. Chiudi

### 1.2 · Secondo
- [ ] 1. Apri

### 1.10 · Terzo
- [ ] 1. Apri

## Appendice A. Preparazione di ogni Parte
### Parte 1
Conto «Banca» 10,00

### Parte 2
Altro
'''
OUTCOME = '# Esito collaudo Prova 2.0 · giro del 1/2/2030\n\nDocumento: `Piano`\n'
TABLE = '| Passo | Esito | Schermata |\n|---|---|---|\n'
DEFECTS = '\n## Difetti\n\n| D | Gravità | Percorso | Cosa si vede | Cosa doveva succedere | Stato | Schermata |\n|---|---|---|---|---|---|---|\n'
FREE = ''.join(f'| Libera: prova {n} | ✅ niente di strano | |\n' for n in (1, 2, 3))
FIRST = f'### 1.1 · Primo\n{TABLE}| 1-2 Apri il 05/11 | ✅ «Uno» | `1.1-01` |\n{FREE}\n**Esito 1.1:** ✅\n'
SECOND = (f'### 1.2 · Secondo\n{TABLE}| 1 Apri | ❌ D-01 | `1.2-01` |\n{FREE}\n**Esito 1.2:** ❌ D-01\n{DEFECTS}'
          '| D-01 | alto | 1.2 | saldo 9 | saldo 10 | aperto | `1.2-01` |\n\n## Dati di prova creati\n- conto «Banca»\n')
THIRD = f'### 1.10 · Terzo\nmanca il telefono\n\n**Esito 1.10:** ⏸️ manca il telefono\n\n## Dati di prova creati\n- azienda «Prova»\n'
# numeri provvisori: 1.2 lavora mentre altri percorsi trovano difetti
PROVISIONAL = (f'### 1.2 · Secondo\n{TABLE}| 1 Apri | ❌ D-10201, D-10202 | `1.2-01`, `D-10201` |\n{FREE}\n**Esito 1.2:** ❌ D-10201, D-10202\n{DEFECTS}'
               '| D-10201 | alto | 1.2 | saldo 7, come D-01 | saldo 10 | aperto | `D-10201` |\n| D-10202 | basso | 1.2 | ordine D-20240 grigio | blu | aperto | `1.2-01` |\n')
RETEST = '## Ritest · 2/2/2030\n| D | Prova | Esito | Schermata |\n|---|---|---|---|\n| D-01 | 1.2 | ✅ saldo 10 | `R-D01` |\n'

with tempfile.TemporaryDirectory() as temporary:
    folder = Path(temporary)
    (folder / 'shots').mkdir()
    for name in ['1.1-01-uno.png', '1.2-01-saldo.png', 'R-D01-saldo.png']:
        (folder / 'shots' / name).write_bytes(b'x')
    plan, outcome = folder / 'plan.md', folder / 'outcome.md'
    plan.write_text(PLAN, encoding='utf-8')
    outcome.write_text(OUTCOME, encoding='utf-8')

    def run(*arguments):
        result = subprocess.run([sys.executable, str(SCRIPT), *map(str, arguments)], capture_output=True, text=True)
        assert not result.stderr, result.stderr
        return result.returncode, result.stdout

    def add(text):
        (folder / 'piece.md').write_text(text, encoding='utf-8')
        return run('add', outcome, plan, folder / 'piece.md', folder / 'shots')

    code, text = run('path', plan, '1.1')
    assert code == 0 and 'Ordine: 1.10' in text and 'Conto «Banca»' in text
    assert 'Secondo' not in text and 'Altro' not in text, 'solo il percorso chiesto e la sua Parte'
    assert run('path', plan, '../etc')[0] == 2

    # in disordine: restano ordinati per numero, e le sezioni in fondo si sommano
    for piece in (THIRD, SECOND, FIRST):
        code, text = add(piece)
        assert code == 0, text
    merged = outcome.read_text(encoding='utf-8')
    order = [merged.index(mark) for mark in ['## Parte 1 · Import', '### 1.1 ·', '### 1.2 ·', '### 1.10 ·', '## Difetti', '## Dati di prova']]
    assert order == sorted(order), merged
    assert 'azienda «Prova»' in merged and 'conto «Banca»' in merged and merged.count('| D | Gravità') == 1
    code, text = run('next', outcome, plan)
    assert 'fatti 3 su 3' in text and 'primo difetto libero: D-02' in text and 'D-01 (alto, 1.2)' in text, text

    # rifare un percorso lo sostituisce, non lo raddoppia
    assert add(SECOND.replace('saldo 9', 'saldo 8'))[0] == 0
    merged = outcome.read_text(encoding='utf-8')
    assert merged.count('### 1.2 ·') == 1 and merged.count('| D-01 | alto') == 1 and 'saldo 8' in merged and 'saldo 9' not in merged

    # un file incompleto viene respinto e gli esiti non cambiano
    for broken, expected in [(FIRST.replace('| 1-2 ', '| 1 '), 'passi senza esito: 2'),
                             (FIRST.replace('**Esito 1.1:** ✅', ''), 'manca la riga'),
                             (FIRST.replace('`1.1-01`', '`1.1-09`'), 'schermata 1.1-09'),
                             (FIRST.replace('1.1', '1.7'), 'non è nel documento'),
                             (FIRST.replace('✅ «Uno»', '✅ «Due», vedi D-01'), 'è ✅ ma cita D-01'),
                             (FIRST.replace('✅ «Uno»', '⚠️ altro spazio'), 'dai suoi passi l\'esito è ⚠'),
                             (FIRST.replace('| Libera: prova 3 | ✅ niente di strano | |\n', ''), 'prove libere 2 su 3'),
                             ('testo', 'nel file non c')]:
        code, text = add(broken)
        assert code == 1 and expected in text, text
    assert outcome.read_text(encoding='utf-8') == merged

    # i numeri provvisori prendono i primi liberi negli esiti, nel file del percorso e nelle schermate
    (folder / 'shots' / 'D-10201-saldo-sbagliato.png').write_bytes(b'x')
    (folder / 'shots' / 'D-02-di-un-altro.png').write_bytes(b'y')
    code, text = add(PROVISIONAL)
    assert code == 0 and 'D-10201 ora è D-02, D-10202 ora è D-03' in text and 'primo difetto libero: D-04' in text, text
    renumbered = outcome.read_text(encoding='utf-8')
    assert 'D-102' not in renumbered + (folder / 'piece.md').read_text(encoding='utf-8')
    assert '| D-02 | alto | 1.2 | saldo 7, come D-01 |' in renumbered and '| D-03 | basso | 1.2 | ordine D-20240 grigio |' in renumbered
    assert (folder / 'shots' / 'D-02-saldo-sbagliato.png').exists() and not (folder / 'shots' / 'D-10201-saldo-sbagliato.png').exists()
    # riunire lo stesso file non assegna numeri nuovi; un nome già preso non si sovrascrive
    assert add((folder / 'piece.md').read_text(encoding='utf-8'))[0] == 0 and outcome.read_text(encoding='utf-8') == renumbered
    for name in ('D-10201-uguale.png', 'D-04-uguale.png'):
        (folder / 'shots' / name).write_bytes(b'z')
    code, text = add(PROVISIONAL)
    assert code == 1 and 'D-04-uguale.png: esiste già' in text and outcome.read_text(encoding='utf-8') == renumbered, text
    outcome.write_text(merged, encoding='utf-8')

    assert add(RETEST)[0] == 0
    assert run('state', outcome, 'D-01', 'corretto')[0] == 0 and run('state', outcome, 'D-09', 'corretto')[0] == 1
    merged = outcome.read_text(encoding='utf-8')
    assert '| saldo 8 | saldo 10 | corretto | `1.2-01` |' in merged and merged.index('## Ritest') > merged.index('## Dati di prova')
    assert not list(folder.glob('*.tmp'))

print('ok')
