#!/usr/bin/env python3
"""Puts a recipe into a project, so that nobody has to read its code and type it again.
    apply.py --list                   the recipes
    apply.py --guide                  what to read before rebuilding a part (no code)
    apply.py --show "Own dock"        what a recipe does and what to know about it; writes nothing
    apply.py "Dock from nothing" DIR  writes its files into the project DIR and prints its notes"""
import ast
import json
import re
import sys
import tomllib
from pathlib import Path

REFERENCES = Path(__file__).resolve().parents[1] / 'references'
BLOCK = re.compile(r'^```\w+\n(?:// |# |/\* )([\w./-]+)(?: \*/)?\n(.*?)^```$\n?', re.M | re.S)
MARK = '// Written by apply.py: one line for each part.'
# Two recipes for the same part of the desktop.
RIVALS = [('Own dock', 'Dock from nothing'), ('Quick settings', 'Control centre')]


def sections():
    for name in ('recipes.md', 'rebuild.md'):
        for part in re.split(r'^## ', (REFERENCES / name).read_text(), flags=re.M)[1:]:
            title, _, body = part.partition('\n')
            yield name, title, body


RECIPES = {title: body for _, title, body in sections() if BLOCK.search(body)}


def notes(title):
    return re.sub(r'\n{3,}', '\n\n', BLOCK.sub('', RECIPES[title])).strip()


def slug(title):
    return re.sub(r'\W+', '-', title.lower()).strip('-')


def generated(lines):
    names = ', '.join(re.match(r'import \{enable as (\w+)\}', line)[1] for line in lines)
    return '\n'.join([MARK, *lines, '', 'export function enable() {', f'    for (const [name, part] of Object.entries({{{names}}})) {{',
                      '        try {', '            part();', '        } catch (e) {', '            logError(e, name);',
                      '        }', '    }', '}', ''])


def index(project, name):
    """Each recipe has its own enable(): they become parts, so that two recipes do not overwrite each other."""
    file = project / 'shell/js/index.js'
    old = file.read_text() if file.exists() else ''
    line = f"import {{enable as {name.replace('-', '_')}}} from './{name}-part.js';"
    if line in old:
        return
    lines = re.findall(r"^import \{enable as \w+\} from '\./[\w-]+-part\.js';$", old, re.M)
    empty = re.fullmatch(r'(export function enable\(\)\{\})?', re.sub(r'^\s*//.*$|(?<=\S) (?=[({])|\s*\n\s*', '', old, flags=re.M))
    if not empty and old != generated(lines):
        return print(f'shell/js/index.js has code of yours: add this line at the top, and call {name.replace("-", "_")}() in enable()\n{line}')
    file.write_text(generated([*lines, line]))


def settings(text, recipe):
    """Adds the keys of the recipe; what the project already says stays. The animation speed is the person's."""
    have, want = tomllib.loads(text), tomllib.loads(recipe)
    for key, value in want['shell'].items():
        old = have['shell'].get(key)
        if key == 'animation' or value == old or value == []:
            continue
        if isinstance(value, list):
            value = [*(old or []), *(v for v in value if v not in (old or []))]
        elif old is not None:
            print(f'project.toml already has a {key} of yours. The recipe has: {key} = {json.dumps(value)}')
            continue
        line = f'{key} = ' + re.sub(r'"(\w+)": ', r'\1 = ', json.dumps(value))
        place = rf'^{key}\s*=\s*(\[[^\]]*\]|.*)' if old is not None else r'^\[shell\]'
        text = re.sub(place, lambda found: line if old is not None else f'{found[0]}\n{line}', text, count=1, flags=re.M)
        have['shell'][key] = value
    assert tomllib.loads(text) == have, 'project.toml would lose something'
    return text


def no_patches(text):
    """True when shell/patches.py has nothing in it, so that nothing is lost by replacing it."""
    try:
        return not any(ast.literal_eval(line.value) for line in ast.parse(text).body if isinstance(line, ast.Assign))
    except (SyntaxError, ValueError):
        return False


def apply(title, project):
    """Returns the files written. Never replaces code that somebody changed: it prints what to add by hand."""
    project = Path(project)
    for pair in RIVALS:
        other = pair[pair[0] == title]
        if title in pair and (project / f'shell/js/{slug(other)}-part.js').exists():
            raise SystemExit(f'"{title}" and "{other}" draw the same part of the desktop: take the files of "{other}" out first')
    written = []
    for name, code in BLOCK.findall(RECIPES[title]):
        if name == 'shell/js/index.js':
            name = f'shell/js/{slug(title)}-part.js'
            index(project, slug(title))
        file = project / name
        old = file.read_text() if file.exists() else ''
        if code in old:
            continue
        if file.suffix in ('.css', '.override'):
            code = old + code
        elif file.suffix == '.toml':
            code = settings(old, code)
            if code == old:
                continue
        elif file.name == 'patches.py' and not no_patches(old):
            print(f'{name} has patches of yours. Merge:\n{code}')
            continue
        elif old.strip() and file.name != 'patches.py':
            print(f'{name} already exists and differs: not replaced')
            continue
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(code)
        written.append(name)
    return written


if __name__ == '__main__':
    given = sys.argv[1:]
    if given == ['--list']:
        print(*(f'{title:24}{name}' for name, title, body in sections() if title in RECIPES), sep='\n')
        sys.exit()
    if given == ['--guide']:
        print((REFERENCES / 'rebuild.md').read_text().split('\n## ')[0].split('\n', 1)[1].strip() + '\n')
        print(*(f'## {title}\n{body}' for name, title, body in sections() if name == 'rebuild.md' and title not in RECIPES), sep='')
        sys.exit()
    show = given[:1] == ['--show']
    if len(given) != 2:
        sys.exit(__doc__)
    title, project = (given[1], None) if show else given
    if title not in RECIPES:
        sys.exit(f'There is no recipe "{title}". They are: {", ".join(RECIPES)}')
    if show:
        print(notes(title), '\nfiles:', *dict.fromkeys(name for name, _ in BLOCK.findall(RECIPES[title])))
        sys.exit()
    if not (Path(project) / 'project.toml').exists():
        sys.exit(f'{project} is not a project: it has no project.toml')
    print('written:', *apply(title, project))
    print(notes(title))
