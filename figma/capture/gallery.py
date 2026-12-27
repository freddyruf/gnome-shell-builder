"""Reads every widget in every state and writes one JSON file per toolkit."""
import json
import sys
import tempfile
from pathlib import Path

import palette
from ubuntu import ubuntu

HERE = Path(__file__).resolve().parent


def icon_names(dump):
    if name := dump.get('icon-name'):
        yield name
    for kid in dump.get('kids', []):
        yield from icon_names(kid)


def icons(app, dumps):
    """The drawing behind every icon name found in these dumps."""
    names = {n for d in dumps for n in icon_names(d)} | {'pan-down-symbolic', 'pan-end-symbolic', 'asset:check-symbolic', 'asset:bullet-symbolic', 'asset:dash-symbolic'}
    return {n: source for n in sorted(names) if (source := app(f'icon_source({n!r})'))}


def gtk4(out):
    with tempfile.TemporaryDirectory(prefix='gsb-') as base, ubuntu(base, inspect=True) as d:
        app = d.app('python3', '-c', palette.APP)
        app.wait()
        app((HERE / 'gallery_gtk4.py').read_text() + '\nbox = windows()[0].get_content()')
        result = {'palette': palette.palette(app), 'components': {}, 'type': {}}
        for name in app('list(COMPONENTS)'):
            try:
                app(f'''name = {name!r}
while box.get_first_child(): box.remove(box.get_first_child())
COMPONENTS[name]['made'] = build(name, box)''')
                app('settle()')
                app.desktop.js('await sleep(120)')
                result['components'][name] = {'variants': app('read(name, box)', 60), **app("{k: COMPONENTS[name][k] for k in ('axes', 'selector', 'note')}")}
            except Exception as e:
                print(name, 'FAILED', str(e).strip()[-400:])
        app('''while box.get_first_child(): box.remove(box.get_first_child())
labels = [Gtk.Label(label='Sample', css_classes=[c]) for c in TEXT]
for l in labels: box.append(l)''')
        app.desktop.js('await sleep(200)')
        result['type'] = app('{c: dump(l) for c, l in zip(TEXT, labels)}')
        app.picture(Path(out).with_suffix('.png'))
        result['icons'] = icons(app, [v[1] for c in result['components'].values() for v in c['variants']])
    Path(out).write_text(json.dumps(result))
    print(len(result['components']), 'components,', sum(len(c['variants']) for c in result['components'].values()), 'variants')


if __name__ == '__main__':
    gtk4(sys.argv[1])
