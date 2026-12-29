#!/usr/bin/env python3
"""Divide i lotti di un giro tra gli agenti, prepara i loro messaggi ed evita che due scrivano lo stesso file.

uso: python3 lots.py plan  <esito.md> <smistamento.md> <giro>
         ondate e agenti di un giro (Prima, Poi, Infine), con modello, difetti e file
     python3 lots.py brief <esito.md> <smistamento.md> <L-NN> [<L-NN> …]
         proposta e difetti dei lotti indicati, per l'agente che li corregge
     python3 lots.py claim <cartella> <agente> <file> [<file> …]
         prenota i file, con il percorso dalla radice del repository; se uno è di un altro agente non ne prenota nessuno

I lotti stanno nello smistamento (../../collaudo-smistamento/SKILL.md). Esce con 1 se non c'è niente da fare o un file è occupato.
"""
import os
import re
import sys
from itertools import combinations
from pathlib import Path
from urllib.parse import quote

sys.dont_write_bytecode = True  # niente __pycache__ nella cartella del plugin
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'collaudo-smistamento' / 'scripts'))

from triage import URGENT_SEVERITIES, describe, is_open, label, parse_triage, read, read_defects

LOT_CODE = re.compile(r'\bL-\d+\b')
# un file citato nella causa: `src/cart/Cart.tsx` oppure `Cart.tsx:42`. Senza cartella serve la riga, altrimenti `cart.total` sembra un file.
# Le fonti in Markdown non sono codice da toccare
SOURCE_FILE = re.compile(r'(?<![\w/.-])((?:[\w@.-]+/)+[\w@.-]+\.(?!md\b)[a-z]{1,6}(?![\w/])|[\w@-]+\.(?!md\b)[a-z]{1,6}(?=:\d))')
CAUSE = re.compile(r'\bcausa\b', re.I)
FIRST_ROUND = 'Prima'
# ponytail: misura presa da una sola correzione reale; oltre, il contesto riletto costa più di un agente in più
MAX_DEFECTS_PER_AGENT = 6


# --- lotti e ondate ---------------------------------------------------------------------

def cited_files(defect):
    cause = CAUSE.search(defect['seen'])
    return set(SOURCE_FILE.findall(defect['seen'][cause.start():])) if cause else set()


def read_lots(defects, rows):
    """I lotti da correggere con i soli difetti ancora aperti; quelli già chiusi per intero non ci sono."""
    lots = []
    for row in rows:
        code = LOT_CODE.search(row['cells'].get('Lotto', ''))
        still_open = [n for n in row['defects'] if n in defects and is_open(defects[n])]
        if code and still_open:
            lots.append({'code': code.group(0), 'title': row['cells']['Lotto'], 'proposal': row['cells'].get('Proposta', ''),
                         'round': row['round'], 'defects': still_open, 'files': set().union(*(cited_files(defects[n]) for n in still_open)),
                         'urgent': any(defects[n]['severity'] in URGENT_SEVERITIES for n in still_open)})
    return lots


def same_file(first, second):
    """Il collaudo cita un file anche con un pezzo solo del percorso: `Cart.tsx` e `src/cart/Cart.tsx`."""
    return first == second or first.endswith('/' + second) or second.endswith('/' + first)


def shared_files(first, second):
    return sum(same_file(a, b) for a in first['files'] for b in second['files'])


def merge(first, second):
    return {'lots': first['lots'] + second['lots'], 'defects': first['defects'] + second['defects'], 'files': first['files'] | second['files']}


def merge_while_small(jobs, allowed):
    """Unisce due lavori alla volta finché stanno in un agente: prima quelli con più file in comune, poi i più piccoli."""
    jobs = list(jobs)
    while True:
        pairs = [(a, b) for a, b in combinations(jobs, 2) if len(a['defects'] + b['defects']) <= MAX_DEFECTS_PER_AGENT and allowed(a, b)]
        if not pairs:
            return jobs
        first, second = max(pairs, key=lambda p: (shared_files(*p), -len(p[0]['defects'] + p[1]['defects'])))
        jobs = [job for job in jobs if job is not first and job is not second] + [merge(first, second)]


def plan_waves(lots):
    """Lotti sugli stessi file: allo stesso agente se sono piccoli, altrimenti in ondate diverse."""
    jobs = merge_while_small([{'lots': [lot], 'defects': lot['defects'], 'files': lot['files']} for lot in lots], shared_files)
    waves = []
    for job in sorted(jobs, key=lambda j: -len(j['files'])):
        wave = next((w for w in waves if not any(shared_files(job, other) for other in w)), None)
        if wave is None:
            waves.append([job])
        else:
            wave.append(job)
    return [merge_while_small(wave, lambda a, b: True) for wave in waves]


def model_for(job):
    return 'opus' if any(lot['urgent'] or lot['round'] == FIRST_ROUND for lot in job['lots']) else 'sonnet'


# --- comandi ------------------------------------------------------------------------------

def load_lots(outcome_file, triage_file):
    defects, _ = read_defects(read(outcome_file))
    return defects, read_lots(defects, parse_triage(read(triage_file)))


def command_plan(outcome_file, triage_file, wanted_round):
    _, lots = load_lots(outcome_file, triage_file)
    lots = [lot for lot in lots if (lot['round'] or '').lower() == wanted_round.lower()]
    if not lots:
        print(f'nessun lotto aperto nel giro «{wanted_round}»')
        return 1
    waves = plan_waves(lots)
    print(f'giro {wanted_round}: {sum(len(l["defects"]) for l in lots)} difetti, {len(lots)} lotti, '
          f'{sum(map(len, waves))} agenti in {len(waves)} ondate')
    for number, wave in enumerate(waves, 1):
        print(f'\nondata {number}')
        for job in wave:
            print(f'- {" ".join(lot["code"] for lot in job["lots"])} · {model_for(job)} · {len(job["defects"])} difetti'
                  f' · file: {", ".join(sorted(job["files"])) or "non indicati dal collaudo"}')
    return 0


def command_brief(outcome_file, triage_file, *codes):
    defects, lots = load_lots(outcome_file, triage_file)
    known = {lot['code']: lot for lot in lots}
    unknown = [code for code in codes if code not in known]
    if unknown:
        print('senza difetti aperti, o non in «Correggere»: ' + ', '.join(unknown))
        return 1
    for code in codes:
        print(f'# {known[code]["title"]}\nProposta: {known[code]["proposal"]}\n')
        print('\n\n'.join(describe(n, defects[n]) for n in known[code]['defects']) + '\n')
    return 0


def command_claim(folder, agent, *files):
    paths = [os.path.normpath(file) for file in files]
    outside = [path for path in paths if os.path.isabs(path) or path.startswith('..')]
    if outside:
        print('serve il percorso dalla radice del repository: ' + ', '.join(outside))
        return 2
    Path(folder).mkdir(parents=True, exist_ok=True)
    taken, busy = [], []
    for path in paths:
        claim = Path(folder) / quote(path, safe='')
        try:
            with open(claim, 'x', encoding='utf-8') as file:  # 'x' è atomico: tra due agenti insieme vince uno solo
                file.write(agent)
            taken.append(claim)
        except FileExistsError:
            owner = claim.read_text(encoding='utf-8')
            if owner != agent:
                busy.append(f'{path} ({owner or "un altro agente"})')
    if busy:
        for claim in taken:
            claim.unlink()
        print('OCCUPATI: ' + ', '.join(busy))
        return 1
    print('prenotati: ' + ', '.join(paths))
    return 0


COMMANDS = {'plan': (command_plan, 3, 3), 'brief': (command_brief, 3, None), 'claim': (command_claim, 3, None)}


def main(arguments):
    command, least, most = COMMANDS.get(arguments[0] if arguments else '', (None, 0, 0))
    given = len(arguments) - 1
    if not command or given < least or (most is not None and given > most):
        print(__doc__)
        return 2
    return command(*arguments[1:])


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
