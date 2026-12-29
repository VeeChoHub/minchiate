#!/usr/bin/env python3
"""Genera la pagina del collaudo dal file degli esiti e dalla cartella delle schermate.

uso: python3 build_report.py <esito.md> <cartella schermate> <cartella di uscita> [--piano <documento.md>]

Scrive index.html, le schermate raggruppate per percorso in b/*.json e publish.json,
con i file da pubblicare divisi in gruppi. Il formato è in references/formato-esito.md.
Esce con 1 se esiti, difetti e schermate non tornano: la pagina viene scritta lo stesso.
"""
import argparse
import base64
import html
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / 'assets' / 'report.html'
IMAGE_SUFFIXES = {'.jpg', '.jpeg', '.png'}
MAX_IMAGE_SIDE = 1600
# Limiti di una pubblicazione: 256 file e 64 MB, tenuti un po' più bassi.
MAX_FILES_PER_PUBLISH = 250
MAX_BYTES_PER_PUBLISH = 60_000_000

OUTCOMES = {'✅': 'ok', '⚠': 'warn', '❌': 'ko', '⏸': 'skip'}
OUTCOME_LABELS = {'ok': 'superato', 'warn': 'con riserva', 'ko': 'non superato', 'skip': 'non fatto'}
OUTCOME_PLURALS = {'ok': 'superati', 'warn': 'con riserva', 'ko': 'non superati', 'skip': 'non fatti'}
SEVERITIES = ['bloccante', 'alto', 'medio', 'basso']
# stato del difetto -> classe di colore nella pagina
DEFECT_STATES = {'aperto': 'ko', 'corretto': 'ok', 'con riserva': 'warn', 'accettato': 'skip'}

PATH_HEADING = re.compile(r'^### (\d+\.\d+) · (.+)$', re.M)
SHOT_CODE = re.compile(r'^(\d+\.\d+-\d+[a-z]?|D-\d+[a-z]?|R-D\d+[a-z]?)(-.+)?$')


def natural_key(text):
    return [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', text)]


# --- lettura del file degli esiti -------------------------------------------

def table_rows(text):
    """Righe della prima tabella come dizionari, con le intestazioni come chiavi."""
    lines = [line for line in text.split('\n') if line.startswith('|')]
    if len(lines) < 2:
        return []
    header = split_cells(lines[0])
    return [dict(zip(header, split_cells(line))) for line in lines[2:]]


def split_cells(line):
    return [cell.strip() for cell in line.strip().strip('|').split('|')]


def parse_outcome(markdown):
    head, *chunks = re.split(r'\n(?=## )', markdown.replace('\ufe0f', ''))
    title = head.split('\n')[0].lstrip('# ').strip()
    report = {'title': title, 'intro': head.partition('\n')[2], 'parts': [], 'retests': [], 'notes': [], 'defects': []}
    for chunk in chunks:
        heading, _, body = chunk.partition('\n')
        section = {'heading': heading[3:].strip(), 'body': body}
        part = re.match(r'Parte (\d+)', section['heading'])
        if part:
            report['parts'].append(parse_part(part.group(1), section))
        elif section['heading'].startswith('Difetti'):
            report['defects'] = [parse_defect(row) for row in table_rows(body)]
        elif section['heading'].startswith('Ritest'):
            report['retests'].append(section)
        else:
            report['notes'].append(section)
    report['parts'].sort(key=lambda p: int(p['number']))
    return report


def parse_part(number, section):
    intro, *subsections = re.split(r'\n(?=### )', '\n' + section['body'])
    paths = []
    for text in subsections:
        heading, _, body = text.partition('\n')
        match = PATH_HEADING.match(heading)
        if not match:  # una preparazione o una nota: resta nell'introduzione della Parte
            intro += '\n' + text
            continue
        path_id = match.group(1)
        verdict = re.search(rf'^\*\*Esito {re.escape(path_id)}:\*\*\s*(\S)', body, re.M)
        paths.append({
            'id': path_id, 'title': match.group(2), 'body': body,
            'outcome': OUTCOMES.get(verdict.group(1)) if verdict else None,
        })
    return {'number': number, 'heading': section['heading'], 'intro': intro,
            'paths': sorted(paths, key=lambda p: natural_key(p['id']))}


def parse_defect(row):
    return {'id': row.get('D', ''), 'severity': row.get('Gravità', '').lower(),
            'paths': re.findall(r'\d+\.\d+', row.get('Percorso', '')),
            'seen': row.get('Cosa si vede', ''), 'expected': row.get('Cosa doveva succedere', ''),
            'state': row.get('Stato', '').lower(), 'shots': row.get('Schermata', '')}


def all_paths(report):
    return [path for part in report['parts'] for path in part['paths']]


def outcome_today(path, defects):
    """Esito dopo i ritest: un percorso fallito torna superato quando tutti i suoi difetti sono chiusi."""
    linked = [d['state'] for d in defects if path['id'] in d['paths']]
    if path['outcome'] != 'ko' or not linked or 'aperto' in linked:
        return path['outcome']
    return 'warn' if 'con riserva' in linked or re.search('[⚠⏸]', path['body']) else 'ok'


# --- schermate ----------------------------------------------------------------

class Shots:
    """Le schermate della cartella, trovate per codice («2.1-02») e raggruppate per percorso."""

    def __init__(self, folder):
        files = (f for f in Path(folder).iterdir() if f.suffix.lower() in IMAGE_SUFFIXES)
        self.files = sorted(files, key=lambda f: natural_key(f.name))
        self.by_code, self.duplicates, self.unnamed = {}, [], []
        for file in self.files:
            match = SHOT_CODE.match(file.stem)
            if not match:
                self.unnamed.append(file.name)
            elif match.group(1) in self.by_code and match.group(1)[0].isdigit():
                self.duplicates.append(match.group(1))
            else:
                self.by_code.setdefault(match.group(1), file)

    def find(self, reference):
        exact = next((f for f in self.files if f.stem == reference), None)
        match = SHOT_CODE.match(reference)
        return exact or (self.by_code.get(match.group(1)) if match else None)

    def of_path(self, path_id):
        return [f for f in self.files if f.stem.startswith(path_id + '-')]

    def of_defects(self):
        return [f for f in self.files if f.stem.startswith('D-')]

    def of_retests(self):
        return [f for f in self.files if f.stem.startswith('R-')]


def caption(file):
    match = SHOT_CODE.match(file.stem)
    code, rest = (match.group(1), match.group(2) or '') if match else (file.stem, '')
    return code, rest.replace('-', ' ').strip()


def encode_image(file):
    """Immagine come «tipo;base64,dati». Le PNG diventano JPEG, se c'è sips (macOS)."""
    data, mime = file.read_bytes(), 'image/png' if file.suffix.lower() == '.png' else 'image/jpeg'
    if mime == 'image/png' and shutil.which('sips'):
        longest = max(struct.unpack('>II', data[16:24]))
        resize = ['-Z', str(MAX_IMAGE_SIDE)] if longest > MAX_IMAGE_SIDE else []  # sips -Z ingrandisce le più piccole
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'shot.jpg'
            subprocess.run(['sips', *resize, '-s', 'format', 'jpeg', '-s', 'formatOptions', '85',
                            str(file), '--out', str(output)], check=True, capture_output=True)
            data, mime = output.read_bytes(), 'image/jpeg'
    return f'{mime};base64,{base64.b64encode(data).decode()}'


# --- controlli ----------------------------------------------------------------

def find_problems(report, shots, plan):
    problems = []
    paths, defects = all_paths(report), report['defects']
    path_ids = [p['id'] for p in paths]
    defect_ids = {d['id'] for d in defects}
    if plan is not None:
        planned = [i for i, _ in PATH_HEADING.findall(plan) if not i.startswith('0.')]
        problems += [f'percorso {i} del documento senza esito' for i in planned if i not in path_ids]
        problems += [f'percorso {i} non è nel documento' for i in path_ids if i not in planned]
    problems += [f'percorso {i} scritto due volte' for i in sorted({i for i in path_ids if path_ids.count(i) > 1})]
    for path in paths:
        if path['outcome'] is None:
            problems.append(f"percorso {path['id']}: manca la riga «**Esito {path['id']}:** <simbolo>»")
        if path['outcome'] == 'ko' and not any(path['id'] in d['paths'] for d in defects):
            problems.append(f"percorso {path['id']} non superato, ma nessun difetto lo cita")
        if path['outcome'] == 'ok' and any(path['id'] in d['paths'] for d in defects):
            problems.append(f"percorso {path['id']} superato, ma un difetto lo cita: l'esito del primo giro è ❌")
        if path['outcome'] in ('ok', 'warn', 'ko') and not shots.of_path(path['id']):
            problems.append(f"percorso {path['id']} senza schermate")
    for defect in defects:
        if defect['state'] not in DEFECT_STATES:
            problems.append(f"{defect['id']}: stato «{defect['state']}» non previsto")
        if defect['severity'] not in SEVERITIES:
            problems.append(f"{defect['id']}: gravità «{defect['severity']}» non prevista")
        problems += [f"{defect['id']}: il percorso {i} non c'è" for i in defect['paths'] if i not in path_ids]
    text = '\n'.join([p['body'] for p in paths] + [r['body'] for r in report['retests']]
                     + [d['shots'] for d in defects])
    cited = set(re.findall(r'\bD-\d+\b', re.sub(r'`[^`]*`', '', text)))
    problems += [f'{i} citato ma non è nella tabella dei difetti' for i in sorted(cited - defect_ids)]
    references = {c for c in re.findall(r'`([^`]+)`', text) if SHOT_CODE.match(c)}
    problems += [f'schermata {c} citata ma non trovata' for c in sorted(references) if not shots.find(c)]
    problems += [f'due schermate con il codice {c}' for c in shots.duplicates]
    problems += [f'schermata con un nome fuori formato: {name}' for name in shots.unnamed]
    problems += [f'schermata di un percorso che non c\'è: {f.name}' for f in shots.files
                 if f.stem[0].isdigit() and f.name not in shots.unnamed and f.stem.split('-')[0] not in path_ids]
    return problems


# --- pagina -------------------------------------------------------------------

class Page:
    def __init__(self, report, shots):
        self.report, self.shots, self.bundles = report, shots, {}

    def inline(self, text):
        kept = []

        def keep(markup):
            kept.append(markup)
            return f'\x00{len(kept) - 1}\x00'

        def code(match):
            reference = match.group(1)
            file = self.shots.find(reference)
            if not file:
                return keep(f'<code>{html.escape(reference)}</code>')
            return keep(f'<button class="ref" data-f="{html.escape(file.name)}" title="{html.escape(caption(file)[1])}">'
                        f'{html.escape(caption(file)[0])}</button>')

        text = html.escape(re.sub(r'`([^`]+)`', code, text), quote=False)
        text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
        text = re.sub(r'\b(D-\d+)\b', r'<a class="d" href="#\1">\1</a>', text)
        return re.sub(r'\x00(\d+)\x00', lambda m: kept[int(m.group(1))], text)

    def blocks(self, text):
        """Markdown ridotto a quello che usa il formato: tabelle, elenchi, titoli e paragrafi."""
        out = []
        for block in re.split(r'\n\s*\n', text.strip()):
            for kind, lines in group_lines(block.split('\n')):
                if kind == 'table':
                    out.append(self.table(lines))
                elif kind == 'list':
                    out.append('<ul>' + ''.join(f'<li>{self.inline(l.strip()[2:])}</li>' for l in lines) + '</ul>')
                elif kind == 'heading':
                    out += [f'<h3>{self.inline(l.lstrip("# "))}</h3>' for l in lines]
                elif ' '.join(lines).strip():
                    out.append(f'<p>{self.inline(" ".join(lines))}</p>')
        return '\n'.join(out)

    def table(self, lines):
        header = split_cells(lines[0])
        head = '<thead><tr>' + ''.join(f'<th>{self.inline(c)}</th>' for c in header) + '</tr></thead>' if any(header) else ''
        body = ''.join('<tr>' + ''.join(f'<td>{self.inline(c)}</td>' for c in split_cells(l)) + '</tr>' for l in lines[2:])
        stack = ' class="stack"' if len(header) >= 3 else ''
        return f'<div class="scroll"><table{stack}>{head}<tbody>{body}</tbody></table></div>'

    def gallery(self, files, name):
        if not files:
            return ''
        bundle = re.sub(r'[^0-9a-z]+', '-', name.lower())
        self.bundles[bundle] = files
        items = ''.join(
            f'<button class="th" data-f="{html.escape(f.name)}"><img alt="{html.escape(caption(f)[1])}">'
            f'<span><b>{html.escape(caption(f)[0])}</b> {html.escape(caption(f)[1])}</span></button>' for f in files)
        count = '1 schermata' if len(files) == 1 else f'{len(files)} schermate'
        return (f'<div class="gh"><span>{count}</span><button class="gp" aria-label="Schermate precedenti">‹</button>'
                f'<button class="gn" aria-label="Schermate successive">›</button></div>'
                f'<div class="gal" tabindex="0" aria-label="Schermate" data-b="{bundle}">{items}</div>')

    def path(self, path):
        today = outcome_today(path, self.report['defects'])
        badge = badge_html(path['outcome'], OUTCOME_LABELS.get(path['outcome'], 'senza esito'))
        if today != path['outcome']:
            badge += ' ' + badge_html(today, 'corretto al ritest' if today == 'ok' else 'corretto, con riserva')
        return (f'<section class="sub" id="p{path["id"].replace(".", "-")}"><h3>{path["id"]} · {self.inline(path["title"])} {badge}</h3>'
                + self.blocks(path['body']) + self.gallery(self.shots.of_path(path['id']), path['id']) + '</section>')

    def band(self, anchor, heading, content):
        return f'<section class="part band" id="{anchor}"><div class="in"><h2>{self.inline(heading)}</h2>{content}</div></section>'

    def defects(self):
        rows = ''.join(
            f'<tr id="{html.escape(d["id"])}"><td><b>{html.escape(d["id"])}</b></td><td>{badge_html(DEFECT_STATES.get(d["state"], "ko"), d["state"])}</td>'
            f'<td>{html.escape(d["severity"])}</td><td>{self.path_links(d["paths"])}</td><td>{self.inline(d["seen"])}</td>'
            f'<td>{self.inline(d["expected"])}</td><td>{self.inline(d["shots"])}</td></tr>'
            for d in sorted(self.report['defects'], key=defect_order))
        if not rows:
            return '<p>Nessun difetto trovato.</p>'
        header = ''.join(f'<th>{c}</th>' for c in
                         ['Difetto', 'Oggi', 'Gravità', 'Percorso', 'Cosa si vede', 'Cosa doveva succedere', 'Schermata'])
        return (f'<div class="scroll"><table class="stack"><thead><tr>{header}</tr></thead><tbody>{rows}</tbody></table></div>'
                + self.gallery(self.shots.of_defects(), 'difetti'))

    def path_links(self, ids):
        return ', '.join(f'<a href="#p{i.replace(".", "-")}">{i}</a>' for i in ids)

    def summary(self):
        rows = []
        for part in self.report['parts']:
            chips = ''.join(self.chip(p) for p in part['paths'])
            name = part['heading'].partition('·')[2].strip()
            rows.append(f'<div class="row"><div class="lab">Parte {part["number"]}<small>{html.escape(name)}</small></div>'
                        f'<div class="chips">{chips}</div></div>')
        return ''.join(rows)

    def chip(self, path):
        today = outcome_today(path, self.report['defects']) or 'skip'
        return (f'<a class="chip {today}" href="#p{path["id"].replace(".", "-")}" '
                f'title="{path["id"]} {OUTCOME_LABELS[today]}">{path["id"]}</a>')

    def aside(self):
        defects = sorted(self.report['defects'], key=defect_order)
        still_open = [d for d in defects if d['state'] == 'aperto']
        listed = still_open or [d for d in defects if d['state'] in ('con riserva', 'accettato')]
        items = ''.join(f'<li><a class="d" href="#{html.escape(d["id"])}">{html.escape(d["id"])}</a> · '
                        f'{html.escape(d["severity"] if still_open else d["state"])} · {self.inline(d["seen"])}</li>' for d in listed)
        closed = sum(d['state'] in ('corretto', 'con riserva') for d in defects)
        number, state = (len(still_open), 'apert') if still_open else (closed, 'corrett')
        title = f'difett{"o" if number == 1 else "i"} {state}{"o" if number == 1 else "i"} su {len(defects)}'
        return f'<aside class="fix"><div class="big{"" if still_open else " good"}">{number}</div><h2>{title}</h2><ol>{items}</ol></aside>'

    def render(self):
        report, paths = self.report, all_paths(self.report)
        today = [outcome_today(p, report['defects']) or 'skip' for p in paths]
        first = [p['outcome'] or 'skip' for p in paths]
        still_open = sum(d['state'] == 'aperto' for d in report['defects'])
        subject, _, when = report['title'].partition(' · ')
        subject = re.sub(r'^Esito collaudo', 'Collaudo', subject)
        verdict = ('nessun difetto trovato' if not report['defects'] else 'nessun difetto aperto' if not still_open
                   else '1 difetto aperto' if still_open == 1 else f'{still_open} difetti aperti')
        legend = ' '.join(f'<span class="chip {k} key">{today.count(k)}</span> {label}' for k, label in OUTCOME_PLURALS.items())
        if today != first:
            legend += '<small>Al primo giro: ' + ', '.join(
                f'{first.count(k)} {label}' for k, label in OUTCOME_PLURALS.items()) + '.</small>'
        body = ''.join(self.band(f'parte-{p["number"]}', p['heading'],
                                 self.blocks(p['intro']) + ''.join(self.path(x) for x in p['paths'])) for p in report['parts'])
        nav = ''.join(f'<a href="#parte-{p["number"]}">Parte {p["number"]}</a>' for p in report['parts'])
        for index, retest in enumerate(report['retests'], 1):
            # le schermate dei ritest stanno tutte sotto l'ultimo: il nome dice il difetto, non il giro
            shots = self.gallery(self.shots.of_retests(), 'ritest') if index == len(report['retests']) else ''
            body += self.band(f'ritest-{index}', retest['heading'], self.blocks(retest['body']) + shots)
            nav += f'<a href="#ritest-{index}">{html.escape(retest["heading"])}</a>'
        body += self.band('difetti', 'Difetti', self.defects())
        notes = ''.join(f'<h3>{self.inline(n["heading"])}</h3>{self.blocks(n["body"])}' for n in report['notes'])
        body += self.band('come', 'Come è stato fatto', self.blocks(report['intro']) + notes)
        values = {
            'title': html.escape(subject), 'heading': html.escape(f'{subject}: {verdict}'),
            'lede': html.escape(f'{when[:1].upper()}{when[1:]}{". " if when else ""}{len(paths)} percorsi e {len(self.shots.files)} schermate, percorso per percorso.'),
            'legend': legend, 'summary': self.summary(), 'aside': self.aside(),
            'nav': nav + '<a href="#difetti">Difetti</a><a href="#come">Come è stato fatto</a>', 'body': body,
        }
        return re.sub(r'\{\{(\w+)\}\}', lambda m: values[m.group(1)], TEMPLATE.read_text(encoding='utf-8'))


def group_lines(lines):
    groups = []
    for line in lines:
        kind = ('table' if line.startswith('|') else 'list' if line.lstrip().startswith('- ')
                else 'heading' if line.startswith('#') else 'text')
        if groups and groups[-1][0] == kind:
            groups[-1][1].append(line)
        else:
            groups.append((kind, [line]))
    return groups


def badge_html(kind, label):
    return f'<span class="st {kind or "ko"}">{html.escape(label)}</span>'


def defect_order(defect):
    severity = SEVERITIES.index(defect['severity']) if defect['severity'] in SEVERITIES else len(SEVERITIES)
    return (defect['state'] != 'aperto', severity, natural_key(defect['id']))


# --- scrittura ------------------------------------------------------------------

def write_bundles(bundles, folder):
    """Un file per percorso invece di uno per schermata: un artefatto tiene al massimo 512 file."""
    folder.mkdir(parents=True, exist_ok=True)
    changed = []
    for name, files in bundles.items():
        target = folder / f'{name}.json'
        content = json.dumps({f.name: encode_image(f) for f in files}, separators=(',', ':'))
        if not target.exists() or target.read_text(encoding='utf-8') != content:
            target.write_text(content, encoding='utf-8')
            changed.append(f'b/{target.name}')
    return changed


def publish_groups(out):
    groups, size = [[]], 0
    for file in [out / 'index.html', *sorted((out / 'b').glob('*.json'))]:
        file_size = file.stat().st_size
        if len(groups[-1]) >= MAX_FILES_PER_PUBLISH or (groups[-1] and size + file_size > MAX_BYTES_PER_PUBLISH):
            groups.append([])
            size = 0
        groups[-1].append({'as': str(file.relative_to(out)), 'path': str(file.resolve())})
        size += file_size
    return groups


def main():
    parser = argparse.ArgumentParser(description='Genera la pagina del collaudo.')
    parser.add_argument('outcome', metavar='esito', type=Path)
    parser.add_argument('shots', metavar='schermate', type=Path)
    parser.add_argument('output', metavar='uscita', type=Path)
    parser.add_argument('--piano', dest='plan', type=Path)
    args = parser.parse_args()
    report = parse_outcome(args.outcome.read_text(encoding='utf-8'))
    shots = Shots(args.shots)
    problems = find_problems(report, shots, args.plan.read_text(encoding='utf-8') if args.plan else None)
    page = Page(report, shots)
    markup = page.render()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'index.html').write_text(markup, encoding='utf-8')
    changed = write_bundles(page.bundles, args.output / 'b')
    groups = publish_groups(args.output)
    (args.output / 'publish.json').write_text(json.dumps(groups, indent=1), encoding='utf-8')
    print(f'{len(all_paths(report))} percorsi, {len(shots.files)} schermate, {len(report["defects"])} difetti; '
          f'{sum(map(len, groups))} file da pubblicare in {len(groups)} gruppi (publish.json)')
    print('cambiati rispetto alla generazione di prima: index.html' + ''.join(f', {name}' for name in changed))
    for problem in problems:
        print('DA SISTEMARE:', problem)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
