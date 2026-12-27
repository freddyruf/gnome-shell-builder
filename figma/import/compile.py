"""Turns what the capture tools wrote into jobs for the builder that runs inside Figma."""
import json
import sys
from pathlib import Path

import tree
from library import GTK4, content, key
from library_classic import CLASSIC
from library_shell import SHELL
from spec import Composer, hugs, lineage, look, settle, style
from tokens import APP, Tokens
from tokens import SHELL as SHELL_COLOURS

TYPE = {}  # 'Ubuntu Sans|14.7|400' -> style name


def type_styles(gallery):
    """The named text styles: libadwaita's, then what the Shell adds, named after the class that uses it."""
    styles = {}
    for css, dump in gallery['type'].items():
        styles.setdefault(type_key(tree.gtk4(dump).text), css)
    styles |= {f'{k}|lines': f'{css}-lines' for k, css in styles.items() if css in ('body', 'caption')}
    for name, component in gallery['components'].items():
        for _, light, dark in component['variants'] if component.get('toolkit') == 'shell' else ():
            for node in tree.shell(light, dark):
                if node.text and (key := type_key(node.text)) not in styles:
                    base = 'shell/' + next((c for p in lineage(node) for c in p.cls if c.islower()), name.lower().replace(' ', '-'))
                    styles[key] = base if base not in styles.values() else f"{base} {node.text['weight']}"
    return styles


def type_key(text):
    return '|'.join(map(str, style(text)))


TABLES = {'Apps': (GTK4, APP), 'Classic apps': (CLASSIC, APP), 'Shell': (SHELL, SHELL_COLOURS)}


CLASSIC_SIZE = {'Classic Button': 112, 'Classic Entry': 220}


def walk(spec):
    yield spec
    for kid in [*spec.get('kids', []), *(k for s in spec.get('slots', {}).values() for k in s)]:
        yield from walk(kid)


def components(gallery, table, tokens):
    """One job per component set."""
    inner = [c for c in table if c.name in gallery['components']]
    masters = {}
    for c in inner:
        for combo, light, dark in gallery['components'][c.name]['variants']:
            root = tree.READ[c.toolkit](light, dark)
            masters[c.name, key(combo)] = {**look(Composer(tokens).convert(root, top=True)[0]), 'holds': content(root, [c.pick(root, s) for s in c.slot.values()])}
    jobs, icons = [], {}
    for component in table:
        data = gallery['components'].get(component.name)
        if not data:
            print('not in the gallery:', component.name)
            continue
        composer = Composer(tokens, [c for c in inner if c is not component])
        composer.icons, composer.masters = icons, masters
        job = {'name': component.name, 'page': component.page, **({'surface': surface(data)} if component.toolkit == 'shell' else {}), 'variants': [], 'selector': data['selector'],
               'description': f"{data['note']}\n\nCSS: {data['selector']}".strip()}
        for combo, light, dark in data['variants']:
            root = tree.READ[component.toolkit](light, dark)
            component.mark(root)
            spec = composer.convert(root, top=True)[0]
            settle(spec)
            spec['hugs'] = [bool(spec.get('l')) and hugs(spec, 0), False]
            spec = composer.finish(spec, z=('HUG' if spec['hugs'][0] else 'FIXED', 'FIXED'))
            spec['n'] = component.name
            if component.name in CLASSIC_SIZE:  # harvested from the windows of the apps: each variant had its own words and width
                spec['b'][2] = CLASSIC_SIZE[component.name]
            for n in walk(spec):
                if component.name in CLASSIC_SIZE and n.get('prop'):
                    n['v'] = 'Button' if n['prop'] == 'Label' else 'Text'
                if n.get('slot') in ('Prefix', 'Suffix') and len(n.get('kids', [])) == 1:
                    n['l']['g'] = 6  # the box of libadwaita, which shows with the second thing in it
                if n.get('prop') == 'Description' and component.name == 'Status Page':
                    n['wrap'] = 1
                if component.name == 'Status Page' and n['n'] == 'Group':
                    n['max'] = 560  # an AdwClamp keeps the words together in a wide window
            job['variants'].append({'v': combo, 'spec': spec})
        job['needs'] = sorted(composer.used)
        jobs.append(job)
    done, ordered = set(), []
    while jobs:
        ready = [j for j in jobs if not set(j['needs']) - done]
        if not ready:
            raise SystemExit(f"components contain each other: {[(j['name'], j['needs']) for j in jobs]}")
        for j in ready:
            jobs.remove(j)
            ordered.append(j)
            done.add(j['name'])
    return ordered, icons, masters


def surface(data):
    """What to put behind the variants of a Shell component: dark when the text on it is light in both schemes."""
    inks = [n.text['pair'] if n.text else n.icon['pair'] for v in data['variants'][:1] for n in tree.shell(v[1], v[2]) if n.text or n.icon and n.icon['pair']]
    return 'shell/overview' if inks and all(int(c[1:3], 16) > 150 for c in inks[0]) else 'shell/menu'


def show(spec, depth=0):
    layout = spec.get('l')
    print('  ' * depth + spec['t'], spec['n'], spec['b'], spec.get('v', '') if spec['t'] != 'I' else f"{spec['c']} {spec['v']} {spec.get('p', '')}", spec.get('i', ''),
          f"{layout['d']} gap {layout['g']} pad {layout['p']} {layout['a']}/{layout['c']}" if layout else '-' if spec.get('kids') else '',
          ' '.join(f'{k}={spec[k]}' for k in ('f', 'r', 'tint', 'k_', 'z', 'slot', 'show', 'prop', 'swap', 'abs') if spec.get(k)))
    for kid in spec.get('kids', []):
        show(kid, depth + 1)
    for name, kids in spec.get('slots', {}).items():
        print('  ' * depth + '  <' + name + '>')
        for kid in kids:
            show(kid, depth + 2)


if __name__ == '__main__':
    gallery, (table, colours) = json.loads(Path(sys.argv[1]).read_text()), TABLES[sys.argv[2]]
    tokens = Tokens(colours)
    jobs, icons, _ = components(gallery, table, tokens)
    print(type_styles(gallery))
    print('order:', [(j['name'], j['needs']) for j in jobs])
    print('icons:', {k: sorted(v) for k, v in icons.items()})
    print('colours without a name:', tokens.misses)
    for name in sys.argv[3:]:
        name, _, index = name.partition('#')
        job = next(j for j in jobs if j['name'] == name)
        print('##', name, job['variants'][int(index or 0)]['v'])
        show(job['variants'][int(index or 0)]['spec'])
