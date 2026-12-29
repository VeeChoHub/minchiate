#!/usr/bin/env python3
"""Controllo del pianificatore delle corsie: python3 test_lanes.py"""
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).with_name('lanes.py')


def path(path_id, lane):
    return f'### {path_id} · Titolo\n\n**Serve:** niente\n' + (f'**Corsia:** {lane}\n' if lane else '') + '- [ ] 1. Apri\n\n'


PLAN = ('# Test plan · Prova 2.0\n\n## 0. Prima di iniziare\n### 0.1 Cosa si prova\n\n## 1. Acquisti\n\n'
        + path('1.1', 'cambia Anna, Notifiche')
        + path('1.2', 'cambia anna; usa notifiche')
        + path('1.3', 'cambia Bruno; usa notifiche')
        + path('1.4', 'cambia Carla; dopo 1.2')
        + path('1.5', 'cambia Dario; attesa 45 min')
        + '## 2. Compensi\n\n'
        + path('2.1', 'cambia tutto; dopo Parte 1')
        + path('2.2', 'cambia niente')
        + path('2.10', ''))
DONE = '### {0} · Titolo\n\n**Esito {0}:** ✅\n\n'

with tempfile.TemporaryDirectory() as temporary:
    folder = Path(temporary)
    plan, outcome, beside = folder / 'plan.md', folder / 'outcome.md', folder / 'corsie.md'

    def run(*arguments, plan_text=PLAN, done=()):
        plan.write_text(plan_text, encoding='utf-8')
        outcome.write_text('# Esito\n\n## Parte 1 · Acquisti\n\n' + ''.join(DONE.format(p) for p in done), encoding='utf-8')
        result = subprocess.run([sys.executable, str(SCRIPT), *map(str, arguments)], capture_output=True, text=True)
        assert not result.stderr, result.stderr
        return result.returncode, result.stdout

    def ready(*options, **files):
        code, text = run('ready', outcome, plan, *options, **files)
        return code, [line.split(' ')[1] for line in text.split('\n') if line.startswith('- ')], text

    # prima l'attesa lunga; 1.1 e 1.2 cambiano Anna; 1.1 ferma le notifiche che 1.3 usa
    code, started, text = ready()
    assert code == 0 and started == ['1.5', '1.2', '1.3', '2.2'], text
    assert '- 1.5 · primo difetto D-10501 · attesa 45 min' in text and 'girano da soli: 2.10' in text, text
    assert ready('--massimo', '2')[1] == ['1.5', '1.2']
    # finché 1.3 usa le notifiche, chi le ferma aspetta; finché 1.2 non ha un esito, 1.4 aspetta
    assert ready('--in-corso', '1.3,1.5', done=['1.2'])[1] == ['1.4', '2.2']
    assert ready('--in-corso', '1.2,1.5')[1] == ['1.3', '2.2']
    # «dopo Parte 1» e «cambia tutto»: parte solo quando non gira nient'altro
    part_1 = ['1.1', '1.2', '1.3', '1.4', '1.5']
    assert ready('--in-corso', '2.2', done=part_1)[1] == []
    assert ready(done=[*part_1, '2.2', '2.10'])[1] == ['2.1']
    # al ritest contano solo i percorsi scelti, anche se hanno già un esito
    assert ready('--tra', '1.1,1.2,1.4', done=part_1)[1] == ['1.2'] and ready('--tra', '1.1,1.3', done=part_1)[1] == ['1.1']
    assert ready('--in-corso', '9.9')[0] == 1

    # il file a parte completa i documenti che non hanno le righe
    beside.write_text('2.10: cambia niente\n', encoding='utf-8')
    code, text = run('check', plan, '--corsie', beside)
    assert code == 0 and '8 percorsi in' in text and 'anna (2)' in text, text
    assert run('check', plan)[0] == 1

    for lane, expected in [('cambia Anna; dopo 7.7', '«dopo 7.7» non è nel documento'), ('usa notifiche', 'manca «cambia»'),
                           ('blocca Anna', 'non comincia con'), ('cambia Anna; attesa lunga', 'in minuti'),
                           ('cambia Anna; dopo 1.4', 'si rincorrono')]:
        code, text = run('check', plan, plan_text=PLAN.replace('cambia anna; usa notifiche', lane))
        assert code == 1 and expected in text, text

print('ok')
