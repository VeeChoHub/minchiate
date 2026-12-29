#!/usr/bin/env python3
"""Dice quali percorsi possono partire adesso senza che due agenti si disturbino.

uso: python3 lanes.py ready <esito.md> <documento.md> [--in-corso 2.1,5.4] [--tra 2.1,3.4] [--massimo 4] [--corsie <file.md>]
         i percorsi da avviare adesso, con il primo numero di difetto di ognuno. «--tra» sceglie solo tra quelli
         indicati, anche se hanno già un esito: serve al ritest
     python3 lanes.py check <documento.md> [--massimo 4] [--corsie <file.md>]
         controlla le righe «Corsia» e dice in quanti turni si fa il documento e che cosa lo rallenta

La riga «Corsia» di un percorso, spiegata in ../test-e2e/references/modello-piano.md:
    **Corsia:** cambia Cliente 2, Anna; usa notifiche di pagamento; dopo 2.1, Parte 3; attesa 45 min
Se il documento non le ha, stanno in un file a parte (--corsie), una per riga: «2.1: cambia Cliente 2; usa …».
Un percorso senza riga gira da solo. Esce con 1 se c'è qualcosa da sistemare.
"""
import argparse
import re
import sys
from collections import Counter
from dataclasses import dataclass

sys.dont_write_bytecode = True  # niente __pycache__ nella cartella del plugin

from build_report import all_paths, parse_outcome
from outcome import path_sections, planned_paths, provisional_defect, read

LANE_LINE = re.compile(r'^\*\*Corsia:\*\*(.*)$', re.M)
SIDE_FILE_LINE = re.compile(r'^(?:- )?(\d+\.\d+):(.*)$', re.M)
CLAUSE = re.compile(r'(cambia|usa|dopo|attesa)\s+(.+)', re.I | re.S)
EVERYTHING, NOTHING = 'tutto', 'niente'
# Provati fino a quattro agenti insieme senza che il browser rallentasse; di più non è mai stato misurato.
DEFAULT_LIMIT = 4


@dataclass(frozen=True)
class Lane:
    path: str
    changes: frozenset = frozenset()
    uses: frozenset = frozenset()
    after: frozenset = frozenset()
    wait_minutes: int = 0


# --- lettura delle righe «Corsia» --------------------------------------------------

def names(text):
    found = (re.sub(r'\s+', ' ', name).strip(' .').casefold() for name in text.split(','))
    return frozenset(name for name in found if name and name != NOTHING)


def previous_paths(text, path_id, planned):
    """«2.1, Parte 3» diventa l'elenco dei percorsi da aspettare; l'altro valore è quello che non esiste."""
    after, unknown = set(), []
    for name in names(text):
        part = re.fullmatch(r'parte (\d+)', name)
        found = {p for p in planned if p.split('.')[0] == part.group(1)} if part else {name} & set(planned)
        after |= found
        unknown += [] if found else [name]
    return frozenset(after - {path_id}), unknown


def parse_lane(path_id, text, planned):
    fields, problems = {}, []
    for clause in filter(str.strip, text.split(';')):
        match = CLAUSE.fullmatch(clause.strip())
        if not match:
            problems.append(f'percorso {path_id}: «{clause.strip()}» non comincia con cambia, usa, dopo o attesa')
            continue
        key, value = match.group(1).lower(), match.group(2)
        if key == 'dopo':
            fields['after'], unknown = previous_paths(value, path_id, planned)
            problems += [f'percorso {path_id}: «dopo {name}» non è nel documento' for name in unknown]
        elif key == 'attesa':
            minutes = re.match(r'\d+', value)
            fields['wait_minutes'] = int(minutes.group(0)) if minutes else 0
            problems += [] if minutes else [f'percorso {path_id}: l\'attesa si scrive in minuti']
        else:
            fields['changes' if key == 'cambia' else 'uses'] = names(value)
    if 'changes' not in fields:
        problems.append(f'percorso {path_id}: manca «cambia» (se non cambia niente: «cambia niente»)')
    return Lane(path_id, **fields), problems


def read_lanes(plan, side_file_text=''):
    planned = planned_paths(plan)
    sections, beside = path_sections(plan), dict(SIDE_FILE_LINE.findall(side_file_text))
    lanes, undeclared = {}, []
    problems = [f'percorso {i}: è nel file delle corsie ma non nel documento' for i in beside if i not in planned]
    for path_id in planned:
        inside = LANE_LINE.search(sections[path_id])
        text = beside.get(path_id) or (inside.group(1) if inside else '')
        if text.strip():
            lanes[path_id], found = parse_lane(path_id, text, planned)
            problems += found
        else:
            lanes[path_id] = Lane(path_id, changes=frozenset({EVERYTHING}))
            undeclared.append(path_id)
    return lanes, undeclared, problems


# --- scelta dei percorsi -------------------------------------------------------------

def contended(one, other):
    """Quello che impedisce a due percorsi di girare insieme: uno lo cambia e l'altro lo cambia o lo usa."""
    if EVERYTHING in one.changes | other.changes:
        return {EVERYTHING}
    return one.changes & (other.changes | other.uses) | other.changes & one.uses


def chain_lengths(lanes):
    """Quanti percorsi uno dopo l'altro aspettano questo: le catene lunghe si cominciano per prime."""
    lengths = {}

    def length(path_id, seen):
        if path_id in seen:  # si aspettano a vicenda: lo segnala check
            return 0
        if path_id not in lengths:
            followers = [lane.path for lane in lanes.values() if path_id in lane.after]
            lengths[path_id] = max((1 + length(f, seen | {path_id}) for f in followers), default=0)
        return lengths[path_id]

    return {path_id: length(path_id, frozenset()) for path_id in lanes}


def startable(lanes, left, running, limit):
    """I percorsi da avviare adesso, prima quelli che tengono ferma più a lungo una corsia o una catena."""
    chains, unfinished = chain_lengths(lanes), set(left) | set(running)
    chosen = []
    for path_id in sorted(left, key=lambda p: (-lanes[p].wait_minutes, -chains[p])):  # a parità, l'ordine del documento
        if len(running) + len(chosen) >= limit:
            break
        lane = lanes[path_id]
        if not lane.after & unfinished and not any(contended(lane, lanes[p]) for p in [*running, *chosen]):
            chosen.append(path_id)
    return chosen


def rounds(lanes, limit):
    """In quanti turni si fa il documento, se ogni percorso dura uguale; l'altro valore è quello che non parte mai."""
    left, count = list(lanes), 0
    while left:
        chosen = startable(lanes, left, [], limit)
        if not chosen:
            break
        left, count = [p for p in left if p not in chosen], count + 1
    return count, left


# --- comandi --------------------------------------------------------------------------

def command_ready(options):
    lanes, undeclared, problems = read_lanes(read(options.plan), read(options.lanes) if options.lanes else '')
    unknown = [p for p in options.running + options.among if p not in lanes]
    problems += [f'percorso {p}: non è nel documento' for p in unknown]
    if problems:
        return report_problems(problems)
    done = {p['id'] for p in all_paths(parse_outcome(read(options.outcome))) if p['outcome']}
    wanted = options.among or [p for p in lanes if p not in done]
    left = [p for p in wanted if p not in options.running]
    chosen = startable(lanes, left, options.running, options.limit)
    print('in corso: ' + (', '.join(options.running) or 'nessuno'))
    print('avvia ora: ' + ('' if chosen else 'nessuno'))
    for path_id in chosen:
        lane = lanes[path_id]
        notes = [f'primo difetto {provisional_defect(path_id)}']
        notes += [f'attesa {lane.wait_minutes} min'] if lane.wait_minutes else []
        notes += ['da solo'] if EVERYTHING in lane.changes else []
        print(f'- {path_id} · ' + ' · '.join(notes))
    print(f'aspettano: {len(left) - len(chosen)}')
    alone = [p for p in left if p in undeclared]
    if alone:
        print(f'senza riga «Corsia», girano da soli: {", ".join(alone)}')
    if left and not chosen and not options.running:
        return report_problems([f'percorso {p}: aspetta {", ".join(sorted(lanes[p].after & set(left)))}' for p in left])
    return 0


def command_check(options):
    lanes, undeclared, problems = read_lanes(read(options.plan), read(options.lanes) if options.lanes else '')
    problems += [f'percorso {p}: manca la riga «Corsia»' for p in undeclared]
    count, stuck = rounds(lanes, options.limit)
    problems += [f'percorso {p}: non parte mai, i «dopo» si rincorrono' for p in stuck]
    print(f'{len(lanes)} percorsi in {count} turni con {options.limit} corsie; al minimo {-(-len(lanes) // options.limit)}')
    changed = Counter(name for lane in lanes.values() for name in lane.changes)
    print('cambiati da più percorsi: ' + (', '.join(f'{name} ({times})' for name, times in changed.most_common(5) if times > 1) or 'niente'))
    return report_problems(problems) if problems else 0


def report_problems(problems):
    for problem in problems:
        print('DA SISTEMARE:', problem)
    return 1


def path_ids(text):
    return re.findall(r'\d+\.\d+', text)


def main(arguments):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)
    ready, check = commands.add_parser('ready'), commands.add_parser('check')
    ready.add_argument('outcome')
    for command, handler in ((ready, command_ready), (check, command_check)):
        command.add_argument('plan')
        command.add_argument('--corsie', dest='lanes')
        command.add_argument('--massimo', dest='limit', type=int, default=DEFAULT_LIMIT)
        command.set_defaults(handler=handler)
    ready.add_argument('--in-corso', dest='running', type=path_ids, default=[])
    ready.add_argument('--tra', dest='among', type=path_ids, default=[])
    options = parser.parse_args(arguments)
    return options.handler(options)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
