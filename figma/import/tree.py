"""Turns what the capture tools read (GTK 4, GTK 3, the Shell) into one simple tree, with light and dark side by side.

A node: type, css, cls, state, box (absolute), fills [(pair, box, radius)], border (widths, pair, radius), shadows, text, icon, picture, kids, props."""
import sys
from pathlib import Path
from xml.etree import ElementTree

from spec import LINE, width
from tokens import fade

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1] / 'capture'), str(HERE.parents[2] / 'template/tools')]
from shell import themed  # noqa: E402

BUILTIN = {'check': 'asset:check-symbolic', 'radio': 'asset:bullet-symbolic', 'arrow': 'pan-down-symbolic', 'expander': 'pan-end-symbolic'}
ARROWS = {'right': 'go-next-symbolic', 'left': 'go-previous-symbolic', 'up': 'pan-up-symbolic'}
BEYOND = 12  # how many rows below the visible part of a list are kept


class Node:
    def __init__(self, **k):
        self.type = self.css = ''
        self.cls, self.state, self.kids, self.fills, self.shadows = [], [], [], [], []
        self.border = self.text = self.icon = self.picture = None
        self.props, self.parent, self.pull = {}, None, None
        self.grow = [0, 0]
        self.shell = False
        self.__dict__.update(k)

    def __iter__(self):
        yield self
        for kid in self.kids:
            yield from kid

    def matches(self, selector):
        """'button.flat', 'row', '.title' or 'box.start'."""
        css, *classes = selector.split('.')
        return (not css or css == self.css) and all(c in self.cls for c in classes)

    def find(self, selector):
        return next((n for n in self if n.matches(selector)), None)

    def all(self, selector):
        return [n for n in self if n.matches(selector)]

    @property
    def paints(self):
        return bool(self.fills or self.border or self.shadows)


def whole(runs, lines, said):
    """The pieces of a label, counted in characters: lines end with a space or a new line that nobody draws. None when they do not add up."""
    at = 0
    for i, run in enumerate(runs):
        many = run[0]
        while i and lines[i] - lines[i - 1] > 2 and at < len(said) and said[at] in ' \n':
            runs[i - 1][0] += 1
            at += 1
        at += many
    return runs if at == len(said) else None


def _near(a, b, tolerance=1.01):
    return all(abs(x - y) <= tolerance for x, y in zip(a, b))


def _lifted(dump, alpha):
    """The same widget without its own transparency."""
    return dump | {'paint': [p | {'alpha': min(1, p.get('alpha', 1) / alpha)} for p in dump.get('paint', [])], 'kids': [_lifted(k, alpha) for k in dump.get('kids', [])]}


def gtk4(light, dark=None, parent=None):
    """`dark` has the same shape. When it does not, the light colours stand for both."""
    dark = dark or light
    veil = next((p['alpha'] for p in light.get('paint', []) if p['k'] == 'fill' and p.get('alpha', 1) < 1 and p['color'][7:] == 'ff'), 1) if 'icon-name' not in light else 1
    if veil < 1:  # a coloured button fades as a whole, not colour by colour
        light, dark = _lifted(light, veil), _lifted(dark, veil)
    same = len(light.get('paint', [])) == len(dark.get('paint', []))
    node = Node(type=light['type'], css=light['css'], cls=light.get('cls', []), state=light.get('state', []), box=light['box'], parent=parent, grow=light.get('grow', [0, 0]),
                props={k: v for k, v in light.items() if k not in ('paint', 'kids', 'box', 'cls', 'state', 'type', 'css')})
    node.opacity = veil
    paints = list(zip(light.get('paint', []), dark.get('paint', []) if same else light.get('paint', [])))
    masked = any(a['k'] in ('mask', 'matrix', 'path', 'stroke') for a, _ in paints)
    for a, b in paints:
        alpha, clip = a.get('alpha', 1), a.get('clip')
        pair = (fade(a['color'], alpha), fade(b.get('color', a['color']), b.get('alpha', 1))) if 'color' in a else None
        kind = a['k']
        if kind == 'fill' and (not masked or clip or a['box'][2] > 40) and not (masked and _near(a['box'], _icon_box(paints))):
            radius = clip[4] if clip and _near(clip[:4], a['box'], 1.5) else 0
            node.fills.append((pair, a['box'], radius))
        elif kind == 'border':
            w = a['widths']
            if any(w):
                i = max(range(4), key=lambda n: w[n])
                node.border = (w, (fade(a['colors'][i], alpha), fade(b.get('colors', a['colors'])[i], b.get('alpha', 1))), a['radius'])
        elif kind == 'inset' and not a['blur'] and a['spread']:
            node.border = ([a['spread']] * 4, pair, a['radius'])
        elif kind == 'inset':
            node.shadows.append((pair, a['dx'], a['dy'], a['blur'], a['spread'], a['radius'], 1))
        elif kind == 'gradient':
            (x, y, w, h), at = a['box'], a['at']
            stops = [[o, fade(c, alpha)] for o, c in a['stops']]
            node.fills.append(({'g': stops, 'at': [round((at[0] - x) / w, 3), round((at[1] - y) / h, 3), round((at[2] - x) / w, 3), round((at[3] - y) / h, 3)]}, a['box'], clip[4] if clip else 0))
        elif kind == 'shadow' and not a['blur'] and a['spread'] >= 2 and pair[0][7:] == 'ff' and not (a['dx'] or a['dy']):  # a ring around what is selected
            node.border = ([a['spread']] * 4, pair, a['radius'], 'OUTSIDE')
        elif kind == 'shadow':
            node.shadows.append((pair, a['dx'], a['dy'], a['blur'], a['spread'], a['radius'], 0))
        elif kind == 'text' and node.text:
            words.append((a, pair))
        elif kind == 'text':
            words = [(a, pair)]
            node.text = {'v': light.get('text') or light.get('label') or '', 'font': a['font'], 'size': a['size'], 'weight': a['weight'], 'italic': a.get('italic', False), 'pair': pair, 'at': a['at'],
                         'lines': light.get('lines', 1), 'ink': light.get('ink'), 'xalign': light.get('xalign', 0)}
        elif kind in ('texture', 'cairo') and not masked:
            node.picture = a['box']
    if node.text and len(words) > 1 and node.css != 'textview':  # a label of many pieces: most of its letters decide the style, some may be bold
        main, ink = max(words, key=lambda w: w[0]['glyphs'] * (w[0]['color'][7:] != '00'))
        node.text |= {k: main[k] for k in ('size', 'weight')}
        other = [pair if node.css == 'label' and pair != ink and pair[0][7:] != '00' else 0 for _, pair in words]
        if node.text['lines'] > 1 and node.text['ink'] and node.text['ink'][1] / node.text['lines'] > LINE(node.text['size']) + .7:
            node.text['lead'] = round(node.text['ink'][1] / node.text['lines'], 2)
        lines = [f[1] for f in node.fills if f[1][3] < 2.5]  # under the links
        runs = [[a['glyphs'], a['weight'], pair, int(any(abs(x - a['at'][0]) < 1 and 0 < y - a['at'][1] < 5 for x, y, *_ in lines)), a['size']] for (a, _), pair in zip(words, other)]
        if len({(a['weight'], a['size']) for a, _ in words}) > 1 or any(other):
            node.text['runs'] = whole(runs, [a['at'][1] for a, _ in words], node.text['v'].strip('\u200e'))
            if any(other) and node.text['runs']:
                node.text['pair'] = ink
                node.fills = [f for f in node.fills if f[1] not in lines]
    if node.css == 'label' and node.text and len(words) == 1 and any(f[1][3] < 2.5 and f[1][2] > 8 for f in node.fills):
        node.text['under'], node.fills = 1, [f for f in node.fills if f[1][3] >= 2.5]
    if node.css == 'text' and node.text and len(words) > 1:  # the selection paints as much as it can, and only shows behind the words
        x, y = node.text['at']
        node.fills = [(pair, [x, y - node.text['size'] - 1, width(node.text), LINE(node.text['size']) + 2], 0) for pair, *_ in node.fills]
    if node.css == 'label':  # the text cursor
        node.fills = [f for f in node.fills if f[1][2] > 1]
    if node.css == 'slider' and node.fills and node.fills[0][1][0] < node.box[0] - 1:  # next to marks the handle is turned: round is close enough
        x, y, w, h = node.box
        node.box = [x + w / 2 - 10, y + h / 2 - 10, 20, 20]
        node.fills = [(node.fills[0][0], node.box, 10)]
        node.shadows = [(*s[:5], 10, *s[6:]) for s in node.shadows]
    if node.type == 'BaobabProgressCell' and len(node.kids) == 4:  # the same words twice, and the light ones only show on the bar
        node.kids[2].kids, node.kids[2].clips = [node.kids.pop()], True
        node.kids[2].kids[0].parent = node.kids[2]
    if node.css == 'lpimage':
        node.fills = []
    if node.text and not node.text['v']:  # words that the program draws by itself
        said, node.text = light.get('said', []), None
        if len(said) == len(words):
            ends = [a['at'][0] for a, _ in words[1:]] + [node.box[0] + node.box[2]]
            node.kids = [Node(type='Label', css='label', box=[a['at'][0], node.box[1], end - a['at'][0], node.box[3]], parent=node, props={'halign': 'fill'},
                              text={'v': v, 'font': a['font'], 'size': a['size'], 'weight': a['weight'], 'pair': pair, 'at': a['at'], 'lines': 1, 'ink': None, 'xalign': 0}) for v, (a, pair), end in zip(said, words, ends)]
            if masked or node.picture:
                node.kids.insert(0, Node(type='Image', css='image', box=_icon_box(paints), parent=node, picture=_icon_box(paints)))
            node.picture, node.fills = None, []
        else:
            node.picture, node.fills = node.box, []
        return node
    if light.get('icon-name') and [p['k'] for p in light.get('paint', [])[:2]] == ['mask', 'fill']:  # shapes seen through a mask: the first fill is the ink, as big as the icon
        ink = [next(p for p in d['paint'] if p['k'] == 'fill') for d in (light, dark)]
        node.icon, node.fills = {'name': first(light['icon-name']), 'box': ink[0]['box'], 'pair': tuple(fade(p['color'], p.get('alpha', 1)) for p in ink)}, []
    elif masked:
        box = _icon_box(paints)
        fill = next(((fade(a['color'], a.get('alpha', 1)), fade(b['color'], b.get('alpha', 1))) for a, b in paints if a['k'] == 'fill' and _near(a['box'], box)), None)
        if light.get('icon-name') and not any(a['k'] == 'texture' for a, _ in paints):  # drawn as a shape: the icon is the square around it
            shape = next(((a, b) for a, b in paints if a['k'] == 'fill' and 'clip' not in a), None)
            if shape:
                fill = tuple(fade(p['color'], p.get('alpha', 1)) for p in shape)
                side = max(light.get('pixel-size', 0), 0) or 16
                x, y, w, h = node.box
                box = [x + (w - side) / 2, y + (h - side) / 2, side, side]
                node.fills = [f for f in node.fills if f[1] != shape[0]['box']]
        if not fill:  # a coloured texture: the matrix offset is the colour
            m = next(((a, b) for a, b in paints if a['k'] == 'matrix'), None)
            if m:
                fill = tuple(fade('#' + ''.join(f'{round(max(0, min(1, v)) * 255):02x}' for v in p['offset'][:3]) + 'ff', p.get('alpha', 1)) for p in m)
        name = first(light.get('icon-name')) or BUILTIN.get(node.css) or 'pan-up-symbolic' * ('ascending' in node.cls)
        if parent and 'theme-selector' in parent.cls:
            name = 'object-select-symbolic'
        if node.css == 'arrow':
            name = next((icon for side, icon in ARROWS.items() if side in node.cls), name)
        if name == 'pan-end-symbolic' and 'checked' in node.state:
            name = 'pan-down-symbolic'
        if 'mixed' in node.state:
            name = 'asset:dash-symbolic'
        if not name:  # a drawing without a name
            node.picture, node.fills = box, []
        elif fill and fill[0][7:] != '00':
            node.icon = {'name': name, 'box': box, 'pair': fill}
    elif node.picture and light.get('icon-name'):
        node.icon = {'name': first(light['icon-name']), 'box': node.picture, 'pair': None}
        node.picture = None
    if node.css == 'textview' and any(a['k'] == 'text' for a, _ in paints):
        words = [(a, b) for a, b in paints if a['k'] == 'text']
        lines = [t for t in light.get('text', '').rstrip('\n').split('\n')]
        if len({a['color'] for a, _ in words}) == 1 and len(words) <= len(lines):
            a, b = words[0]
            size = a['size']
            heights = sorted({round(w['at'][1], 1) for w, _ in words})
            lead = min((b - a for a, b in zip(heights, heights[1:]) if b - a > size), default=0)
            top = heights[0]
            left = min(w['at'][0] for w, _ in words)
            node.text = {'v': '\n'.join(lines), 'font': a['font'], 'size': a['size'], 'weight': a['weight'], 'pair': (a['color'], b.get('color', a['color'])), 'at': [left, top], 'lines': len(lines), 'lead': lead,
                         'box': [left, top - a['size'] * .94 - max(0, lead - a['size'] * 1.227) / 2, node.box[2] - 2 * (left - node.box[0]), 0], 'xalign': 0}
        else:  # many colours, or drawn: a picture
            node.text, node.picture, node.fills, node.icon = None, node.box, [], None
            return node
    if node.css == 'spinner':  # it turns: one moment of it
        node.picture, node.icon, node.fills = node.box, None, []
        return node
    ka, kb = light.get('kids', []), dark.get('kids', [])
    if len(ka) != len(kb):
        kb = ka
    node.kids = [gtk4(a, b, node) for a, b in zip(ka, kb)]
    if node.css == 'row' and (header := node.find('box.header')) and not header.find('box.prefixes'):  # an icon that is not in the usual box
        header.kids = [Node(type='Box', css='box', cls=['prefixes'], box=list(k.box), parent=header, kids=[k]) if k.css == 'image' and k.icon else k for k in header.kids]
    if node.type == 'CenterBox' and len(node.kids) == 3 and node.box[2] > node.box[3]:
        _spread(*node.kids)
    if node.type == 'WindowTitle':  # as wide as its words, so that it stays centred when they change
        for words in node.all('label'):
            if words.text and words.text.get('ink'):
                x, y, w, h = words.box
                words.box = [x + (w - words.text['ink'][0]) / 2, y, words.text['ink'][0], h]
    if node.type in ('AdwTab', 'Banner') and (title := node.find('label')) and title.text:
        button = node.find('button')
        margin = node.box[0] + node.box[2] - button.box[0] + 6 if button else 12
        wide = [node.box[0] + margin, title.box[1], node.box[2] - 2 * margin, title.box[3]]
        if wide[0] <= title.box[0]:
            while title is not node:
                title.box, title.grow, title.props['halign'], title.props['xalign'] = wide, [1, 0], 'fill', .5
                if title.text:
                    title.text['xalign'] = .5
                if title.parent.box[2] >= node.box[2] - 1:
                    break
                title = title.parent
    return node


# Yaru's GTK 3 theme paints buttons with images of one colour, which GTK 3 does not tell. The light one comes from the screenshot, the dark one from here.
IMAGES = {'#ffffff': '#373737', '#f5f5f5': '#3c3c3c', '#d6d6d6': '#151515', '#c7c7c7': '#181818', '#fafafa': '#343434', '#e7e7e7': '#222222', '#fcfcfc': '#2a2a2a', '#ebebeb': '#2c2c2c', '#d1d1d1': '#1c1c1c',
          '#11a428': '#0d761d', '#d0172d': '#a21223', '#109b26': '#0c6d1a', '#12ad2a': '#0e7f1f', '#c7162b': '#991121', '#d9182f': '#ab1325', '#e95420': '#e95420'}
UNREADABLE = ('Scale', 'RBFadingImage', 'DrawingArea', 'CellView', 'TreeView', 'IconView', 'ProgressBar', 'LevelBar', 'Calendar', 'Switch', 'GtkIcon', 'Image', 'Spinner', 'CheckoutPane', 'Page', 'ColorSwatch')
WINDOW3 = [('#00000026', 14, 5), ('#0000001a', 5, 2)]
WINDOWS3 = ('window', 'dialog', 'messagedialog')
LINE3, VIEW3, ACCENT3, LINK3 = ('#c7c7c7ff', '#181818ff'), ('#ffffffff', '#272727ff'), ('#e95420ff', '#e95420ff'), ('#ba2501ff', '#ff7e43ff')


def sample(light, dark, shot, top=True):
    """Fills in what GTK 3 keeps for itself: colours, the edge of the window under its shadow, the tab in front. Changes the capture."""
    if top and light['css'] == 'popover':  # its arrow and its shadow are around it
        solid = shot.getchannel('A').point(lambda v: 255 * (v > 250))
        (_, y1, _, y2), (x1, _, x2, _) = solid.crop((shot.width // 5, 0, shot.width // 5 + 1, shot.height)).getbbox(), solid.crop((0, shot.height // 2, shot.width, shot.height // 2 + 1)).getbbox()
        light['box'] = dark['box'] = [x1, y1, x2 - x1, y2 - y1]
    for row in light.get('rows', []):
        for cell in row['cells']:
            if cell['cell'] == 'CellRendererPixbuf' and not cell.get('icon-name') and not cell.get('drawn'):  # a picture it does not tell about
                x, y, w, h = cell['box']
                cell['drawn'] = any(low != high for low, high in shot.convert('RGB').crop((x, y, x + w, y + h)).getextrema()) if w > 0 and h > 0 else False
    if top and light['css'] in WINDOWS3 and (edge := shot.getchannel('A').point(lambda v: 255 * (v > 250)).getbbox()):
        light['box'] = dark['box'] = [edge[0], edge[1], edge[2] - edge[0], edge[3] - edge[1]]
    for one, two in zip(light.get('paint', []), dark.get('paint', [])):
        if one['k'] == 'border' and one['colors'][0] == light.get('color', '#3d3d3dff'):  # "the colour of the text" is what GTK 3 says when it does not know
            one['colors'], two['colors'] = ['#c7c7c7ff'] * 4, ['#181818ff'] * 4
        if one['k'] != 'gradient' or 'color' in one:
            continue
        if 'titlebutton' in light.get('cls', []) and light['css'] == 'button':  # a round image, see-through
            one |= {'k': 'fill', 'color': '#3d3d3d1a'}
            two |= {'k': 'fill', 'color': '#f7f7f71a'}
            continue
        x, y, w, h = light['box']
        r, g, b, a = shot.getpixel((min(shot.width - 1, max(0, round(x + min(5, w / 2)))), min(shot.height - 1, max(0, round(y + h / 2)))))
        name, twin = min(IMAGES.items(), key=lambda i: max(abs(int(i[0][n:n + 2], 16) - v) for n, v in ((1, r), (3, g), (5, b))))
        off = max(abs(int(name[n:n + 2], 16) - v) for n, v in ((1, r), (3, g), (5, b)))
        colour = f'#{r:02x}{g:02x}{b:02x}ff'
        radius = next((p['radius'] for p in light['paint'] if p.get('radius')), 0)
        one |= {'k': 'fill', 'color': name + 'ff' if off < 4 else colour, 'radius': radius}
        two |= {'k': 'fill', 'color': twin + 'ff' if off < 4 else colour, 'radius': radius}
    x, y, w, h = light['box']
    if not any(light.get(k) for k in ('kids', 'rows', 'text', 'icon-name', 'label')) and light['css'] not in ('entry', 'separator', 'trough', 'slider', 'scrollbar') and w > 20 and h > 20:
        inside = shot.convert('RGB').crop((max(0, x + 3), max(0, y + 3), min(shot.width, x + w - 3), min(shot.height, y + h - 3)))
        light['drawn'] = min(inside.size) > 8 and any(high - low > 24 for low, high in inside.getextrema())  # a widget without parts that shows something: a drawing
    for a, b in zip(light.get('kids', []), dark.get('kids', [])):
        sample(a, b, shot, False)


def words3(parent, text, box, ink, font, weight=400, xalign=0):
    x, y, w, h = box
    return Node(type='Label', css='label', box=[x, y, w, h], parent=parent, props={'halign': 'fill', 'ellipsize': 'end'},
                text={'v': text, 'font': font['font'], 'size': font['size'], 'weight': 700 if weight > 500 else 400, 'pair': ink, 'lines': 1, 'ink': None, 'xalign': xalign, 'at': [x, y + h / 2 + font['size'] * .34]})


def cells3(node, light, dark):
    """The rows of a list, or what a combo box shows."""
    font, twins = light['font'], dark.get('rows', [])
    for row, twin in zip(light['rows'], twins if len(twins) == len(light['rows']) else light['rows']):
        whole = row['box']
        x, y, w, h = node.box
        whole = [max(x, whole[0]), max(y, whole[1]), min(x + w, whole[0] + whole[2]) - max(x, whole[0]), min(y + h, whole[1] + whole[3]) - max(y, whole[1])]
        if whole[3] < 4:
            continue
        line = Node(type='Row', css='row', box=whole, parent=node, state=['selected'] * row['selected'], keep=True)
        if row['selected']:
            line.fills = [((row['fill'], twin['fill']), whole, 0)]
        for cell, other in zip(row['cells'], twin['cells']):
            x, y, w, h = cell['box']
            if w < 2 or h < 4 or x + 2 > whole[0] + whole[2]:
                continue
            ink = cell['color'], other['color']
            if cell.get('text'):
                pad = cell.get('xpad', 2)
                if node.type == 'CellView' and cell is row['cells'][-1]:
                    w = whole[0] + whole[2] - x + pad
                said = cell['text'].split('\n')
                for i, words in enumerate(said):  # what is under the first line is small
                    line.kids.append(words3(line, words, [x + pad, y + h * i / len(said), min(w - 2 * pad, whole[0] + whole[2] - x - pad), h / len(said)], ink, font | {'size': round(font['size'] / (1.2 if i else 1), 2)}, cell.get('weight', 400), cell.get('xalign', 0)))
            elif cell.get('icon-name') or cell.get('drawn'):
                name, side = first(cell.get('icon-name', '')), min(cell.get('size') or 16, w, h)
                spot = [x + (w - side) * cell.get('xalign', .5), y + (h - side) / 2, side, side]
                line.kids.append(Node(type='Image', css='image', box=spot, parent=line, **({'icon': {'name': name, 'box': spot, 'pair': ink if name.endswith('symbolic') else None}} if name and not cell.get('drawn') else {'picture': spot})))
            elif cell['cell'] == 'CellRendererToggle':
                line.kids.append(mark3(line, 'radio' if cell.get('radio') else 'check', [x + (w - 16) / 2, y + (h - 16) / 2, 16, 16], ['checked'] * bool(cell.get('active'))))
        node.kids.append(line)


def runs3(markup, text):
    """[length, bold, link, small, big] for each piece of a label that has markup."""
    pieces = []

    def go(tag, bold, link, small, big):
        bold, link, small = bold or tag.tag == 'b' or tag.get('weight') == 'bold', link or tag.tag == 'a', small or tag.tag == 'small' or tag.get('size') == 'small'
        big = big or tag.get('size') in ('large', 'larger', 'x-large') or tag.tag == 'big'
        pieces.append((tag.text or '', bold, link, small, big))
        for kid in tag:
            go(kid, bold, link, small, big)
            pieces.append((kid.tail or '', bold, link, small, big))
    try:
        go(ElementTree.fromstring(f'<x>{markup}</x>'), *[False] * 4)
    except ElementTree.ParseError:
        return []
    return [(len(said), *how) for said, *how in pieces if said] if ''.join(p[0] for p in pieces) == text else []


def mark3(parent, css, box, state):
    raw = {'type': 'Mark', 'css': css, 'box': box, 'state': [s for s in state if s in ('checked', 'mixed', 'disabled')]}
    return gtk3(raw, raw, parent)


def gtk3(light, dark=None, parent=None):
    """GTK 3 tells the style of each widget but not what it draws: the marks of checks are added, lists and drawings are cut out of the screenshot."""
    dark = dark or light
    node = Node(type=light['type'], css=light['css'], cls=light.get('cls', []), state=light.get('state', []), box=light['box'], parent=parent, grow=light.get('grow', [0, 0]), raw=(light, dark),
                props={k: v for k, v in light.items() if k not in ('paint', 'kids', 'box', 'cls', 'state', 'type', 'css')})
    x, y, w, h = node.box
    if node.type == 'Mark':  # drawn by the theme with a picture
        on, off, round_ = {'checked', 'mixed'} & set(node.state), 'disabled' in node.state, 8 if node.css == 'radio' else 4
        node.fills = [((('#c7c7c7ff', '#4a4a4aff') if off else ACCENT3) if on else ('#fafafaff', '#2c2c2cff') if off else ('#ffffffff', '#373737ff'), node.box, round_)]
        if on:
            node.icon = {'name': 'classic:' + ('dash-symbolic' if 'mixed' in node.state else BUILTIN[node.css][6:]), 'box': [x + 1, y + 1, w - 2, h - 2], 'pair': ('#ffffffff', '#ffffffff')}
        else:
            node.border = ([1] * 4, ('#e1e1e1ff', '#181818ff') if off else LINE3, round_)
        return node
    ones, twos = light.get('paint', []), dark.get('paint', [])
    for a, b in zip(ones, twos if [p['k'] for p in twos] == [p['k'] for p in ones] else ones):
        if a['k'] == 'fill':
            node.fills = [((a['color'], b['color']), node.box, a.get('radius', 0))]  # an image covers the colour under it
        elif a['k'] == 'border' and any(a['widths']):
            i = max(range(4), key=lambda n: a['widths'][n])
            node.border = (a['widths'], (a['colors'][i], b['colors'][i]), a.get('radius', 0))
    if parent and 'linked' in parent.cls and node.border:  # buttons side by side share their corners
        row = [k['box'] for k in parent.raw[0].get('kids', []) if k['box'][2] > 1]
        left, right = (6 if node.box == row[0] else 0), (6 if node.box == row[-1] else 0)
        r = 6 if left and right else [left, right, right, left] if left or right else 0
        node.border = (*node.border[:2], r)
        node.fills = [(f[0], f[1], r) for f in node.fills]
    if node.type == 'SeparatorToolItem':
        node.fills = [(f[0], [x + w // 2, y + 4, 1, h - 8], 0) for f in node.fills]
    if node.css == 'separator' and min(w, h) > 1:  # with the room around it
        node.fills = [(f[0], [x, y + h // 2, w, 1] if w > h else [x + w // 2, y, 1, h], 0) for f in node.fills]
    if node.css == 'headerbar' and node.fills:
        node.fills = [(node.fills[0][0], node.box, [node.fills[0][2]] * 2 + [0, 0])]
    if 'titlebutton' in node.cls and node.css == 'button' and node.fills:
        node.fills = [(node.fills[0][0], [x + w / 2 - 12, y + h / 2 - 12, 24, 24], 12)]
    font = light.get('font')
    if font and node.css == 'entry' and not light.get('text'):
        light = light | {'text': light.get('placeholder-text', '')}
    if font and light.get('text', '').strip():
        markup, ink = light.get('label', ''), light.get('ink') or node.box
        lines = light.get('lines', 1)
        node.text = {'v': light['text'], 'font': font['font'], 'size': font['size'], 'weight': font['weight'],
                     'pair': (font['color'], dark.get('font', font)['color']), 'lines': lines, 'ink': ink[2:], 'xalign': light.get('xalign', 0)}
        node.text['at'] = [ink[0], ink[1] + ink[3] / lines * .76]
        node.text['pair'] = tuple(fade(c, light.get('faded', .55 if {'dim-label', 'subtitle'} & set(node.cls) else 1)) for c in node.text['pair'])
        if node.css == 'label' and lines == 1 and '<' not in markup and ink[3] < LINE(font['size']) - 1:  # made smaller by the program: only the room it takes tells
            node.text['size'] = round(font['size'] * ink[2] / width(node.text), 1)
        if '<' in markup and (pieces := runs3(markup, light['text'])):
            _, bold, link, small, big = max(pieces)
            node.text |= {'weight': 700 if bold else font['weight'], 'size': round(font['size'] / 1.2, 2) if small else round(font['size'] * 1.2, 2) if big else font['size']}
            if all(link for _, _, link, *_ in pieces):
                node.text |= {'pair': LINK3, 'under': 1}
            elif len({how for _, *how in map(tuple, pieces) for how in [tuple(how)]}) > 1:
                node.text['runs'] = [[n, 700 if bold else font['weight'], LINK3 if link else 0, int(link), round(font['size'] * (1.2 if big else 1 / 1.2 if small else 1), 2)] for n, bold, link, small, big in pieces]
        if node.css == 'spinbutton':
            node.text |= {'ink': None, 'at': [x + 10, y + h / 2 + 5], 'box': [x, y, w - 71, h]}
        if node.css == 'entry':
            node.text |= {'at': [x + (31 if light.get('primary-icon-name') else 9), y + h / 2 + 5], 'ink': None, 'xalign': 0}
    name = first(light.get('icon-name', ''))
    if node.type == 'GtkIcon' and node.css == 'arrow':
        name = 'pan-down-symbolic'
    if name and node.css not in ('entry', *WINDOWS3) and not light.get('kids'):
        if name == 'missing-image':  # an arrow that does not show
            return node
        own = node.type == 'Image' and light.get('icon-size') not in (1, 2, 4) and (w == h and w in (24, 32, 48) or min(w, h) in (64, 96, 128) or light.get('icon-size') == 6)
        side = light.get('pixel-size', 0) if light.get('pixel-size', 0) > 0 else min(w, h) if own else min(16, w, h)
        ink = light.get('color', '#3d3d3dff')
        node.icon = {'name': name, 'box': [x + (w - side) / 2, y + (h - side) / 2, side, side], 'pair': (ink, dark.get('color', '#f7f7f7ff')) if name.endswith('symbolic') else None}
        return node
    if light.get('rows'):
        node.text = None
        node.kids = [gtk3(a, b, node) for a, b in zip(light.get('kids', []), dark.get('kids', []))]  # the titles of the columns
        cells3(node, light, dark)
        node.clips = True
        return node
    if (node.type in UNREADABLE or light.get('drawn')) and w > 1 and h > 1:
        node.picture, node.fills, node.border, node.text = node.box, [], None, None
        return node
    if node.css == 'entry':
        for name, left in ((light.get('primary-icon-name'), x + 9), (light.get('secondary-icon-name'), x + w - 25)):
            if name:
                spot = [left, y + h / 2 - 8, 16, 16]
                node.kids.append(Node(type='Image', css='image', box=spot, parent=node, **({'icon': {'name': name, 'box': spot, 'pair': (font['color'], dark.get('font', font)['color'])}} if name.endswith('symbolic') else {'picture': spot})))
    if node.type == 'Expander' and node.text is None and node.kids == [] and light.get('label'):
        spot = [x, min([k['box'][1] for k in light.get('kids', [])] or [y]) + 1, 16, 16]
        node.kids.append(Node(type='Image', css='image', box=spot, parent=node, icon={'name': 'pan-down-symbolic' if light.get('open') else 'pan-end-symbolic', 'box': spot, 'pair': ('#3d3d3dff', '#f7f7f7ff')}))
    if light.get('role') in ('check', 'radio'):  # the items of a menu
        node.kids.append(mark3(node, light['role'], [x + w - 18, y + (h - 16) / 2, 16, 16], ['checked'] * bool(light.get('active')) + node.state))
    if light.get('way'):
        spot = [x + 2 if light['way'] == 'back' else x + w - 18, y + (h - 16) / 2, 16, 16]
        node.kids.append(Node(type='Image', css='image', box=spot, parent=node, icon={'name': 'pan-start-symbolic' if light['way'] == 'back' else 'pan-end-symbolic', 'box': spot, 'pair': ('#3d3d3dff', '#f7f7f7ff')}))
    if node.css in ('checkbutton', 'radiobutton'):
        mark, node.css = node.css.removesuffix('button'), 'checkbutton'
        node.kids.append(mark3(node, mark, [x + 4, y + (h - 16) / 2, 16, 16], node.state))
    if node.css == 'spinbutton' and w > 100:  # its two buttons are drawn
        for i, name in ((2, 'list-remove-symbolic'), (1, 'list-add-symbolic')):
            side, spot = [x + w - 35 * i, y + 1, 1, h - 2], [x + w - 35 * i + 10, y + h / 2 - 8, 16, 16]
            node.kids += [Node(type='Line', css='separator', box=side, parent=node, fills=[(('#e3e3e3ff', '#222222ff'), side, 0)]),
                          Node(type='Image', css='image', box=spot, parent=node, icon={'name': name, 'box': spot, 'pair': (font['color'], dark.get('font', font)['color'])})]
    ka, kb = light.get('kids', []), dark.get('kids', [])
    node.kids += [gtk3(a, b, node) for a, b in zip(ka, kb if len(ka) == len(kb) else ka)]
    if node.css == 'button' and not (parent and parent.type == 'TreeView') and [k for k in node if k.text or k.icon] == node.kids[:1] and node.kids[0].text:  # its words may take all of it
        node.kids[0].box = [x + 4, node.kids[0].box[1], w - 8, node.kids[0].box[3]]
    if node.type == 'Notebook' and light.get('tabs') == 'top' and len(node.kids) > 1:
        page, *tabs = node.kids
        edge = max(k.box[1] + k.box[3] for k in tabs) + 3
        area, line = [x + 1, edge + 1, w - 2, y + h - edge - 2], [x + 1, edge, w - 2, 1]
        node.kids.insert(0, Node(type='Page', css='page', box=area, parent=node, fills=[(VIEW3, area, 0)], keep=True, kids=[page]))
        node.kids.remove(page)
        page.parent = node.kids[0]
        node.kids.append(Node(type='Line', css='separator', box=line, parent=node, fills=[(LINE3, line, 0)]))
        if 0 <= light['page'] < len(tabs):
            a, _, long, _ = tabs[light['page']].box
            under = [a - 12, edge - 2, long + 24, 3]
            node.kids.append(Node(type='Line', css='separator', box=under, parent=node, fills=[(ACCENT3, under, 0)]))
    if node.type == 'Paned' and len(node.kids) == 2:
        one, two = node.kids[0].box, node.kids[1].box
        side = [two[0] - 1, y, 1, h] if 'horizontal' in node.cls else [x, two[1] - 1, w, 1]
        if one != two:
            node.kids.append(Node(type='Handle', css='separator', box=side, parent=node, fills=[(('#c7c7c7ff', '#181818ff'), side, 0)]))
    if not parent and node.css in WINDOWS3 and node.kids:
        node.fills = [(f[0], node.box, [15, 15, 0, 0]) for f in node.fills]
        node.shadows = [((c, c), 0, 0, blur, spread, 15, 0) for c, blur, spread in WINDOW3]
    return node


SHELL_CSS = {'Label': 'label', 'Icon': 'image', 'Button': 'button', 'ScrollView': 'scrolledwindow', 'Entry': 'entry', 'PasswordEntry': 'entry', 'TimeLabel': 'label', 'URLHighlighter': 'label'}
# texts that the style sheet centres: St does not tell where the words begin
CENTRED = {'calendar-month-label', 'calendar-day-heading', 'dialog-list-title', 'message-dialog-title', 'message-dialog-description', 'prompt-dialog-error-label', 'prompt-dialog-info-label', 'prompt-dialog-null-label',
           'caps-lock-warning-label', 'osd-monitor-label', 'window-caption', 'dash-label', 'unlock-dialog-clock-date', 'unlock-dialog-clock-hint', 'user-widget-label', 'overview-tile'}
VEILS = {'Lightbox': {'g': [[0, '#0000008a'], [1, '#000000d9']], 'at': 'radial'}, 'AppFolderDialog': ('#000000cc',) * 2}  # what they darken is a shader or an animation: measured on the screenshots
PICTURES = ('BackgroundActor', 'Clone', 'WindowActorWayland', 'WindowActorX11', 'Content')


def shell(light, dark=None, parent=None, at=(0, 0), alpha=1, ink=None):
    """The same for the Shell: `light` and `dark` come from the test desktop's describe()."""
    dark = dark or light
    x, y, w, h = light['box']
    box, alpha = [at[0] + x, at[1] + y, w, h], alpha * light.get('opacity', 1)
    a, b = light.get('style', {}), dark.get('style', {})
    node = Node(shell=True, type=light['type'], css=SHELL_CSS.get(light['type'], ''), cls=[*light.get('cls', '').split(), *([light['name']] if 'name' in light else [])], state=light.get('state', '').split(),
                box=box, parent=parent, grow=light.get('grow', [0, 0]), clips=light.get('clips', False),
                props={'halign': 'fill' if light.get('align', [0])[0] == 0 else 'center', 'valign': 'fill' if light.get('align', [0, 0])[1] == 0 else 'center'})
    ink = ((a['color'], b.get('color', a['color'])), a['font']) if 'color' in a else ink
    if 'quick-toggle-menu-button' in node.cls and parent:  # it stretches later than its box says
        h = box[3] = parent.kids[0].box[3]
    tile = node.type == 'Label' and next((p for p in above(node) if 'overview-tile' in p.cls), None)
    if tile:  # long names end with an ellipsis
        x, w = box[0], box[2] = tile.box[0] + 12, tile.box[2] - 24
        node.props['halign'] = 'fill'
    if 'quick-toggle-icon' in node.cls:
        y = box[1] = parent.box[1] + (parent.box[3] - h) / 2
    if {'quick-toggle-title', 'quick-toggle-subtitle'} & set(node.cls):  # cut when there is no more room
        w = box[2] = parent.box[2]
        node.props['halign'] = 'fill'

    def pair(one, two):
        return fade(one, alpha), fade(two or one, alpha)
    radius = a.get('radius', 0)
    if 'gradient' in a:
        way, *ends = a['gradient']
        node.fills.append(({'g': [[i, fade(c, alpha)] for i, c in enumerate(ends)], 'at': [0, 0, 0, 1] if way == 1 else [0, 0, 1, 0]}, box, radius))
    elif 'bg' in a or 'bg' in b:
        node.fills.append((pair(a.get('bg', '#00000000'), b.get('bg', '#00000000')), box, radius))
    if 'border' in a:
        node.border = ([a['border'][0]] * 4, pair(a['border'][1], b.get('border', a['border'])[1]), radius)
    if 'shadow' in a:
        dx, dy, blur, spread, colour, inset = a['shadow']
        both = pair(colour, b.get('shadow', a['shadow'])[4])
        if inset and spread >= min(w, h) / 2:  # the highlight of the panel buttons, inside a border that cannot be seen
            edge = 3 if 'panel-button' in node.cls else 0
            node.fills.append((both, [box[0] + edge, box[1] + edge, w - 2 * edge, h - 2 * edge], max(0, radius - edge)))
        elif inset and not blur and spread and not dx and not dy:
            node.border = ([spread] * 4, both, radius)
        elif both[0][7:] != '00' or both[1][7:] != '00':
            node.shadows.append((both, dx, dy, blur, spread, radius, int(inset)))
    if node.type in VEILS:
        node.fills.append((VEILS[node.type], box, 0))
    if a.get('image', '').startswith('calendar-today'):  # the dot of a day with events
        node.fills.append((pair(*ink[0]), [box[0] + w / 2 - 2, box[1] + h - 6, 4, 4], 2))
    elif 'WindowActor' in node.type or parent and (parent.type == 'UIWindowSelectorWindowContent' and node.type == 'Actor' or node.type == 'Clone' and parent.parent and parent.parent.type == 'WindowPreview'):
        edge = w * 25 / 910  # its box has room for the shadow, 25 pixels on each side of the 910
        shape = [box[0] + edge, box[1] + edge, w - 2 * edge, h - 2 * edge]
        asks = [both for both in zip(light.get('kids', []), dark.get('kids', [])) if both[0]['type'] == 'Dialog']  # what is attached to the window itself
        node.kids.append(Node(shell=True, type='Window', box=shape, parent=node, picture=shape, what='window'))
        if asks:
            node.kids.append(Node(shell=True, type='Shade', box=shape, parent=node, fills=[(('#0000004f',) * 2, shape, 12)]))
        node.kids += [shell(*both, node, box, alpha, ink) for both in asks]
        return node
    elif node.type in PICTURES or 'image' in a:
        node.picture = box
        node.what = {'BackgroundActor': 'wallpaper'}.get(node.type)
    elif 'dots' in light:  # drawn for a dock at the bottom, then turned: on Ubuntu they are on the left
        many, size, colour = light['dots']
        left, middle = parent.box[0], parent.box[1] + parent.box[3] / 2
        for i in range(many):
            node.fills.append((pair(colour, dark['dots'][2]), [left, middle + (3 * i - (3 * many - 1) / 2) * size, 2 * size, 2 * size], size))
        node.box = [left, middle - 6, 2 * size, 12]
    elif 'level' in light:
        level, other = light['level'], dark.get('level', light['level'])
        handle = level['handle'][0] if level['handle'] else 0
        top, length = box[1] + (h - level['height']) / 2, w - 2 * handle
        node.fills += [(pair(level['back'], other['back']), [box[0], top, w, level['height']], level['height'] / 2),
                       (pair(level['active'], other['active']), [box[0], top, max(level['height'], handle + length * level['value']), level['height']], level['height'] / 2)]
        if handle:
            node.fills.append((pair(level['handle'][1], other['handle'][1]), [box[0] + length * level['value'], box[1] + h / 2 - handle, 2 * handle, 2 * handle], handle))
    elif light.get('drawn') and (not parent or parent.type != 'BoxPointer'):
        node.picture = box
    if light.get('icon'):
        if 'message-source-icon' in node.cls or parent and 'icon-button' in parent.cls:  # -st-icon-style: symbolic
            light = light | {'icon': next((n for n in (light['icon'].removesuffix('-symbolic') + '-symbolic',) if n in themed()), light['icon'])}
        spot = next((k['box'] for k in light.get('kids', []) if k['box'][2] > 0), None)  # where the drawing itself is
        if not spot:
            side = min(light['size'] if light.get('size', 0) > 0 else w, w, h)
            spot = [(w - side) / 2, (h - side) / 2, side, side]
        node.icon = {'name': light['icon'], 'box': [box[0] + spot[0], box[1] + spot[1], *spot[2:]],
                     'pair': pair(*ink[0]) if light['icon'].endswith('symbolic') else None}
        return node
    ka, kb = light.get('kids', []), dark.get('kids', [])
    if [k['type'] for k in ka] != [k['type'] for k in kb]:
        kb = ka
    for one, two in zip(ka, kb):
        if one.get('opacity', 1) < .01:
            continue
        if one['type'] == 'Text' and one.get('text') and ink:
            font, size, weight = ink[1]
            left, top = box[0] + one['box'][0], box[1] + one['box'][1]
            width = one['ink'][0]
            slack = one['box'][2] - width
            text = {'v': one['text'], 'font': font.split(',')[0].strip(), 'size': size, 'weight': weight, 'pair': pair(*ink[0]), 'at': [left + one['at'][0], top + one['at'][1]],
                    'lines': one.get('lines', 1), 'ink': one['ink'], 'xalign': one['at'][0] / slack if slack > 1.5 else 0, 'box': [left, top, one['box'][2], one['box'][3]]}
            if CENTRED & {c for n in (node, parent, parent and parent.parent, parent and parent.parent and parent.parent.parent) if n for c in n.cls}:
                text |= {'xalign': .5, 'box': [box[0], top, w, one['box'][3]]}
            if len(ka) == 1:
                node.text = text
                if node.paints:  # a painted label: the words keep their own place inside it
                    node.text, inner = None, Node(shell=True, type='Label', css='label', box=text['box'], parent=node, text=text, grow=[0, 0])
                    node.kids.append(inner)
            else:
                node.kids.append(Node(shell=True, type='Label', css='text', box=text['box'], parent=node, text=text, grow=one.get('grow', [0, 0])))
        else:
            node.kids.append(shell(one, two, node, box, alpha, ink))
    if node.type == 'Panel' and len(node.kids) == 3:
        _spread(*node.kids)
    if node.type == 'BoxLayout' and node.kids and max(k.box[0] + k.box[2] for k in node.kids) > box[0] + w + 1 and parent and max(k.box[0] + k.box[2] for k in node.kids) <= parent.box[0] + parent.box[2] + 1:
        box[2] = max(k.box[0] + k.box[2] for k in node.kids) - box[0]
    if 'message-list' in node.cls and node.type == 'CalendarMessageList':
        line = [box[0] + w - 1, box[1], 1, h]
        node.kids.append(Node(shell=True, type='Line', box=line, parent=node, fills=[(('#22222226', '#ffffff26'), line, 0)]))
    if 'keyboardBox' in node.cls and node.kids:  # below the screen: the keyboard slides up out of it
        node.box = list(node.kids[0].box)
    if parent and parent.type == 'WorkspaceBackground':
        node.round = 30 * w / 1496
    if 'quick-toggle-menu-container' in node.cls and node.kids:  # everything under an open menu gets darker
        main = next((n for p in above(node) for n in p if 'quick-settings' in n.cls and n.fills), None)
        if main:
            node.kids.insert(0, Node(shell=True, type='Veil', box=main.box, parent=node, fills=[(('#00000066',) * 2, main.box, 17)]))
    return node


def above(node):
    while node := node.parent:
        yield node


def first(name):
    """An icon can be a list of names, best first: the one that Ubuntu draws."""
    if name and name.startswith('/'):  # an icon given as a file
        name = Path(name).stem
    if not name or 'GThemedIcon' not in name:
        name = {'system-processes': 'application-x-addon-symbolic'}.get(name, name)  # Resources draws a shape of its own under this name
        return name if not name or name in themed() or f'{name}-symbolic' not in themed() else f'{name}-symbolic'
    names = name.split()[2:]
    return next((n for n in names if n in themed()), names[0])


def prune(node, clip=None):
    """Drops what a scrolled area hides: other pages completely, and all but the next few rows of a long list."""
    if node.css in ('scrolledwindow', 'window', 'stack', 'dialog', 'sheet') or clip is None:
        node.clips = True
        x, y, w, h = node.box
        a, b, c, d = clip or (x, y, x + w, y + h)
        clip = (max(a, x), max(b, y), min(c, x + w), min(d, y + h))
    kept, below, tall = [], 0, node.box[1] + node.box[3] > clip[3] + 1
    for kid in node.kids:
        x, y, w, h = kid.box
        if (x >= clip[2] or x + w <= clip[0] or y + h <= clip[1]) and w and h:
            continue
        if y >= clip[3] and h:
            below += 1
            if below > BEYOND:
                continue
        prune(kid, clip)
        kept.append(kid)
    if tall and kept and not getattr(node, 'clips', False) and len(kept) < len(node.kids) or tall and any(getattr(k, 'cut', False) for k in kept):
        node.box[3] = max(k.box[1] + k.box[3] for k in kept) - node.box[1]  # a list ends with its last kept row
        node.cut = not getattr(node, 'clips', False)
    node.kids = kept
    return node


def _spread(start, middle, end):
    """Both sides take all the room around the middle: that keeps it centred when the window changes width."""
    if end.box[0] < middle.box[0]:
        start, end = end, start
    if middle.box[2] and (start.box[2] or end.box[2]):
        for side, x in ((start, start.box[0]), (end, middle.box[0] + middle.box[2])):
            side.keep = not side.box[2]
            if side.keep:
                side.box = [x if side is start else max(x, side.box[0]), middle.box[1], 0, middle.box[3]]
        right = end.box[0] + end.box[2]
        start.box = [start.box[0], start.box[1], middle.box[0] - start.box[0], start.box[3]]
        end.box = [middle.box[0] + middle.box[2], end.box[1], right - middle.box[0] - middle.box[2], end.box[3]]
        start.grow, end.grow, end.pull, middle.grow = [1, 0], [1, 0], 'MAX', [0, 0]


def _icon_box(paints):
    boxes = [a['box'] for a, _ in paints if a['k'] in ('mask', 'texture', 'path', 'stroke')]
    return boxes[-1] if boxes else [0, 0, 0, 0]


READ = {'gtk4': gtk4, 'gtk3': gtk3, 'shell': shell}
