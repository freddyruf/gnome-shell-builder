"""The components of the apps that still use GTK 3. There is no gallery for them: harvest() takes them from the windows of the apps.
Usage: library_classic.py gallery.json captures-folder   (adds them to the gallery)"""
import json
import subprocess
import sys
from pathlib import Path

from library import Component

TITLE = {'minimize', 'maximize', 'close'}


def button(node, *what):
    return node.css == 'button' and not {'tab', 'model', 'radio'} & set(node.cls) and not (node.parent and node.parent.type == 'TreeView') and node.paints and [k for n in node if n is not node for k in ('icon', 'text', 'picture') if getattr(n, k)] == list(what) and node.box[3] <= 60


def look(node):
    return 'Destructive' if 'destructive-action' in node.cls else 'Suggested' if 'suggested-action' in node.cls else 'Default'


def state(node):
    return 'Disabled' if 'disabled' in node.state else 'On' if 'checked' in node.state else 'Normal'


def classic(name, match, variant=None, **more):
    return Component(name, match, variant, page='Classic apps', toolkit='gtk3', **more)


CLASSIC = [
    classic('Classic Window Button', lambda n: n.css == 'button' and 'titlebutton' in n.cls and TITLE & set(n.cls) and n.box[2] < 50, lambda n: {'Kind': (TITLE & set(n.cls)).pop().capitalize()}),
    classic('Classic Button', lambda n: button(n, 'text'), lambda n: {'Style': look(n), 'State': state(n)}, text={'Label': 'label'}),
    classic('Classic Icon Button', lambda n: button(n, 'icon') and 'titlebutton' not in n.cls and n.box[2] < 60, lambda n: {'Icon size': '24' if any(k.icon and k.icon['box'][2] > 20 for k in n) else '16', 'State': state(n)}, icon={'Icon': 'image'}),
    classic('Classic Checkbox', lambda n: n.type == 'Mark' and n.css == 'check', lambda n: {'Value': 'Mixed' if 'mixed' in n.state else 'On' if 'checked' in n.state else 'Off', 'State': state(n) if state(n) != 'On' else 'Normal'}),
    classic('Classic Radio', lambda n: n.type == 'Mark' and n.css == 'radio', lambda n: {'On': str('checked' in n.state), 'State': state(n) if state(n) != 'On' else 'Normal'}),
    classic('Classic Entry', lambda n: n.css == 'entry' and n.fills and not n.picture and n.box[3] <= 40, lambda n: {'State': 'Focus' if 'focus' in n.state else state(n)}, text={'Text': 'entry'}),
]
ABOUT = {'Classic Window Button': ('headerbar button.titlebutton', 'Closes, shrinks or enlarges a GTK 3 window.'), 'Classic Button': ('button', 'A button of a GTK 3 app.'),
         'Classic Icon Button': ('button.image-button', 'A button with an icon, in a GTK 3 app.'), 'Classic Entry': ('entry', 'A field of a GTK 3 app.'), 'Classic Checkbox': ('check', 'The mark of a checkbox in a GTK 3 app.'), 'Classic Radio': ('radio', 'The mark of a radio button in a GTK 3 app.')}
MARKS = [(css, on + off) for css, ways in (('check', ([], ['checked'], ['mixed'])), ('radio', ([], ['checked']))) for on in ways for off in ([], ['disabled'])]


def harvest(captures, read):
    """name → the first example of every variant, in the form of the gallery."""
    found = {}
    for capture in captures:
        for node in read(capture['light'], capture['dark']):
            for c in CLASSIC:
                if c.match(node):
                    values = c.variant(node)
                    if c.name == 'Classic Entry':  # a plain one, with something written in it
                        node.raw = [r | {'text': r.get('text') or 'Text', 'primary-icon-name': '', 'secondary-icon-name': '', 'paint': [p | {'widths': [1] * 4} if p['k'] == 'border' else p for p in r['paint']]} for r in node.raw]
                    kept = found.setdefault(c.name, {})
                    whole = (not node.border or len(set(node.border[0])) == 1, bool(node.border and node.border[2]), all(c.pick(node, s, 'text') for s in c.text.values()))
                    kept[str(values)] = max(kept.get(str(values), (0, [])), (sum(whole) + 1, [values, *node.raw]), key=lambda k: k[0])
    for css, state in MARKS:  # all of them, also the ones that no window shows
        raw = {'type': 'Mark', 'css': css, 'box': [0, 0, 16, 16], 'state': state}
        node = read(raw, raw)
        c = next(c for c in CLASSIC if c.match(node))
        found.setdefault(c.name, {})[str(c.variant(node))] = (9, [c.variant(node), raw, raw])
    return {name: {'toolkit': 'gtk3', 'selector': ABOUT[name][0], 'note': ABOUT[name][1], 'variants': [v for _, (_, v) in sorted(variants.items())]} for name, variants in found.items()}


if __name__ == '__main__':
    import screens  # noqa: F401 (finds the folder of the capture tools)
    from apps import APPS, CLASSIC as GTK3
    from screens import load
    from tree import gtk3

    file, folder = Path(sys.argv[1]), Path(sys.argv[2])
    captures = [c for key, app in APPS.items() if app.get('toolkit') == GTK3 for c, _ in load(folder / key)]
    gallery, found = json.loads(file.read_text()), harvest(captures, gtk3)
    gallery['components'] |= found
    text = json.dumps(found)
    marks = 'check', 'bullet', 'dash'
    drawn = {f'classic:{m}-symbolic': ['svg', subprocess.check_output(['gresource', 'extract', '/usr/share/themes/Yaru/gtk-3.0/gtk.gresource', f'/com/ubuntu/themes/Yaru/3.0/assets/{m}-symbolic.svg'], text=True), m] for m in marks}
    gallery['icons'] |= drawn
    gallery['icons'] = {n: i for c in captures for n, i in c['icons'].items() if json.dumps(n) in text} | gallery['icons']
    file.write_text(json.dumps(gallery))
    print({name: len(c['variants']) for name, c in found.items()})
