#!/usr/bin/env python3
"""Tiene il file degli esiti un percorso alla volta, senza che nessuno debba leggerlo per intero.

uso: python3 outcome.py next  <esito.md> <documento.md>
         percorsi ancora senza esito, primo difetto libero, conteggi
     python3 outcome.py path  <documento.md> <percorso>
         il testo di un percorso, con le note e la preparazione della sua Parte
     python3 outcome.py add   <esito.md> <documento.md> <file del percorso.md> <schermate>
         controlla il file scritto da chi ha eseguito il percorso e lo unisce agli esiti; i difetti con un
         numero provvisorio (li dà lanes.py) prendono i primi liberi, nel file, negli esiti e nelle schermate
     python3 outcome.py state <esito.md> <D-NN> <aperto|corretto|con riserva|accettato>
         aggiorna lo stato di un difetto

Il formato è in references/formato-esito.md. Esce con 1 se c'è qualcosa da sistemare, e in quel caso non scrive niente.
"""
import os
import re
import sys
import tempfile
from collections import Counter
from itertools import count
from pathlib import Path

sys.dont_write_bytecode = True  # niente __pycache__ nella cartella del plugin

from build_report import (DEFECT_STATES, OUTCOME_PLURALS, OUTCOMES, PATH_HEADING, SEVERITIES, SHOT_CODE, Shots, all_paths,
                          natural_key, parse_outcome, split_cells)

PATH_ID = re.compile(r'^\d+\.\d+$')
DEFECT_ROW = re.compile(r'^\| *(D-\d+) *\|.*\|$', re.M)
DEFECT_CODE = re.compile(r'\bD-(\d+)')
FIRST_PROVISIONAL_DEFECT = 10_000
PLAN_STEP = re.compile(r'^- \[[ xX]\] (\d+)\. ', re.M)
FREE_TRIAL = re.compile(r'^Libera\b', re.I)
FREE_TRIALS_PER_PATH = 3
STEP_RANGE = re.compile(r'(\d+)(?:\s*[-–]\s*(\d+))?')
DEFECTS_HEADER = ('## Difetti\n\n| D | Gravità | Percorso | Cosa si vede | Cosa doveva succedere | Stato | Schermata |\n'
                  '|---|---|---|---|---|---|---|\n')
# Sezioni in fondo al file degli esiti, nell'ordine in cui compaiono.
CLOSING_SECTIONS = ['Difetti', 'Osservazioni', 'Dati di prova creati', 'Ritest']


def read(path):
    return Path(path).read_text(encoding='utf-8')


def write_atomically(path, text):
    """Il file degli esiti è l'unica memoria del collaudo: o si scrive tutto, o resta quello di prima."""
    handle, temporary = tempfile.mkstemp(dir=Path(path).resolve().parent, suffix='.tmp')
    with os.fdopen(handle, 'w', encoding='utf-8') as file:
        file.write(text)
    os.replace(temporary, path)


def split_sections(text, marks):
    head, *sections = re.split(rf'\n(?={marks} )', '\n' + text)
    return head.lstrip('\n'), sections


def planned_paths(plan):
    return [i for i, _ in PATH_HEADING.findall(plan) if not i.startswith('0.')]


def heading(section):
    return section.split('\n')[0].lstrip('# ').strip()


# --- lettura del documento dei test ----------------------------------------------

def path_sections(plan):
    """Il testo di ogni percorso, dal suo titolo a quello dopo."""
    _, chapters = split_sections(plan, '##')
    sections = (s for chapter in chapters for s in split_sections(chapter, '###')[1])
    return {match.group(1): s for s in sections if (match := PATH_HEADING.match(s))}


def path_text(plan, path_id):
    """Il percorso, l'introduzione della sua Parte e la parte dell'Appendice A che la prepara."""
    part = path_id.split('.')[0]
    _, chapters = split_sections(plan, '##')
    found = []
    for chapter in chapters:
        intro, subsections = split_sections(chapter, '###')
        if re.match(rf'## {part}\. ', chapter):
            wanted = [s for s in subsections if s.startswith(f'### {path_id} · ')]
            found += [intro.strip(), *wanted] if wanted else []
        elif chapter.startswith('## Appendice A'):
            found += [s for s in subsections if re.search(rf'\bParte {part}\b', s.split('\n')[0])]
    return '\n\n'.join(s.strip() for s in found)


# --- controllo e unione del file di un percorso ------------------------------------

def covered_steps(body):
    steps = set()
    for line in body.split('\n'):
        if line.startswith('|') and re.match(r'\d', split_cells(line)[0]):
            # solo i numeri in testa alla cella: «1-2, 4 Apri il file del 05/11» vale 1, 2 e 4
            leading = re.match(r'[\d\s,–-]+', split_cells(line)[0]).group(0)
            for first, last in STEP_RANGE.findall(leading):
                steps.update(range(int(first), int(last or first) + 1))
    return steps


def step_rows(body):
    """Le righe della tabella dei passi: testo del passo, esito, riga intera."""
    rows = []
    for line in body.split('\n'):
        cells = split_cells(line) if line.startswith('|') else []
        outcome = OUTCOMES.get(cells[1][:1]) if len(cells) > 1 else None
        if outcome:
            rows.append((cells[0], outcome, line))
    return rows


def judgement_problems(path):
    """Un passo con un difetto non è ✅, e l'esito del percorso è il peggiore dei suoi passi."""
    name, rows = f"percorso {path['id']}", step_rows(path['body'])
    problems = [f'{name}, «{step[:40]}»: è ✅ ma cita {", ".join(sorted(set(re.findall(r"D-[0-9]+", line))))}: '
                'se il difetto riguarda questo passo è ❌, altrimenti spostalo nel passo giusto'
                for step, outcome, line in rows if outcome == 'ok' and re.search(r'\bD-\d+', line)]
    outcomes = {outcome for _, outcome, _ in rows}
    expected = 'ko' if 'ko' in outcomes else 'warn' if outcomes & {'warn', 'skip'} else 'ok'
    if rows and path['outcome'] != expected:
        symbol = next(s for s, outcome in OUTCOMES.items() if outcome == expected)
        problems.append(f'{name}: dai suoi passi l\'esito è {symbol}, non quello scritto')
    free_trials = sum(bool(FREE_TRIAL.match(step)) for step, _, _ in rows)
    if free_trials < FREE_TRIALS_PER_PATH:
        problems.append(f'{name}: prove libere {free_trials} su {FREE_TRIALS_PER_PATH} (righe «Libera: …»)')
    return problems


def find_problems(piece, plan, shots, known_defects):
    problems = []
    planned = planned_paths(plan)
    for path in all_paths(piece):
        name = f"percorso {path['id']}"
        if path['id'] not in planned:
            problems.append(f'{name}: non è nel documento')
        if path['outcome'] is None:
            problems.append(f"{name}: manca la riga «**Esito {path['id']}:** <simbolo>»")
        elif path['outcome'] != 'skip':
            missing = {int(n) for n in PLAN_STEP.findall(path_text(plan, path['id']))} - covered_steps(path['body'])
            if missing:
                problems.append(f'{name}: passi senza esito: {", ".join(map(str, sorted(missing)))}')
            if not shots.of_path(path['id']):
                problems.append(f'{name}: nessuna schermata')
            problems += judgement_problems(path)
        if path['outcome'] == 'ko' and not any(path['id'] in d['paths'] for d in piece['defects'] + known_defects):
            problems.append(f'{name}: non superato, ma nessun difetto lo cita')
    for defect in piece['defects']:
        if defect['severity'] not in SEVERITIES or defect['state'] not in DEFECT_STATES:
            problems.append(f"{defect['id']}: gravità o stato non previsti")
    bodies = [p['body'] for p in all_paths(piece)] + [r['body'] for r in piece['retests']] + [d['shots'] for d in piece['defects']]
    for code in sorted(set(re.findall(r'`([^`\n]+)`', '\n'.join(bodies)))):
        if SHOT_CODE.match(code) and not shots.find(code):
            problems.append(f'schermata {code} citata ma non trovata')
    return problems


# --- numeri dei difetti ----------------------------------------------------------------

def provisional_defect(path_id):
    """Il primo numero di difetto di un percorso (2.1 -> D-20101): due agenti insieme non usano mai lo stesso."""
    part, number = map(int, path_id.split('.'))
    return f'D-{part * FIRST_PROVISIONAL_DEFECT + number * 100 + 1}'


def first_free_defect(outcome):
    numbers = map(int, DEFECT_CODE.findall(outcome))
    return max((n for n in numbers if n < FIRST_PROVISIONAL_DEFECT), default=0) + 1


def final_defects(defects, outcome):
    """Solo i difetti in tabella: nel testo un codice dell'app può somigliare a un numero provvisorio."""
    codes = filter(None, (DEFECT_CODE.fullmatch(defect['id']) for defect in defects))
    provisional = sorted(n for n in (int(code.group(1)) for code in codes) if n >= FIRST_PROVISIONAL_DEFECT)
    return {f'D-{old}': f'D-{new:02d}' for old, new in zip(provisional, count(first_free_defect(outcome)))}


def renumber(text, numbering):
    return DEFECT_CODE.sub(lambda match: numbering.get(match.group(0), match.group(0)), text)


def renamed_shots(shots, numbering):
    """Le schermate dei difetti che cambiano numero: file di oggi e nome nuovo."""
    renamed = [(file, file.with_name(renumber(file.name, numbering))) for file in shots.files if file.name.startswith('D-')]
    return [(file, target) for file, target in renamed if file != target]


# --- unione ------------------------------------------------------------------------------

def merge_path(sections, plan, path_id, text):
    """Mette il percorso nella sua Parte, in ordine; se c'era già lo sostituisce."""
    part = path_id.split('.')[0]
    title = re.search(rf'^## {part}\. (.+)$', plan, re.M)
    index = next((i for i, s in enumerate(sections) if re.match(rf'## Parte {part}\b', s)), None)
    if index is None:
        sections.append(f'## Parte {part} · {title.group(1) if title else ""}\n')
        index = len(sections) - 1
    intro, paths = split_sections(sections[index], '###')
    paths = [p for p in paths if not p.startswith(f'### {path_id} · ')] + [text.strip() + '\n']
    paths.sort(key=lambda p: natural_key(heading(p).split(' ')[0]))
    sections[index] = '\n'.join([intro.rstrip() + '\n', *(p.strip() + '\n' for p in paths)])


def merge_rows(sections, name, new_section):
    """Aggiunge righe ed elenchi a una sezione in fondo; una riga con lo stesso difetto sostituisce quella vecchia."""
    index = next((i for i, s in enumerate(sections) if heading(s) == name), None)
    if index is None:
        sections.append(DEFECTS_HEADER if name == 'Difetti' else f'## {name}\n')
        index = len(sections) - 1
    current = sections[index].rstrip('\n')
    lines = new_section.strip().split('\n')[1:]
    if any(line.startswith('|') for line in current.split('\n')):  # l'intestazione della tabella c'è già
        lines = [l for l in lines if not re.match(r'\| *(D \||-)', l)]
    for line in lines:
        row = DEFECT_ROW.match(line)
        old = re.search(rf'^\| *{row.group(1)} *\|.*$', current, re.M) if row and name == 'Difetti' else None
        current = current[:old.start()] + line + current[old.end():] if old else current + ('\n' + line if line.strip() else '')
    sections[index] = current + '\n'


def section_order(section):
    name = heading(section)
    part = re.match(r'Parte (\d+)', name)
    if part:
        return (0, int(part.group(1)))
    closing = next((i for i, prefix in enumerate(CLOSING_SECTIONS) if name.startswith(prefix)), len(CLOSING_SECTIONS))
    return (1, closing)


def merge(outcome, plan, piece_text):
    head, sections = split_sections(outcome, '##')
    intro, pieces = split_sections(piece_text, '##')
    for path in split_sections(intro, '###')[1]:
        merge_path(sections, plan, heading(path).split(' ')[0], path)
    for piece in pieces:
        merge_rows(sections, heading(piece), piece)
    sections.sort(key=section_order)
    return '\n'.join([head.rstrip() + '\n', *(s.strip() + '\n' for s in sections)])


# --- comandi --------------------------------------------------------------------------

def command_next(outcome_file, plan_file):
    outcome, plan = read(outcome_file), read(plan_file)
    report = parse_outcome(outcome)
    done = {p['id']: p['outcome'] for p in all_paths(report) if p['outcome']}
    left = [i for i in planned_paths(plan) if i not in done]
    counts = Counter(done.values())
    print(f'fatti {len(done)} su {len(done) + len(left)}: ' + ', '.join(f'{counts[k]} {label}' for k, label in OUTCOME_PLURALS.items()))
    print('mancano: ' + (', '.join(left) or 'nessuno'))
    print(f'primo difetto libero: D-{first_free_defect(outcome):02d}')
    still_open = [f"{d['id']} ({d['severity']}, {', '.join(d['paths'])})" for d in report['defects'] if d['state'] == 'aperto']
    print('difetti aperti: ' + (', '.join(still_open) or 'nessuno'))
    return 0


def command_path(plan_file, path_id):
    text = path_text(read(plan_file), path_id)
    print(text or f'il percorso {path_id} non è nel documento')
    return 0 if text else 1


def command_add(outcome_file, plan_file, piece_file, shots_folder):
    outcome, plan, piece_text = read(outcome_file), read(plan_file), read(piece_file)
    # il file di un percorso non ha la Parte: per leggerlo con le stesse regole gliene si mette una davanti
    piece = parse_outcome('# percorso\n\n## Parte 0\n\n' + piece_text)
    if not all_paths(piece) and not piece['retests']:
        print('DA SISTEMARE: nel file non c\'è né un percorso «### N.M · titolo» né una sezione «## Ritest · data»')
        return 1
    shots, numbering = Shots(shots_folder), final_defects(piece['defects'], outcome)
    problems = find_problems(piece, plan, shots, parse_outcome(outcome)['defects'])
    renamed = renamed_shots(shots, numbering)
    problems += [f'schermata {target.name}: esiste già, è di un altro difetto' for _, target in renamed if target.exists()]
    for problem in problems:
        print('DA SISTEMARE:', problem)
    if problems:
        return 1
    # Gli esiti per ultimi: se ci si ferma a metà non citano schermate che non ci sono.
    for file, target in renamed:
        file.rename(target)
    if numbering:
        piece_text = renumber(piece_text, numbering)
        write_atomically(piece_file, piece_text)
    write_atomically(outcome_file, merge(outcome, plan, piece_text))
    print('aggiunto: ' + (', '.join(p['id'] for p in all_paths(piece)) or 'ritest'))
    if numbering:
        print('difetti: ' + ', '.join(f'{old} ora è {new}' for old, new in numbering.items()))
    return command_next(outcome_file, plan_file)


def command_state(outcome_file, defect_id, state):
    outcome = read(outcome_file)
    if state not in DEFECT_STATES:
        print(f'stato «{state}» non previsto: {", ".join(DEFECT_STATES)}')
        return 1
    section = re.search(r'^## Difetti\n.*?(?=^## |\Z)', outcome, re.M | re.S)
    row = re.search(rf'^\| *{re.escape(defect_id)} *\|.*\|$', section.group(0), re.M) if section else None
    if not row:
        print(f'{defect_id} non è nella tabella dei difetti')
        return 1
    header = split_cells(re.search(r'^\| *D *\|.*$', section.group(0), re.M).group(0))
    cells = split_cells(row.group(0))
    cells[header.index('Stato')] = state
    start = section.start() + row.start()
    write_atomically(outcome_file, outcome[:start] + '| ' + ' | '.join(cells) + ' |' + outcome[start + len(row.group(0)):])
    print(f'{defect_id}: {state}')
    return 0


COMMANDS = {'next': (command_next, 2), 'path': (command_path, 2), 'add': (command_add, 4), 'state': (command_state, 3)}


def main(arguments):
    command, expected = COMMANDS.get(arguments[0] if arguments else '', (None, 0))
    if not command or len(arguments) - 1 != expected:
        print(__doc__)
        return 2
    if arguments[0] == 'path' and not PATH_ID.match(arguments[2]):
        print('il percorso si scrive come nel documento, ad esempio 2.1')
        return 2
    return command(*arguments[1:])


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
