#!/usr/bin/env python3
"""Estrae i difetti aperti di un collaudo e controlla che lo smistamento li contenga tutti, una volta sola.

uso: python3 triage.py defects <esito.md>
         i difetti aperti, uno per blocco: codice, gravità, percorsi, cosa si vede, cosa doveva succedere
     python3 triage.py check   <esito.md> <smistamento.md>
         difetti mancanti, doppi, inesistenti o illeggibili, righe incomplete; poi la tabella dei conteggi

I formati sono in ../SKILL.md e in ../../collaudo/references/formato-esito.md. Esce con 1 se c'è qualcosa da sistemare.
"""
import re
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True  # niente __pycache__ nella cartella del plugin
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'collaudo' / 'scripts'))

from build_report import SEVERITIES, parse_outcome, split_cells

DEFECT_CODE = re.compile(r'\bD-(\d+)\b')
CLOSED_STATES = {'corretto', 'accettato'}
URGENT_SEVERITIES = {'bloccante', 'alto'}
POSTPONED = 'Rimandare'
# destinazione -> colonne che non possono restare vuote
REQUIRED_CELLS = {
    'Correggere': ['Lotto', 'Proposta'],
    'Cambiare il documento': ['Atteso giusto', 'Perché'],
    'Decidere': ['Domanda', 'Consiglio'],
    POSTPONED: ['Perché può aspettare'],
}


def defect_number(code):
    """D-7 e D-07 sono lo stesso difetto."""
    match = DEFECT_CODE.search(code)
    return int(match.group(1)) if match else None


def label(number):
    return f'D-{number:02d}'


def read_defects(outcome):
    """I difetti per numero, e le righe che resterebbero fuori: codice illeggibile o usato due volte."""
    defects, problems = {}, []
    for defect in parse_outcome(outcome)['defects']:
        number = defect_number(defect['id'])
        if number is None:
            problems.append(f'esiti: codice «{defect["id"]}» non leggibile, si scrive D-NN')
        elif number in defects:
            problems.append(f'esiti: {label(number)} è su due righe')
        else:
            defects[number] = defect
    return defects, problems


def is_open(defect):
    return defect['state'] not in CLOSED_STATES


def parse_triage(text):
    """Le righe di tutte le tabelle, ognuna con la destinazione e il giro (i titoli «## …» e «### …» che ha sopra)."""
    rows, destination, fix_round, header = [], None, None, None
    for line in text.split('\n'):
        if not line.startswith('|'):
            header = None
            if line.startswith('## '):
                destination, fix_round = line[3:].strip(), None
            elif line.startswith('### '):
                fix_round = line[4:].split('·')[0].strip()
        elif header is None:
            header = split_cells(line)
        elif not re.fullmatch(r'[|\s:-]+', line) and destination in REQUIRED_CELLS:
            cells = dict(zip(header, split_cells(line)))
            rows.append({'destination': destination, 'round': fix_round, 'cells': cells,
                         'defects': [int(n) for n in DEFECT_CODE.findall(cells.get('Difetti', ''))]})
    return rows


def describe(number, defect):
    state = '' if defect['state'] == 'aperto' else f' · {defect["state"]}'
    return (f'{label(number)} · {defect["severity"]}{state} · {", ".join(defect["paths"])}\n'
            f'Si vede: {defect["seen"]}\nAtteso: {defect["expected"]}')


def find_problems(defects, rows):
    placed = Counter(number for row in rows for number in row['defects'])
    problems = [f'{label(n)} ({d["severity"]}) non è nello smistamento' for n, d in sorted(defects.items()) if is_open(d) and not placed[n]]
    problems += [f'{label(n)} compare {times} volte' for n, times in sorted(placed.items()) if times > 1]
    problems += [f'{label(n)} non è tra i difetti del collaudo' for n in sorted(placed) if n not in defects]
    for row in rows:
        name = f'{row["destination"]}, riga «{next(iter(row["cells"].values()), "")[:40]}»'
        if not row['defects']:
            problems.append(f'{name}: nessun codice nella colonna «Difetti»')
        problems += [f'{name}: «{column}» è vuota o manca' for column in REQUIRED_CELLS[row['destination']] if not row['cells'].get(column)]
        if row['destination'] == POSTPONED:
            problems += [f'{label(n)} è {defects[n]["severity"]}: non si può rimandare' for n in row['defects']
                         if n in defects and defects[n]['severity'] in URGENT_SEVERITIES]
    return problems


def count_table(defects, rows):
    lines = ['| Destinazione | Righe | Difetti | ' + ' | '.join(SEVERITIES) + ' |', '|---' * (3 + len(SEVERITIES)) + '|']
    total = Counter()
    for destination in REQUIRED_CELLS:
        section = [row for row in rows if row['destination'] == destination]
        by_severity = Counter(defects[n]['severity'] for row in section for n in row['defects'] if n in defects)
        total.update(by_severity)
        lines.append(count_row(destination, len(section), by_severity))
    return '\n'.join([*lines, count_row('**Totale**', len(rows), total)])


def count_row(name, row_count, by_severity):
    return f'| {name} | {row_count} | {by_severity.total()} | ' + ' | '.join(str(by_severity[s]) for s in SEVERITIES) + ' |'


# --- comandi --------------------------------------------------------------------------

def read(path):
    return Path(path).read_text(encoding='utf-8')


def command_defects(outcome_file):
    defects, problems = read_defects(read(outcome_file))
    for problem in problems:
        print('DA SISTEMARE:', problem)
    still_open = {n: d for n, d in sorted(defects.items()) if is_open(d)}
    counts = Counter(d['severity'] for d in still_open.values())
    print(f'difetti aperti {len(still_open)} su {len(defects)}: ' + ', '.join(f'{counts[s]} {s}' for s in SEVERITIES))
    for number, defect in still_open.items():
        print('\n' + describe(number, defect))
    return 1 if problems or not defects else 0


def command_check(outcome_file, triage_file):
    (defects, problems), rows = read_defects(read(outcome_file)), parse_triage(read(triage_file))
    problems += find_problems(defects, rows)
    for problem in problems:
        print('DA SISTEMARE:', problem)
    print(count_table(defects, rows))
    return 1 if problems or not rows else 0


COMMANDS = {'defects': (command_defects, 1), 'check': (command_check, 2)}


def main(arguments):
    command, expected = COMMANDS.get(arguments[0] if arguments else '', (None, 0))
    if not command or len(arguments) - 1 != expected:
        print(__doc__)
        return 2
    return command(*arguments[1:])


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
