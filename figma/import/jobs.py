"""Writes the jobs that build the template, in order. Usage: jobs.py gallery.json out-folder"""
import base64
import io
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree

import cairo
import gi

gi.require_version('Rsvg', '2.0')
from gi.repository import Rsvg  # noqa: E402
from compile import TABLES, components, type_styles, walk
from pack import pack
from PIL import Image
from spec import LINE
from tokens import Tokens

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / 'template/tools'), str(HERE.parent / 'capture')]
from apps import APPS  # noqa: E402
from shell import icon_source  # noqa: E402
from surfaces import SURFACES  # noqa: E402

PAGES = ['Cover', 'Foundations', 'Icons', '— COMPONENTS', 'Components · Shell', 'Components · Apps', 'Components · Classic apps', '— SHELL', *(f'Shell · {g}' for g in dict.fromkeys(s[1] for s in SURFACES.values())), '— SETTINGS', *(f"Settings · {a['panel']}" for a in APPS.values() if 'panel' in a), '— APPS', *(a['name'] for a in APPS.values() if 'panel' not in a)]


def builder():
    return (HERE / 'builder.js').read_text().replace('/*FOUNDATIONS*/', (HERE / 'foundations.js').read_text())


def effects(specs, names):
    """Every distinct shadow gets a style, named after the first component that casts it."""
    for owner, spec in specs:
        for node in walk(spec):
            if 'e' in node:
                key = json.dumps(node.pop('e'))
                if key not in names:
                    base = f'shadow/{owner.lower()}'
                    taken = [n for n in names.values() if n == base or n.startswith(base + ' ')]
                    names[key] = f'{base} {len(taken) + 1}' if taken else base
                node['style'] = names[key]
    return names


def drawings(icons):
    """name → what the builder needs to draw it."""
    return {n.replace(':', '-'): [clean_svg(i[1]), True] if i[0] == 'svg' and n.endswith('symbolic') else [i[1] if i[0] == 'png' else raster(i[1]), 'png'] for n, i in sorted(icons.items())}


def raster(svg, side=128):
    """App icons are full of gradients and filters that Figma reads wrong: a picture is what Ubuntu shows."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, side, side)
    box = Rsvg.Rectangle()
    box.x, box.y, box.width, box.height = 0, 0, side, side
    Rsvg.Handle.new_from_data(svg.encode()).render_document(cairo.Context(surface), box)
    out = io.BytesIO()
    surface.write_to_png(out)
    return base64.b64encode(out.getvalue()).decode()


SVG, LINK = 'http://www.w3.org/2000/svg', 'http://www.w3.org/1999/xlink'
ElementTree.register_namespace('', SVG)
ElementTree.register_namespace('xlink', LINK)


def clean_svg(svg):
    """Only the drawing: Figma refuses files with what Inkscape writes for itself."""
    svg = re.sub(r'<!DOCTYPE.*?(\[.*?\])?\s*>', '', svg, flags=re.S).replace('url(&quot;#gpa:foreground&quot;) ', '').strip()
    root = ElementTree.fromstring(svg if f'xmlns="{SVG}"' in svg else svg.replace('<svg ', f'<svg xmlns="{SVG}" ', 1))  # the drawings of GTK's own editor leave the name out
    for node in list(root.iter()):
        for name in [a for a in node.attrib if a[0] == '{' and not a.startswith('{' + LINK)]:
            del node.attrib[name]
        for kid in [k for k in node if not str(k.tag).startswith('{' + SVG) or k.tag.split('}')[1] in ('metadata', 'title', 'desc')]:
            node.remove(kid)
    for parent in list(root.iter()):  # the Icon Library app leaves its neighbours in the file, hidden by a mask far away from the canvas
        for kid in [k for k in parent if k.get('mask') and any(abs(float(n)) > 100 for g in k.iter() for n in re.findall(r'-?[\d.]+', g.get('transform', '')))]:
            parent.remove(kid)
    used = set(re.findall(r'url\(#(.*?)\)', ElementTree.tostring(root, encoding='unicode')))
    for kid in [k for k in root if k.tag.split('}')[1] in ('mask', 'clipPath', 'filter') and k.get('id') not in used]:
        root.remove(kid)
    return re.sub(r'\s+', ' ', ElementTree.tostring(root, encoding='unicode').replace('currentColor', '#3d3d3d')).strip()


def write(out, name, data, run):
    job = json.dumps({'builder': builder(), 'run': run, **data}, ensure_ascii=False, separators=(',', ':'))
    (out / f'{name}.png').write_bytes(pack(job.encode()))
    print(f'{name}: {len(job) // 1024} KB')


if __name__ == '__main__':
    gallery, out = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2])
    if 'type' not in gallery:
        sys.exit(f'{sys.argv[1]} has only the widgets of the Shell: run capture/gallery.py on it first')
    out.mkdir(exist_ok=True)
    styles = {k: {'name': v, 'line': round(1.4 * float(k.split('|')[1]), 1) if k.endswith('lines') else LINE(float(k.split('|')[1]))} for k, v in type_styles(gallery).items()}
    names, colours, built, shadows = {k: v['name'] for k, v in styles.items()}, {}, {}, {}
    for page, (table, values) in TABLES.items():
        tokens = Tokens(values)
        sets, _, _ = components(gallery, table, tokens)
        built[page], colours['Shell colors' if page == 'Shell' else 'App colors'] = sets, values
        effects([(('shell ' if page == 'Shell' else 'classic ' if page == 'Classic apps' else '') + s['name'], v['spec']) for s in sets for v in s['variants']], shadows)
        print(page, 'colours without a name:', tokens.misses)
    everything = [n for sets in built.values() for s in sets for v in s['variants'] for n in walk(v['spec'])]
    radii = sorted({r for n in everything if n.get('r') for r in (n['r'] if isinstance(n['r'], list) else [n['r']]) if r > 3})
    write(out, '1-foundations', {'colors': colours, 'radii': {'radius/full' if r == 999 else f'radius/{r:02}': r for r in radii}, 'type': styles, 'effects': {n: json.loads(k) for k, n in shadows.items()},
                                 'pageNames': PAGES}, 'G.pages(job.pageNames); return [await G.variables(job), await G.textStyles(job), figma.root.children.map(p => p.name)];')
    write(out, '9-sheets', {}, 'await G.start(job); return await G.sheets();')  # the last one
    walls = {}
    for scheme, file in (('Light', 'warty-final-ubuntu.png'), ('Dark', 'ubuntu-wallpaper-d.png')):
        picture = io.BytesIO()
        Image.open(f'/usr/share/backgrounds/{file}').convert('RGB').resize((1920, 1080), Image.LANCZOS).save(picture, 'JPEG', quality=84)
        walls[scheme] = base64.b64encode(picture.getvalue()).decode()
    write(out, '3-wallpaper', {'pictures': walls, 'description': 'The wallpaper of Ubuntu 26.04. Change the picture of the two variants and every screen follows.'},
          "await G.page('Components · Shell'); G.clear(['Wallpaper']); return await G.wallpaper(job);")
    known = {n: icon_source(n) or i if i[0] == 'png' else i for n, i in gallery['icons'].items()}
    needed = {i for n in everything for i in [n.get('i') if n['t'] == 'V' else None, *(v.get('icon') for v in n.get('p', {}).values() if isinstance(v, dict))] if i}
    icons = drawings(known | {n: i for n in needed - {*known} if (i := icon_source(n))})
    print('no icon', sorted(needed - {n.replace('-', ':', 1) for n in icons} - set(icons)))
    write(out, '2-icons', {'icons': icons, 'fresh': '--fresh' in sys.argv}, "await G.page('Icons'); if (job.fresh) G.clear(Object.keys(job.icons).map(n => 'icon/' + n)); await G.start(job); return await G.iconSet(job.icons);")
    for page, sets in built.items():
        size, group, groups = 0, [], []
        for s in sets:
            group.append(s)
            size += sum(1 for v in s['variants'] for _ in walk(v['spec']))
            if size > 450:
                groups.append(group)
                size, group = 0, []
        for i, group in enumerate([*groups, group]):
            write(out, f"3-{page.split()[0].lower()}-{i + 1}", {'sets': group, 'typeNames': names, 'scan': ['Icons', f'Components · {page}'], 'pageName': f'Components · {page}'},
                  'await G.page(job.pageName); G.clear(job.sets.map(s => s.name)); await G.start(job); return await G.sets(job);')
    print('radii', radii, 'shadows', len(shadows), 'text styles', styles.keys() and sorted(names.values()))
