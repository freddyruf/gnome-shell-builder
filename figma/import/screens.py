"""Turns captured windows into jobs for the builder: one page per app, every window made of component instances.
Usage: screens.py gallery.json captures-folder out-folder app…   `shell` stands for all the surfaces of the Shell."""
import base64
import gzip
import hashlib
import io
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1] / 'capture'), str(HERE.parents[2] / 'template/tools')]
import tree
from apps import APPS, CLASSIC
from names import name as name_of
from compile import TABLES, components, type_styles, walk
from jobs import drawings, effects, write
from PIL import Image, ImageFilter
from shell import icon_source
from spec import LINE, Composer, settle
from surfaces import SURFACES
from tokens import Tokens


class Pictures:
    """Photos, thumbnails and drawings that are not widgets: cut out of the screenshot, each one stored once."""

    def __init__(self):
        self.data, self.pieces, self.stock = {}, {}, {}

    def keep(self, what, file):
        """One clean picture for something that other windows may cover."""
        shot = Image.open(file).convert('RGBA')
        self.stock[what] = self.cut(shot, (0, 0, *shot.size))

    def cut(self, shot, box):
        x, y, w, h = (round(v) for v in box)
        box = max(0, x), max(0, y), min(shot.width, x + w), min(shot.height, y + h)
        if box[2] <= box[0] or box[3] <= box[1]:
            return ''
        piece = shot.crop(box)
        out = io.BytesIO()
        clear = piece.getextrema()[3][0] < 255
        if piece.width > 900:
            piece = piece.resize((900, round(piece.height * 900 / piece.width)))
        piece.save(out, 'PNG', optimize=True) if clear or piece.width * piece.height < 4000 else piece.convert('RGB').save(out, 'JPEG', quality=82)
        name = hashlib.md5(out.getvalue()).hexdigest()[:10]
        self.data[name], self.pieces[name] = base64.b64encode(out.getvalue()).decode(), piece
        return name

    def dark(self, name):
        """The same drawing for the dark window: the light ground becomes clear, black ink becomes white, colours stay. '' for photos."""
        piece = self.pieces[name].copy()
        w, h, read = *piece.size, piece.load()
        edge = [read[x, y] for x in range(w) for y in (0, h - 1)] + [read[x, y] for x in (0, w - 1) for y in range(h)]
        if sum(min(p) >= 190 for p in edge) < .5 * len(edge):
            return ''
        ground = max(set(edge), key=edge.count)
        ground = ground if min(ground) >= 225 else (255,) * 4  # a tinted chart lies on the white window
        soft, done = piece.convert('RGB').filter(ImageFilter.GaussianBlur(1.2)).load(), {}

        def split(p):
            """How much of the ground this pixel covers, and with which ink."""
            cover = max(0, *((g - c) / g for c, g in zip(p, ground)))
            return cover, [min(1, max(0, (c - (1 - cover) * g) / cover / 255)) for c, g in zip(p, ground)] if cover else (0, 0, 0)

        for y in range(h):
            for x in range(w):
                both = read[x, y], soft[x, y]
                if both not in done:
                    cover, ink = split(both[0][:3])
                    around = split(both[1])[1]  # the letters have coloured edges: they are not coloured
                    colour = min(1, max(0, (max(around) - min(around) - .15) / .25))
                    done[both] = (*(round(255 * (colour * i + (1 - colour) * (1 - i))) for i in ink), round(both[0][3] * cover) if cover >= .03 else 0)
                read[x, y] = done[both]
        out = io.BytesIO()
        piece.save(out, 'PNG', optimize=True)
        self.data[name + 'd'] = base64.b64encode(out.getvalue()).decode()
        return name + 'd'


class Library:
    """What is already in the template: used to know which instances exist and how they look."""

    def __init__(self, gallery, page='Apps'):
        table, colours = TABLES[page]
        self.tokens, self.icons = Tokens(colours), gallery['icons']
        sets, _, self.masters = components(gallery, table, self.tokens)
        self.table = [c for c in table if c.name in gallery['components']]
        self.slots = {(s['name'], n['slot']): (n['l']['d'], n['l']['g']) for s in sets for v in s['variants'] for n in walk(v['spec']) if n.get('slot') and n.get('l')}
        self.shadows = effects([(s['name'], v['spec']) for s in sets for v in s['variants']], {})

    def name_shadows(self, screens):
        for screen in screens:
            for node in walk(screen['spec']):
                if 'e' in node and json.dumps(node['e']) in self.shadows:
                    node['style'] = self.shadows[json.dumps(node.pop('e'))]


def translate(capture, shot, library, pictures):
    composer = Composer(library.tokens, library.table, pictures)
    composer.masters, composer.slots = library.masters, library.slots
    root = tree.READ[capture['toolkit']](capture['light'], capture['dark'])
    if capture['toolkit'] == 'shell':
        root.box = [0, 0, *shot.size]  # before prune: the stage does not know its size
    root = tree.prune(root)
    composer.shot = shot
    made = composer.convert(root, top=True)
    if not made:
        return None, composer
    spec = made[0]
    spec['clip'] = 1
    settle(spec)
    spec = composer.finish(spec)
    spec['n'] = capture['name']
    return spec, composer


def load(folder):
    for file in sorted(folder.glob('*.json.gz')):
        with gzip.open(file, 'rt') as f:
            capture, name = json.load(f), str(file).removesuffix('.json.gz') + '.png'
        capture['name'] = name_of(folder.name, capture['name'])
        if not capture['name']:
            continue
        shot = Image.open(name).convert('RGBA')
        shot.filename = name
        if capture['toolkit'] == 'gtk3':
            tree.sample(capture['light'], capture['dark'], shot)
        yield capture, shot


def origin(capture):
    """Where the window begins in its screenshot."""
    return [0, 0] if capture['toolkit'] == 'shell' else tree.READ[capture['toolkit']](capture['light'], capture['dark']).box[:2]


def order(capture):
    return {'window': 0, 'dialog': 1}.get(capture['kind'], 2)


def app_jobs(folder, page, title, library, out, names, icons, captures=None, pictures=None, row=4600):
    """The jobs of one app: its windows first, then dialogs, then menus."""
    pictures, screens, notes = pictures or Pictures(), [], []
    for capture, shot in captures or sorted(load(folder), key=lambda c: order(c[0])):
        spec, composer = translate(capture, shot, library, pictures)
        if not spec:
            notes.append(f"{capture['name']}: empty")
            continue
        if not screens and 'both' not in capture and folder.name != 'document-viewer':  # the paper of a document stays white
            for node in walk(spec):
                if node['t'] == 'P' and node.get('pic') and (dark := pictures.dark(node['pic'])):
                    node['dark'] = dark
        icons |= {n: (icon_source(n) or i) if i[0] == 'png' else i for n, i in capture['icons'].items() if n not in icons}  # the apps give small pictures
        screens.append({'name': capture['name'], 'shot': shot.filename, 'origin': origin(capture), 'kind': capture['kind'], 'how': capture['how'], 'spec': spec, 'needs': sorted(composer.used), 'dark': capture.get('both', not screens)})
    library.name_shadows(screens)
    parts, size = [[]], 0
    for screen in screens:
        n = sum(1 for _ in walk(screen['spec']))
        if parts[-1] and size + n > 900:
            parts.append([])
            size = 0
        size += n
        parts[-1].append(screen)
    for name in {n for s in screens for node in walk(s['spec']) for n in [node.get('i') if node['t'] == 'V' else None, *(v.get('icon') for v in node.get('p', {}).values() if isinstance(v, dict))] if n}:
        if name not in icons and name not in library.icons:
            if source := icon_source(name):
                icons[name] = source
            else:
                notes.append(f'no icon {name}')
    key, files = folder.name, []
    (out / f'{key}.json').write_text(json.dumps([{'part': i, 'row': row, 'size': s['spec']['b'][2:], **{k: s.pop(k) for k in ('shot', 'origin')}, **{k: s[k] for k in ('name', 'how', 'dark')}} for i, part in enumerate(parts) for s in part]))  # for check.py
    for i, part in enumerate(parts):
        used = {n[k] for s in part for n in walk(s['spec']) if n['t'] == 'P' for k in ('pic', 'dark') if k in n}
        name = f'{key}-{i + 1}'
        write(out, name, {'page': page, 'title': title, 'part': i, 'row': row, 'screens': part, 'pictures': {k: v for k, v in pictures.data.items() if k in used}, 'typeNames': names,
                          'scan': ['Icons', 'Components'], 'needs': sorted({n for s in part for n in s['needs']})},
              'await G.page(job.page); await G.start(job); return await G.screens(job);')
        files.append(name)
    return files, notes


DARK = ('desktop', 'overview', 'quick-settings', 'date-menu-full', 'banner', 'power-off')


def shell_jobs(folder, library, out, names, icons):
    """One page for each group of surfaces, every surface on a whole screen."""
    files, notes, groups = [], [], {}
    for capture, shot in load(folder):
        groups.setdefault(capture['group'], []).append(({**capture, 'kind': 'window', 'how': 'step', 'both': capture['id'] in DARK}, shot))
    rank = {name: i for i, name in enumerate(SURFACES)}
    for group, captures in groups.items():
        pictures = Pictures()
        pictures.keep('window', folder / 'window-light.png')
        pictures.keep('window-dark', folder / 'window-dark.png')
        captures.sort(key=lambda c: rank[c[0]['id']])
        made, said = app_jobs(Path('shell-' + group.lower().replace(' ', '-')), f'Shell · {group}', group, library, out, names, icons, captures, pictures, 6100)
        files += made
        notes += said
    return files, notes


if __name__ == '__main__':
    gallery, captures, out = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]), Path(sys.argv[3])
    out.mkdir(exist_ok=True)
    icons = {}
    libraries = {page: Library(gallery, page) for page in TABLES}
    names = {k: v for k, v in type_styles(gallery).items()}
    for key in sys.argv[4:]:
        spec = APPS.get(key)
        files, notes = shell_jobs(captures / key, libraries['Shell'], out, names, icons) if key == 'shell' else app_jobs(
            captures / key, f"Settings · {spec['panel']}" if 'panel' in spec else spec['name'], spec.get('panel', spec['name']), libraries['Classic apps' if spec.get('toolkit') == CLASSIC else 'Apps'], out, names, icons)
        print(key, files, *notes)
    known = drawings(gallery['icons'])
    write(out, 'icons', {'icons': {n: i for n, i in drawings(icons).items() if n not in known}},
          "await G.page('Icons'); await G.start(job); return await G.iconSet(job.icons);")
    for page, library in libraries.items():
        print(page, 'colours without a name', dict(sorted(library.tokens.misses.items(), key=lambda t: -t[1])[:40]))
