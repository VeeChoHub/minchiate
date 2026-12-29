#!/usr/bin/env python3
"""Controllo dello script dei lotti: python3 test_lots.py"""
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).with_name('lots.py')


def defect_row(number, severity, seen, state='aperto'):
    return f'| D-{number:02d} | {severity} | 1.{number} | {seen} | atteso {number} | {state} | |\n'


def lot_row(number, defects, title='Titolo'):
    return f'| L-{number:02d} {title} | {", ".join(f"D-{n:02d}" for n in defects)} | proposta {number} |\n'


TABLE = '| Lotto | Difetti | Proposta |\n|---|---|---|\n'
OUTCOME = ('# Esito collaudo Negozio 2.0\n\n## Difetti\n\n| D | Gravità | Percorso | Cosa si vede | Cosa doveva succedere | Stato | Schermata |\n'
           '|---|---|---|---|---|---|---|\n'
           # il file prima di «Causa» e i membri di un oggetto non contano
           + defect_row(1, 'alto', 'vedi `src/Home.tsx:1`. Causa: `src/cart/Cart.tsx:42` usa `cart.total`')
           + defect_row(2, 'medio', 'testo. Causa: `Cart.tsx:50`')
           + defect_row(3, 'basso', 'testo. Causa: `src/Orders.tsx`, come dice `docs/regole.md`')
           + defect_row(4, 'basso', 'senza motivo noto')
           + defect_row(5, 'medio', 'testo. Causa: `src/Orders.tsx:9`', 'corretto')
           + ''.join(defect_row(n, 'basso', 'testo. Causa: `src/Menu.tsx:1`') for n in range(10, 17))
           + defect_row(20, 'alto', 'testo. Causa: `src/Menu.tsx:2`'))
TRIAGE = ('# Smistamento Negozio 2.0\n\n## Correggere\n\n### Prima · dati\n' + TABLE
          + lot_row(1, [1]) + lot_row(2, [2]) + lot_row(3, [3]) + lot_row(4, [4]) + lot_row(5, [5])
          + '\n### Infine · rifiniture\n' + TABLE + lot_row(6, range(10, 17)) + lot_row(7, [20])
          + '\n## Rimandare\n| Difetti | Perché può aspettare |\n|---|---|\n')

with tempfile.TemporaryDirectory() as temporary:
    folder = Path(temporary)
    (folder / 'outcome.md').write_text(OUTCOME, encoding='utf-8')
    (folder / 'triage.md').write_text(TRIAGE, encoding='utf-8')

    def run(command, *arguments):
        files = [] if command == 'claim' else [folder / 'outcome.md', folder / 'triage.md']
        result = subprocess.run([sys.executable, str(SCRIPT), command, *map(str, [*files, *arguments])], capture_output=True, text=True)
        assert not result.stderr, result.stderr
        return result.returncode, result.stdout

    # stesso file e pochi difetti: un agente solo; il lotto già corretto non c'è più
    code, text = run('plan', 'prima')
    assert code == 0 and '4 difetti, 4 lotti, 1 agenti in 1 ondate' in text and 'L-05' not in text, text
    assert 'src/cart/Cart.tsx' in text and 'Home.tsx' not in text and 'cart.total' not in text and 'regole.md' not in text, text

    # stesso file ma troppi difetti per un agente: due ondate, e il modello segue la gravità
    code, text = run('plan', 'Infine')
    assert code == 0 and '2 agenti in 2 ondate' in text and 'L-06 · sonnet · 7' in text and 'L-07 · opus · 1' in text, text
    assert run('plan', 'Poi')[0] == 1

    code, text = run('brief', 'L-02', 'L-03')
    assert code == 0 and 'Proposta: proposta 2' in text and 'Atteso: atteso 3' in text and 'D-01' not in text, text
    code, text = run('brief', 'L-05')
    assert code == 1 and 'L-05' in text, text

    # una prenotazione è tutto o niente, si può ripetere, e «./» non la aggira
    claims = folder / 'claims'
    assert run('claim', claims, 'agente 1', 'src/a.ts', 'src/b.ts')[0] == 0 and run('claim', claims, 'agente 1', 'src/a.ts')[0] == 0
    code, text = run('claim', claims, 'agente 2', 'src/c.ts', './src/b.ts')
    assert code == 1 and 'src/b.ts (agente 1)' in text, text
    assert run('claim', claims, 'agente 3', 'src/c.ts')[0] == 0, 'il file libero non resta prenotato da chi è stato respinto'
    assert run('claim', claims, 'agente 3', '/tmp/a.ts')[0] == 2 and run('claim', claims, 'agente 3', '../a.ts')[0] == 2

print('ok')
