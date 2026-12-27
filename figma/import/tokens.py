"""Finds the name of a colour. The names are in template/design/ubuntu.json as [light, dark]; they become Figma variables, then CSS."""
import functools
import json
import re
from pathlib import Path

TABLE = json.loads((Path(__file__).resolve().parents[2] / 'template/design/ubuntu.json').read_text())
APP = {n: tuple(v) for n, v in TABLE.items() if not n.startswith('shell/')}
SHELL = {n: tuple(v) for n, v in TABLE.items() if n.startswith('shell/')}

# Where several names share one colour, the widget decides.
BY_CSS = {'headerbar': 'app/headerbar', 'popover': 'app/popover', 'contents': 'app/popover', 'dialog': 'app/dialog', 'sheet': 'app/dialog', 'window': 'app/window',
          'dialog-host': 'app/window', 'view': 'app/view', 'list': 'app/card', 'card': 'app/card', 'slider': 'app/knob', 'toggle': 'app/toggle-on'}


ROLES = {'color': 'text', 'background-color': 'bg', 'background': 'bg', 'border': 'border', 'border-color': 'border', 'box-shadow': 'border'}


@functools.cache
def shell_uses():
    """(class, role) → the names that Ubuntu's own style sheet uses there: many parts of the Shell share one colour."""
    uses = {}
    for file in sorted((Path(__file__).resolve().parents[2] / 'template/shell/css').glob('*.css')):
        for selectors, body in re.findall(r'([^{}]+)\{([^{}]*)\}', re.sub(r'/\*.*?\*/', '', file.read_text(), flags=re.S)):
            for prop, value in re.findall(r'([\w-]+)\s*:\s*([^;]+)', body):
                names = {n.replace('shell-', 'shell/', 1) for n in re.findall(r'^\s*(?:[\w\s]*\s)?var\(--(shell-[\w-]+)\)', value)}
                if prop in ROLES and names:
                    for selector in selectors.split(','):
                        for c in re.findall(r'[.#]([\w-]+)', selector.split()[-1] if selector.split() else ''):
                            uses.setdefault((c, ROLES[prop]), set()).update(names)
    return uses


def channels(c):
    return [int(c[i:i + 2], 16) for i in (1, 3, 5, 7)]


def fade(c, alpha):
    return c if alpha == 1 else c[:7] + f'{round(int(c[7:9], 16) * alpha):02x}'


def distance(a, b):
    """How different two colours look, alpha included."""
    x, y = channels(a), channels(b)
    ax, ay = x[3] / 255, y[3] / 255
    return max(abs(ax - ay) * 255, *(abs(p - q) * max(ax, ay) for p, q in zip(x[:3], y[:3])))


class Tokens:
    def __init__(self, table):
        self.table, self.misses = table, {}

    def name(self, pair, role='bg', css='', near=4, places=()):
        """The variable for a colour pair, or the pair itself as 'light|dark'. `places`: classes of the widget, then of what contains it."""
        light, dark = pair
        if light == dark and (twin := next((d for l, d in self.table.values() if l == light != d), None)) and light[:7] == '#3d3d3d':
            dark = twin  # read before the dark colours arrived
        if light[7:] == '00' and dark[7:] == '00':
            return None
        for classes in places:
            for c in classes:
                for n in sorted(shell_uses().get((c, 'text' if role == 'icon' else role), ())):
                    if n in self.table and max(distance(light, self.table[n][0]), distance(dark, self.table[n][1])) <= 1:
                        return n
        group = {'text': ('text/', 'accent/', 'app/'), 'icon': ('text/', 'accent/', 'app/'), 'border': ('border/', 'accent/', 'danger/')}.get(role, ())
        best = min(((max(distance(light, l), distance(dark, d)), BY_CSS.get(css) != n, bool(group) and not n.split('/')[0] + '/' in [g for g in group], i, n)
                    for i, (n, (l, d)) in enumerate(self.table.items())))
        exact = [(BY_CSS.get(css) != n, bool(group) and n.split('/')[0] + '/' not in group, i, n) for i, (n, (l, d)) in enumerate(self.table.items())
                 if max(distance(light, l), distance(dark, d)) <= max(best[0], 1)]
        if best[0] <= near:
            return min(exact)[3]
        self.misses[light, dark, role] = self.misses.get((light, dark, role), 0) + 1
        return light if light == dark else f'{light}|{dark}'
