#!/usr/bin/env python3
"""Puts a recipe into a project, so that nobody has to read its code and type it again.
    apply.py --list                  the recipes
    apply.py --guide                 what to read before rebuilding a part (no code)
    apply.py "Dock from nothing" DIR  writes its files into the project DIR and prints its notes"""
import re
import sys
from pathlib import Path

REFERENCES = Path(__file__).resolve().parents[1] / 'references'
BLOCK = re.compile(r'^```\w+\n(?:// |# |/\* )([\w./-]+)(?: \*/)?\n(.*?)^```$\n?', re.M | re.S)
MARK = '// Written by apply.py: one line for each part.'


def sections():
    for name in ('recipes.md', 'rebuild.md'):
        for part in re.split(r'^## ', (REFERENCES / name).read_text(), flags=re.M)[1:]:
            title, _, body = part.partition('\n')
            yield name, title, body


RECIPES = {title: body for _, title, body in sections() if BLOCK.search(body)}


def index(project, slug):
    """Each recipe has its own enable(): they become parts, so that two recipes do not overwrite each other."""
    file = project / 'shell/js/index.js'
    old = file.read_text() if file.exists() else ''
    line = f"import {{enable as {slug.replace('-', '_')}}} from './{slug}-part.js';"
    if old.strip() and not old.startswith(MARK) and re.search(r'^import ', old, re.M):
        return print(f'shell/js/index.js has code of yours. Add:  {line}  and call {slug.replace("-", "_")}() in enable()')
    lines = [found for found in old.split('\n') if found.startswith('import ')]
    lines += [line] if line not in lines else []
    names = ', '.join(re.match(r'import \{enable as (\w+)\}', found)[1] for found in lines)
    file.write_text('\n'.join([MARK, *lines, '', 'export function enable() {', f'    for (const part of [{names}]) {{',
                               '        try {', '            part();', '        } catch (e) {', '            logError(e, part.name);',
                               '        }', '    }', '}', '']))


def settings(text, recipe):
    """Sets the keys of the recipe one by one: what else the project says stays. The animation speed is the person's."""
    for line in re.findall(r'^(?!animation\b|remove_extensions = \[\])\w+ = .*$', recipe, re.M):
        key = line.split(' =')[0]
        text, found = re.subn(rf'^{key} = .*$', lambda _: line, text, flags=re.M)
        text = text if found else text.replace('[shell]\n', f'[shell]\n{line}\n')
    return text


def apply(title, project):
    """Returns the files written. Refuses to replace code that differs."""
    project, slug = Path(project), re.sub(r'\W+', '-', title.lower()).strip('-')
    written = []
    for name, code in BLOCK.findall(RECIPES[title]):
        if name == 'shell/js/index.js':
            name = f'shell/js/{slug}-part.js'
            part = project / name
            if part.exists() and part.read_text() != code:
                print(f'{name} already exists and differs: not replaced', file=sys.stderr)
            else:
                part.write_text(code)
            index(project, slug)
        else:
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
            elif old.strip() and file.name != 'patches.py':
                print(f'{name} already exists and differs: not replaced', file=sys.stderr)
                continue
            elif file.name == 'patches.py' and re.search(r"^\s+'ui/", old, re.M):
                print(f'{name} has patches of yours. Merge:\n{code}', file=sys.stderr)
                continue
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(code)
        written.append(name)
    return written


if __name__ == '__main__':
    if sys.argv[1:] == ['--list']:
        print(*(f'{title:24}{name}' for name, title, body in sections() if title in RECIPES), sep='\n')
    elif sys.argv[1:] == ['--guide']:
        print(*(f'## {title}\n{body}' for name, title, body in sections() if name == 'rebuild.md' and title not in RECIPES), sep='')
    elif len(sys.argv) == 3 and sys.argv[1] in RECIPES and (Path(sys.argv[2]) / 'project.toml').exists():
        print('written:', *apply(sys.argv[1], sys.argv[2]))
        print(re.sub(r'\n{3,}', '\n\n', BLOCK.sub('', RECIPES[sys.argv[1]])).strip())
    else:
        sys.exit(__doc__)
