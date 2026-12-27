"""Turns a tree of widgets into a Figma description: frames with auto-layout, text, icons and component instances.

Kinds (t): F frame, T text, V icon, R rectangle, P picture, I instance. b = [x, y, width, height], relative to the parent once finished."""
import cairo
import gi

from tokens import fade

gi.require_version('Pango', '1.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Pango, PangoCairo  # noqa: E402

CONTEXT = cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 1, 1))
EDGE = 1.01
ASCENT = {}  # (font, size, weight) -> (ascent, line height), learnt from single lines


class Composer:
    def __init__(self, tokens, components=(), pictures=None):
        self.tokens, self.components, self.pictures, self.shot = tokens, components, pictures, None
        self.fonts, self.icons, self.used = {}, {}, {}
        self.masters = {}  # (component, variant) -> how its main component looks
        self.slots = {}  # (component, slot) -> 'H' or 'V', the way its content runs

    # -- single things ---------------------------------------------------------------------------------------------------

    def color(self, pair, role, node):
        return self.tokens.name(pair, role, node.css, places=[p.cls for p in lineage(node)] if node.shell else ())

    def text(self, node):
        t = node.text
        airy = t.get('lead') and node.css == 'label'  # libadwaita gives the body and caption text 140 % as soon as it takes more lines
        key = (*style(t), 'lines') if airy else style(t)
        self.fonts[key] = self.fonts.get(key, 0) + 1
        x, y, w, h = t.get('box') or node.box
        line = round(1.4 * key[1], 1) if airy else t.get('lead') or LINE(t['size'])
        height = line * t['lines']
        side = {'left': 0, 'center': .5, 'right': 1}.get(node.props.get('justify'), t['xalign']) if t['lines'] > 1 else t['xalign']
        if t['lines'] > 1 and t.get('ink') and node.css == 'label' and (w - t['ink'][0] < 6 or lines(t, w) < t['lines'] or side != t['xalign']):  # too tight for Figma, which measures words a little wider, wrapped before the edge, or lines that begin together in the middle of the room
            room = t['ink'][0] + 6
            x, w = x + (w - room) * t['xalign'], room
        top = t['at'][1] - t['size'] * .94 if t['lines'] == 1 else y
        ink = t['ink'][0] if t.get('ink') else None
        tight = ink is not None and w - ink <= 1.5 and not (node.props.get('ellipsize', 'none') != 'none' and t['lines'] == 1 and width(t) > w + 2)
        out = {'t': 'T', 'n': 'Label', 'b': [x, top, w, height], 'v': t['v'].strip('\u200e').translate({ord(c): c + '\ufe0e' for c in '⤴⤵↔↩↪'}) if t['font'] != 'Noto Color Emoji' else t['v'], 's': list(key), 'f': self.color(t['pair'], 'text', node), 'lh': line,
               'al': 'L' if tight and t['lines'] == 1 or side < .2 else 'C' if side < .8 else 'R', 'hug': tight and t['lines'] == 1}
        if out['al'] == 'L' and x < t['at'][0] < x + w / 2:  # the padding of an entry
            out['b'][0], out['b'][2] = t['at'][0], w - t['at'][0] + x
        if t.get('italic'):
            out['i'] = 1
        if getattr(node, 'text_prop', None):
            out['prop'] = node.text_prop
        if t['lines'] > 1:
            out['wrap'] = 1
        if t.get('lead') and node.css != 'label':
            out['lead'] = 1
        if t.get('runs'):
            out['runs'] = [[n, weight, pair and self.color(pair, 'text', node), under, round(size, 1)] for n, weight, pair, under, size in t['runs']]
        if t.get('under'):
            out['u'] = 1
        return out

    def icon(self, node):
        i = node.icon
        self.icons.setdefault(i['name'], set()).add((round(i['box'][2]), bool(i['pair'])))
        out = {'t': 'V', 'n': 'Icon', 'b': list(i['box']), 'i': i['name']}
        if i['pair']:
            out['f'] = self.color(i['pair'], 'icon', node)
        if getattr(node, 'icon_prop', None):
            out['swap'] = node.icon_prop
        return out

    def dress(self, node, out):
        """Fills, border, radius and shadows of a widget."""
        extra = []
        for pair, box, radius in node.fills:
            name = pair if isinstance(pair, dict) else self.color(pair, 'bg', node)
            if not name:
                continue
            if all(abs(a - b) <= EDGE for a, b in zip(box, node.box)):
                out.setdefault('f', []).append(name)
                out['r'] = radius or out.get('r', 0)
            elif box[2] >= .5 and box[3] >= .5:
                extra.append({'t': 'R', 'n': 'Line' if min(box[2:]) <= 2 else 'Fill', 'b': list(box), 'f': [name], **({'r': radius} if radius else {}), 'abs': 1})
        if node.border:
            widths, pair, radius, *outside = node.border
            name = self.color(pair, 'border', node)
            if name:
                x, y, w, h = node.box
                if sum(1 for v in widths if v) == 1:  # one side only: a separate line, so that it can be hidden
                    top, right, bottom, left = widths
                    box = [x, y, w, top] if top else [x + w - right, y, right, h] if right else [x, y + h - bottom, w, bottom] if bottom else [x, y, left, h]
                    extra.append({'t': 'R', 'n': 'Line', 'b': box, 'f': [name], 'abs': 1, **({'show': node.line_prop} if getattr(node, 'line_prop', None) else {})})
                else:
                    out['k_'] = [name, widths[0] if len(set(widths)) == 1 else widths, *outside]
                    out['r'] = radius or out.get('r', 0)
        if node.shadows:
            out['e'] = [[p[0], dx, dy, blur, spread, inner] for p, dx, dy, blur, spread, _, inner in node.shadows]
            out['r'] = out.get('r') or node.shadows[0][5]
        for each in [out, *extra]:
            if isinstance(each.get('r'), (int, float)) and each['r'] >= min(each['b'][2:]) / 2 - .6 and each['r'] > 3:
                each['r'] = 999  # round ends, whatever the size
        if isinstance(out.get('r'), list) and len(set(out['r'])) == 1:
            out['r'] = out['r'][0]
        if not out.get('r'):
            out.pop('r', None)
        return extra

    # -- trees -------------------------------------------------------------------------------------------------------------

    def convert(self, node, top=False):
        """The Figma nodes of a widget, boxes still absolute."""
        x, y, w, h = node.box
        if w < .5 or h < .5:  # the Shell has groups without a size
            return [made for kid in node.kids for made in self.convert(kid)] if getattr(node, 'shell', False) else []
        if not top:
            for component in self.components:
                made = component.instance(self, node)
                if made:
                    self.used[component.name] = self.used.get(component.name, 0) + 1
                    return [place(made, node)]
        inside = []
        if node.text and node.text['v'].strip():
            inside.append(place(self.text(node), node))
        if node.icon:
            inside.append(self.icon(node))
        if node.picture:
            inside += self.painted(node)
        for kid in node.kids:
            inside += self.convert(kid)
        if not (node.paints or top or getattr(node, 'slot', None) or getattr(node, 'keep', False) or node.css == 'scale'):
            slotted = node.parent and {'prefixes', 'suffixes'} & set(node.parent.cls)  # there a box keeps the lines aligned
            if len(inside) == 1 and not spills(node, inside) and not (slotted and w - inside[0]['b'][2] > 1) and (inside[0]['t'] in 'TV' or not (node.grow[0] > inside[0].get('grow', NO)[0] or node.grow[1] > inside[0].get('grow', NO)[1])):
                only = inside[0]
                only['grow'] = list(node.grow)
                if getattr(node, 'show', None):
                    only['show'] = node.show
                return inside
            if not inside or not spills(node, inside) and not flow(node.box, inside):
                return inside
        out = place({'t': 'F', 'n': getattr(node, 'label', None) or label(node), 'b': list(node.box)}, node)
        if getattr(node, 'opacity', 1) < 1:
            out['o'] = node.opacity
        if spills(node, inside):
            out['clip'] = 1
            if getattr(node, 'round', None):
                out['r'] = tidy(node.round)
        extra = self.dress(node, out)
        behind = [e for e in extra if e['n'] == 'Fill']
        inside = behind + inside + [e for e in extra if e['n'] != 'Fill']
        for mark in ('slot', 'show'):
            if getattr(node, mark, None):
                out[mark] = getattr(node, mark)
        if inside:
            out['kids'] = inside
            room = [x, y, w, max(h, *(k['b'][1] + k['b'][3] - y for k in inside))] if out.get('clip') else out['b']
            layout = flow(room, inside, node.pull) if node.css != 'scale' else None  # the marks and the handle of a slider stay where they are
            if layout and out.get('clip') and len(layout['order']) == 1:
                layout['c'] = 'MIN'  # what is scrolled starts at the top, it is not centred
            if layout:
                out['kids'] = behind + layout.pop('order') + [k for k in inside if k.get('abs') and k not in behind]
                out['l'] = layout
        return [out]

    def painted(self, node):
        """What no style describes: the wallpaper is a component, the rest is cut out of the screenshot."""
        what, box = getattr(node, 'what', None), node.picture
        if self.shot:
            x, y = max(0, box[0]), max(0, box[1])
            box = [x, y, min(self.shot.width, box[0] + box[2]) - x, min(self.shot.height, box[1] + box[3]) - y]
            if box[2] < 1 or box[3] < 1:
                return []
        if what == 'wallpaper' and self.shot:
            self.used['Wallpaper'] = self.used.get('Wallpaper', 0) + 1
            made = {'t': 'I', 'n': 'Wallpaper', 'c': 'Wallpaper', 'v': {'Scheme': 'Light'}, 'b': list(box)}
            if any(p.type == 'UnlockDialog' for p in lineage(node)):  # js/ui/unlockDialog.js: BLUR_RADIUS and BLUR_BRIGHTNESS
                wide = [box[0] - 96, box[1] - 54, box[2] + 192, box[3] + 108]  # a blurred layer fades at its edges
                return [{**made, 'blur': 90, 'b': wide}, {'t': 'R', 'n': 'Shade', 'b': list(box), 'f': ['#00000059']}]
            return [made]
        if what and self.shot and what in self.pictures.stock:
            return [{'t': 'P', 'n': what.title(), 'b': list(box), 'pic': self.pictures.stock[what], 'dark': self.pictures.stock[what + '-dark']}]
        return [{'t': 'P', 'n': 'Picture', 'b': list(box), 'pic': self.pictures.cut(self.shot, box) if self.shot else ''}]

    def whole(self, node):
        """The widget drawn from scratch, to compare it with its component."""
        bare = Composer(self.tokens)
        made = bare.convert(node, top=True)
        return made[0] if made else None

    def finish(self, spec, origin=None, z=('FIXED', 'FIXED')):
        """Makes boxes relative and drops what the builder does not need. Call settle() first."""
        x, y, w, h = spec['b']
        spec.pop('ax', None), spec.pop('grow', None)
        if origin:
            spec['z'] = list(z)
        if spec.get('l'):
            trim(spec, [v == 'HUG' for v in z])
        kids = spec.get('kids', [])
        for kid in kids:
            self.finish(kid, (x, y), kid.pop('size', ('FIXED', 'FIXED')))
        for group in spec.get('slots', {}).values():
            for kid in group:
                self.finish(kid, (x, y), kid.pop('size', ('FIXED', 'FIXED')))
        origin = origin or (x, y)
        spec['b'] = [tidy(x - origin[0]), tidy(y - origin[1]), tidy(w), tidy(h)]
        flowing = [k for k in kids if not k.get('abs')]
        if spec.get('l') and len(flowing) == 1 and plain(flowing[0]) and (flowing[0]['z'] == ['FILL', 'FILL'] or flowing[0]['b'][2:] == spec['b'][2:]):
            only = flowing[0]  # a box that only holds another box
            pads = [a + b for a, b in zip(spec['l']['p'], only['l']['p'])]
            dx, dy = only['b'][:2]
            for kid in only['kids']:
                kid['b'][0], kid['b'][1] = tidy(kid['b'][0] + dx), tidy(kid['b'][1] + dy)
            spec['l'] = {**only['l'], 'p': pads}
            spec['kids'] = [k for k in kids if k is not only and k['n'] == 'Fill'] + only['kids'] + [k for k in kids if k is not only and k['n'] != 'Fill']
        return spec


NO = [0, 0]


def lineage(node):
    while node:
        yield node
        node = node.parent


def spills(node, inside):
    """A scrolled area whose content goes past its edges."""
    x, y, w, h = node.box
    return getattr(node, 'clips', False) and any(k['b'][0] < x - 1 or k['b'][1] < y - 1 or k['b'][0] + k['b'][2] > x + w + 1 or k['b'][1] + k['b'][3] > y + h + 1 for k in inside)


def place(out, node):
    """Remembers what the toolkit knows about resizing: does it take spare room, does it fill its line."""
    out['ax'] = [node.props.get('halign', 'fill') == 'fill', node.props.get('valign', 'fill') == 'fill']
    out['grow'] = [g if fills or out['t'] == 'T' and node.props.get('halign') == 'start' else 0 for g, fills in zip(node.grow, out['ax'])] if not node.shell else list(node.grow)
    return out


def plain(spec):
    return spec['t'] == 'F' and spec.get('l') and not any(spec.get(k) for k in ('f', 'k_', 'e', 'r', 'slot', 'show', 'clip', 'abs'))


def settle(spec):
    """Sizes of the children: FILL when they take the spare room, HUG when they are as big as their content, FIXED otherwise."""
    for kid in [*spec.get('kids', []), *(k for s in spec.get('slots', {}).values() for k in s)]:
        settle(kid)
    layout = spec.get('l')
    if not layout:
        return
    along, thick = (0, 1) if layout['d'] == 'H' else (1, 0)
    lead, tail, low, high = (3, 1, 0, 2) if layout['d'] == 'H' else (0, 2, 3, 1)
    inner = spec['b'][2 + thick] - layout['p'][low] - layout['p'][high]
    kids = [k for k in spec['kids'] if not k.get('abs')]
    room = sum(k['b'][2 + along] for k in kids)
    for kid in kids:
        size, grow, fills = ['FIXED', 'FIXED'], kid.get('grow', NO), kid.get('ax', [False, False])
        for axis in (0, 1):
            tight = kid['t'] == 'T' and axis == 0 and kid.get('hug') or kid['t'] == 'F' and kid.get('l') and hugs(kid, axis)
            if tight:
                size[axis] = 'HUG'
            if kid['t'] in 'TFI' and not (kid['t'] == 'T' and axis == 1):
                if axis == thick and not (tight and kid['t'] == 'T' and layout['c'] == 'CENTER') and -1.6 <= kid['b'][2 + axis] - inner <= 2.6 and fills[axis] and (kid['t'] != 'I' or axis == 0 or kid['c'] in STRETCHY):
                    size[axis] = 'FILL'
                elif axis == along and (grow[axis] and (not tight or room < spec['b'][2 + along] * .98 or len(kids) > 1) or len(kids) == 1 and not tight and (kid['t'] == 'T' or kid.get('l') and kid['b'][2 + axis] >= (spec['b'][2 + along] - layout['p'][lead] - layout['p'][tail]) * .9)):
                    size[axis] = 'FILL'
        kid['size'] = size
    growing = [k for k in kids if k['size'][along] == 'FILL']
    if len(growing) > 1 and max(k['b'][2 + along] for k in growing) - min(k['b'][2 + along] for k in growing) > 1.6:
        biggest = max(growing, key=lambda k: k['b'][2 + along])  # FILL shares the room equally: only the biggest takes it
        for kid in growing:
            if kid is not biggest and (kid['b'][2 + along] < biggest['b'][2 + along] - 1.6 or len(growing) > 2):
                kid['size'][along] = 'FIXED'
    if layout['d'] == 'H' and len(kids) == 2 and kids[0]['t'] == 'T' and kids[0]['size'][0] == 'FILL' and layout['g'] >= 10:
        layout['g'] -= 6  # Figma measures text a little wider: this keeps a tight label from being cut
    if len(kids) == 1 and layout['a'] == 'MIN' and not spec.get('clip') and abs(layout['p'][lead] - layout['p'][tail]) <= 1.6 and kids[0]['size'][along] != 'FILL' and layout['p'][lead]:
        layout['a'] = 'CENTER'  # a single centred child stays centred when the frame changes size


STRETCHY = {'Row', 'Group', 'Header Bar', 'Sidebar Row', 'Card', 'Menu Item'}


def trim(spec, hugging):
    """Empty space after the last child is not padding when the frame has its own width."""
    layout = spec.get('l')
    if layout and layout['c'] == 'CENTER' and len(spec['kids']) == 1 and spec['kids'][0].get('lead'):  # the page of an editor: more lines go below
        low, high = (0, 2) if layout['d'] == 'H' else (3, 1)
        layout['c'], layout['p'][high] = 'MIN', layout['p'][low]
    if layout and layout['a'] == 'MIN' and not hugging[0 if layout['d'] == 'H' else 1]:
        lead, tail = (3, 1) if layout['d'] == 'H' else (0, 2)
        way = 0 if layout['d'] == 'H' else 1
        if layout['p'][tail] > layout['p'][lead] + 8 and not any(k.get('size', ('', ''))[way] == 'FILL' for k in spec['kids'] if not k.get('abs')):
            layout['p'][tail] = layout['p'][lead]


def hugs(spec, axis):
    """Would the frame keep its size if it followed its content?"""
    if spec.get('clip'):
        return False
    kids = [k for k in spec['kids'] if not k.get('abs')]
    lead, tail = ((3, 1), (0, 2))[axis]
    own = max(k['b'][2 + axis] for k in kids if k['size'][axis] != 'FILL') if any(k['size'][axis] != 'FILL' for k in kids) else 0
    if axis == (0 if spec['l']['d'] == 'H' else 1):
        if spec['l']['a'] == 'SPACE_BETWEEN':
            return False
        return all(k['size'][axis] != 'FILL' for k in kids) and spec['l']['p'][tail] <= spec['l']['p'][lead] + 8
    return own >= max(k['b'][2 + axis] for k in kids) - 1.6 and spec['l']['p'][tail] <= spec['l']['p'][lead] + 8


def look(spec):
    """What an instance may have to change: background, corners, colour of text and icons."""
    first, todo = {}, [spec]
    while todo:
        n = todo.pop(0)
        if n['t'] in 'TV' and n.get('f'):
            first.setdefault(n['t'], n['f'])
            if n['t'] == 'T' and 's' not in first:
                first['s'] = n['s']
        todo = n.get('kids', []) + todo
    ends, todo = [], [spec]
    while todo:
        n = todo.pop()
        todo += n.get('kids', [])
        ends += [(n['b'][0], n['b'][0] + n['b'][2])] * (n['t'] in 'TV')
    left = ends and spec['b'][0] + spec['b'][2] - max(e for _, e in ends) > min(s for s, _ in ends) - spec['b'][0] + 24
    return {'f': spec.get('f'), 'r': spec.get('r'), **first, **({'a': 'MIN'} if left else {})}  # s: letters, a: starts at the left


def style(t):
    """[family, size, weight], with fonts that Figma has."""
    return {'C059': 'PT Serif', 'DejaVu Sans': 'Noto Sans'}.get(t['font'], t['font']), round(t['size'], 1), t['weight']


def lines(t, room):
    """In how many lines the words would go."""
    layout = _layout(t)
    layout.set_width(round(room * Pango.SCALE))
    return layout.get_line_count()


def width(t):
    """How long the words would be if they were not cut."""
    return _layout(t).get_pixel_size()[0]


def _layout(t):
    layout = PangoCairo.create_layout(CONTEXT)
    font = Pango.FontDescription(t['font'])
    font.set_absolute_size(t['size'] * Pango.SCALE)
    font.set_weight(t['weight'])
    layout.set_font_description(font)
    layout.set_text(t['v'], -1)
    return layout


def LINE(size):
    return round(size * 1.227)


def tidy(n):
    n = round(n, 2)
    return int(n) if n == int(n) else n


def label(node):
    names = {'box': 'Box', 'headerbar': 'Header Bar', 'list': 'List', 'row': 'Row', 'scrolledwindow': 'Scroll Area', 'contents': 'Contents', 'viewport': 'Viewport', 'button': 'Button', 'window': 'Window'}
    if node.css in names:
        return names[node.css]
    name = node.type.replace('Adw', '').replace('Gtk', '').strip('_') or 'Frame'
    return ''.join(' ' + c if c.isupper() and i and not name[i - 1].isupper() else c for i, c in enumerate(name))


def flow(box, kids, pull=None):
    """The auto-layout that reproduces these positions, or None: {'d', 'g', 'p': [top, right, bottom, left], 'a', 'c', 'order': [children]}."""
    kids = [k for k in kids if not k.get('abs')]
    if not kids:
        return None
    for way in 'HV':
        if made := _line(box, kids, way, pull):
            return made
    rows = []  # a grid: lines of children, one above the other
    for kid in sorted(kids, key=lambda k: k['b'][1] + k['b'][3] / 2):
        if rows and kid['b'][1] + kid['b'][3] / 2 < max(k['b'][1] + k['b'][3] for k in rows[-1]):
            rows[-1].append(kid)
        else:
            rows.append([kid])
    if len(rows) > 1 and max(map(len, rows)) > 1:
        rows = [r[0] if len(r) == 1 else _group(r, 'H') for r in rows]
        if all(rows):
            return _line(box, rows, 'V', pull)
    return None


def _line(box, kids, way, pull):
    x, y, w, h = box
    at, size, across, thick = (0, 2, 1, 3) if way == 'H' else (1, 3, 0, 2)
    axis = 0 if way == 'H' else 1
    row = sorted(kids, key=lambda k: k['b'][at])
    for one, two in zip(row, row[1:]):  # a stretchy label takes the hole after it
        hole = two['b'][at] - one['b'][at] - one['b'][size]
        if way == 'H' and one['t'] == 'T' and one.get('hug') and one.get('grow', NO)[0] and hole > 12:
            one['b'][2] += hole - 12
            one['hug'] = False
    between = False
    while True:
        gaps = [b['b'][at] - a['b'][at] - a['b'][size] for a, b in zip(row, row[1:])]
        if any(g < -1 for g in gaps):
            return None
        if not gaps or max(gaps) - min(gaps) <= 1.6:
            break
        wide = [i for i, g in enumerate(gaps) if g > min(gaps) + 1.6]
        if len(wide) == 1 and row[wide[0]]['t'] in ('TF' if way == 'H' else 'F') and row[wide[0]].get('grow', NO)[axis]:
            gaps = [g for i, g in enumerate(gaps) if i not in wide]  # the one before the hole takes the room
            break
        runs = [[row[0]]]
        for kid, gap in zip(row[1:], gaps):
            if gap <= min(gaps) + 1.6:
                runs[-1].append(kid)
            else:
                runs.append([kid])
        row = [r[0] if len(r) == 1 else _group(r, way) for r in runs]
        if any(r is None for r in row):
            return None
    near, far = min(k['b'][across] for k in row), max(k['b'][across] + k['b'][thick] for k in row)
    lead, tail = row[0]['b'][at] - box[at], box[at] + box[size] - row[-1]['b'][at] - row[-1]['b'][size]
    low, high = near - box[across], box[across] + box[thick] - far
    if min(lead, tail, low, high) < -1.6:
        return None
    if len(row) == 2 and way == 'H' and min(lead, tail) <= 16 and gaps[0] > 60 and not any(k.get('grow', NO)[0] for k in row):
        between = True
    span = far - near

    def fits(k, c):
        return {'C': abs((k['b'][across] - near) * 2 + k['b'][thick] - span) <= 2.1, 'A': abs(k['b'][across] - near) <= 1.1, 'B': abs(k['b'][across] + k['b'][thick] - far) <= 1.1}[c]
    cross = next((c for c in ('CAB' if way == 'H' else 'ACB') if all(fits(k, c) for k in row)), None)
    if not cross:
        return None
    pads = [low, tail, high, lead] if way == 'H' else [lead, high, tail, low]
    if pull:
        pads[3 if way == 'H' else 0] = 0
    return {'d': way, 'g': tidy(round(sum(gaps) / len(gaps))) if gaps and not between else 0, 'p': [max(0, tidy(round(p))) for p in pads],
            'a': pull or ('SPACE_BETWEEN' if between else 'MIN'), 'c': {'C': 'CENTER', 'A': 'MIN', 'B': 'MAX'}[cross], 'order': row}


def _group(kids, way):
    """Neighbours that sit closer to each other than to the rest become a frame of their own."""
    x, y = min(k['b'][0] for k in kids), min(k['b'][1] for k in kids)
    box = [x, y, max(k['b'][0] + k['b'][2] for k in kids) - x, max(k['b'][1] + k['b'][3] for k in kids) - y]
    layout = _line(box, kids, way, None)
    if not layout:
        return None
    out = {'t': 'F', 'n': 'Group', 'b': box, 'grow': [max(k.get('grow', NO)[i] for k in kids) for i in (0, 1)], 'ax': [any(k.get('ax', NO)[i] for k in kids) for i in (0, 1)]}
    out['kids'] = layout.pop('order')
    out['l'] = layout
    return out
