#!/usr/bin/env python3
"""Controllo del generatore: python3 test_build_report.py"""
import base64
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).with_name('build_report.py')
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')
PLAN = '### 0.1 Cosa si prova\n\n### 1.1 · Primo\n\n### 1.2 · Secondo\n\n### 1.10 · Terzo\n'
OUTCOME = '''# Esito collaudo Prova 2.0 · giro del 1/2/2030

Documento: `Piano`

## Parte 1 · Import

### 1.1 · Primo <b>
| Passo | Esito | Schermata |
|---|---|---|
| 1 Apri | ✅ «1.000,00» <script>alert(1)</script> | `1.1-01` |

**Esito 1.1:** ✅

### 1.2 · Secondo
| Passo | Esito | Schermata |
|---|---|---|
| 1 Apri | ❌ D-01: saldo sbagliato | `1.2-01a`, `D-01` |

**Esito 1.2:** ❌ D-01

### 1.10 · Terzo
**Esito 1.10:** ⏸️ manca il telefono

## Difetti

| D | Gravità | Percorso | Cosa si vede | Cosa doveva succedere | Stato | Schermata |
|---|---|---|---|---|---|---|
| D-01 | alto | 1.2 | saldo 9 | saldo 10 | aperto | `D-01` |
'''
RETEST = '\n## Ritest · 2/2/2030\n| D | Prova | Esito | Schermata |\n|---|---|---|---|\n| D-01 | 1.2 | ✅ saldo 10 | `R-D01` |\n'
SHOTS = ['1.1-01-apre.png', '1.2-01a-saldo.png', 'D-01-saldo-9.png', 'R-D01-saldo-10.png']


def run(folder, outcome):
    (folder / 'esito.md').write_text(outcome, encoding='utf-8')
    result = subprocess.run([sys.executable, str(SCRIPT), str(folder / 'esito.md'), str(folder / 'shots'), str(folder / 'out'),
                             '--piano', str(folder / 'piano.md')], capture_output=True, text=True)
    assert not result.stderr, result.stderr
    return result.returncode, result.stdout, (folder / 'out' / 'index.html').read_text(encoding='utf-8')


with tempfile.TemporaryDirectory() as temporary:
    folder = Path(temporary)
    (folder / 'shots').mkdir()
    (folder / 'piano.md').write_text(PLAN, encoding='utf-8')
    for name in SHOTS:
        (folder / 'shots' / name).write_bytes(PNG)

    code, output, page = run(folder, OUTCOME)
    assert code == 0, output
    assert 'Collaudo Prova 2.0: 1 difetto aperto' in page
    assert '<script>alert' not in page and 'Primo &lt;b&gt;' in page, 'il testo degli esiti va mostrato, non eseguito'
    assert 'class="chip ko" href="#p1-2"' in page and 'class="chip skip" href="#p1-10"' in page
    assert page.index('id="p1-2"') < page.index('id="p1-10"'), 'ordine numerico, non alfabetico'
    assert '{{' not in page
    images = json.loads((folder / 'out' / 'b' / '1-2.json').read_text())
    assert images['1.2-01a-saldo.png'].startswith('image/')
    assert [f['as'] for f in json.loads((folder / 'out' / 'publish.json').read_text())[0]][0] == 'index.html'

    # dopo il ritest la testata dice lo stato di oggi, e cambia solo quello che serve ripubblicare
    code, output, page = run(folder, OUTCOME.replace('| aperto |', '| corretto |') + RETEST)
    assert code == 0, output
    assert 'nessun difetto aperto' in page and 'corretto al ritest' in page and 'class="chip ok" href="#p1-2"' in page
    assert 'b/ritest.json' in output and 'b/1-1.json' not in output, output

    # ogni buco viene detto
    broken = (OUTCOME.replace('**Esito 1.1:** ✅', '').replace('### 1.10 · Terzo\n**Esito 1.10:** ⏸️ manca il telefono\n', '')
              .replace('`1.2-01a`', '`1.2-07`').replace('| aperto |', '| boh |'))
    code, output, _ = run(folder, broken)
    assert code == 1
    for expected in ['percorso 1.1: manca la riga', 'percorso 1.10 del documento senza esito', 'schermata 1.2-07 citata', 'stato «boh»']:
        assert expected in output, f'manca «{expected}» in:\n{output}'

print('ok')
