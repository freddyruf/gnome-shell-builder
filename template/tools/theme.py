"""Colours: one table of names, shared by Figma, the Shell stylesheet and the GTK themes.

design/tokens.json is what the design says; design/ubuntu.json is what Ubuntu ships and never changes.

    python3 tools/theme.py changed        names whose value differs from Ubuntu's
    python3 tools/theme.py set shell/accent=#1f5fa8 shell/menu=#ffffff/#1f2a36      one colour, or light/dark; the other lines stay as they are
    python3 tools/theme.py import         rewrites shell/css from the installed Yaru theme (only to follow a new Ubuntu)"""
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
YARU = '/usr/share/gnome-shell/theme/Yaru/gnome-shell-theme.gresource'
SCHEMES = ('light', 'dark')
# In the stylesheet: var(--shell-menu), and light-dark(a, b) where the two schemes need different formulas.
START = re.compile(r'(?:st-(?:mix|lighten|darken|transparentize)|rgba?|light-dark)\(|#[0-9a-fA-F]{3,8}\b|-st-accent(?:-fg)?-color|\b(?:white|black|transparent|whitesmoke)\b')


def tokens(name='tokens'):
    return json.loads((ROOT / f'design/{name}.json').read_text())


def changed():
    stock = tokens('ubuntu')
    return {n: v for n, v in tokens().items() if v != stock.get(n)}


def css_name(token):
    return '--' + token.replace('/', '-')


def css_colour(value):
    """#rrggbbaa → what St and GTK both read."""
    r, g, b, a = (int(value[i:i + 2], 16) for i in (1, 3, 5, 7)) if len(value) == 9 else (*(int(value[i:i + 2], 16) for i in (1, 3, 5)), 255)
    return f'#{r:02x}{g:02x}{b:02x}' if a == 255 else f'rgba({r}, {g}, {b}, {round(a / 255, 3):g})'


def closing(text, start):
    """Where the bracket opened at `start` closes."""
    depth = 0
    for i in range(start, len(text)):
        depth += (text[i] == '(') - (text[i] == ')')
        if not depth:
            return i
    raise ValueError(f'unclosed bracket: {text[start:start + 60]}')


def split_arguments(text):
    parts, depth = [''], 0
    for c in text:
        depth += (c == '(') - (c == ')')
        if c == ',' and not depth:
            parts.append('')
        else:
            parts[-1] += c
    return [p.strip() for p in parts]


def resolve(css, scheme, values=None):
    """Plain CSS for one scheme: St knows neither variables nor light-dark()."""
    values, stock, side = values or tokens(), tokens('ubuntu'), SCHEMES.index(scheme)
    while (at := css.find('light-dark(')) >= 0:
        end = closing(css, at + len('light-dark'))
        css = css[:at] + split_arguments(css[at + len('light-dark('):end])[side] + css[end + 1:]
    # Unless the design picks its own accent, the one chosen in Settings applies.
    live = {n: a for n, a in (('shell/accent', '-st-accent-color'), ('shell/on-accent', '-st-accent-fg-color')) if values[n] == stock[n]}
    names = {css_name(n): live.get(n) or css_colour(v[side]) for n, v in values.items()}

    def value(match):
        if match[1] not in names:
            raise KeyError(f'{match[1]} is not in design/tokens.json')
        return names[match[1]]
    return re.sub(r'var\(\s*(--[\w-]+)\s*\)', value, css)


# GTK ------------------------------------------------------------------------------------------------------------------

# Token → the variables of libadwaita that hold the same colour.
ADWAITA = {'app/window': ['window-bg'], 'app/view': ['view-bg'], 'app/headerbar': ['headerbar-bg'], 'app/sidebar': ['sidebar-bg'], 'app/sidebar-secondary': ['secondary-sidebar-bg'],
           'app/card': ['card-bg'], 'app/dialog': ['dialog-bg'], 'app/popover': ['popover-bg'], 'app/thumbnail': ['thumbnail-bg'], 'app/toggle-on': ['active-toggle-bg'],
           'text/primary': [f'{area}-fg' for area in ('window', 'view', 'headerbar', 'card', 'dialog', 'popover', 'thumbnail', 'secondary-sidebar', 'overview')],
           'text/sidebar': ['sidebar-fg'], 'accent/fill': ['accent-bg'], 'accent/on': ['accent-fg'], 'accent/text': ['accent'], 'danger/fill': ['destructive-bg', 'error-bg'],
           'text/danger': ['destructive', 'error'], 'success/fill': ['success-bg'], 'warning/fill': ['warning-bg']}


def gtk4_css(rules):
    """The tokens as variables, the ones the design changed also as libadwaita's, then the project's own rules."""
    different = changed()
    blocks = []
    for side in (0, 1):
        lines = [f'{css_name(n)}: {css_colour(v[side])};' for n, v in tokens().items() if not n.startswith('shell/')]
        lines += [f'--{variable}-color: var({css_name(n)});' for n, variables in ADWAITA.items() if n in different for variable in variables]
        blocks.append(':root {\n  ' + '\n  '.join(lines) + '\n}\n')
    return f'{blocks[0]}@media (prefers-color-scheme: dark) {{\n{blocks[1]}}}\n\n{rules}'


def same(text):
    """Any way of writing a colour → (r, g, b, a), to compare two of them."""
    text = {'white': '#ffffff', 'black': '#000000'}.get(text, text)
    if text.startswith('#'):
        text = '#' + ''.join(c * 2 for c in text[1:]) if len(text) < 6 else text
        return tuple(int(text[i:i + 2], 16) for i in range(1, len(text), 2)) + ((255,) if len(text) == 7 else ())
    parts = [float(p) for p in re.findall(r'[\d.]+', text)]
    return (*map(round, parts[:3]), round(parts[3] * 255) if len(parts) > 3 else 255)


GTK3_COLOUR = re.compile(r'#[0-9a-fA-F]{3,8}\b|rgba?\([\d., ]+\)|\b(?:white|black)\b')


def gtk3_css(css, rules, side):
    """Ubuntu's GTK 3 theme, with the colours the design changed: backgrounds follow background tokens, text follows text tokens."""
    swap = {'background': {}, 'text': {}, 'border': {}}
    stock = tokens('ubuntu')
    for name, value in changed().items():
        if name in stock and not name.startswith('shell/'):
            group = name.split('/')[0]
            for kind in ('text', 'border') if group == 'accent' and name != 'accent/fill' else ('background', 'border') if group in ('accent', 'danger', 'success', 'warning') else (group if group in swap else 'background',):
                swap[kind].setdefault(same(stock[name][side]), css_colour(value[side]))

    def declaration(match):
        name, value = match[1], match[2]
        kind = 'text' if name in ('color', '-gtk-icon-palette', 'caret-color') or re.search('fg|text', name) else 'background' if re.search('background|bg|base', name) else 'border'
        return match[0].replace(value, GTK3_COLOUR.sub(lambda c: swap[kind].get(same(c[0]), c[0]), value))
    css = re.sub(r'([\w-]+)\s*:\s*([^;{}]+)(?=[;}])', declaration, css)
    css = re.sub(r'@define-color\s+(\w+)\s+([^;]+)', declaration, css)
    return css + '\n' + re.sub(r'#([a-z]+(?:-[\w]+)+)#', lambda m: css_colour({css_name(n)[2:]: v for n, v in tokens().items()}[m[1]][side]), rules)


def shell_css(scheme, values=None):
    sheets = sorted((ROOT / 'shell/css').glob('*.css'))
    return '\n'.join(resolve(f.read_text(), scheme, values) for f in sheets)


def high_contrast():
    """Ubuntu's own sheet, because the setting belongs to the person, plus the parts it does not know: those that the design adds, in black and white."""
    names = lambda text: set(re.findall(r'[.#][A-Za-z][\w-]*', text))
    stock = extract('Yaru/gnome-shell-high-contrast.css')
    known = names(' '.join(s for sheet in (stock, extract('Yaru/gnome-shell.css')) for s, *_ in declarations(sheet)))
    out = []
    for selectors, name, value, _ in declarations(shell_css('dark')):
        if name == 'box-shadow' and 'inset' not in value:
            continue
        for one in (s.strip() for s in selectors.split(',') if names(s) - known):
            on, near = re.search(r':(checked|selected|active)', one), re.search(r':(hover|focus)', one)
            ink = ('white' if on else '#404040' if near else 'black') if name.startswith('background') else 'black' if on and name == 'color' else 'white'
            mine = value
            for start, end in reversed(colours(value)):
                if not re.fullmatch(r'transparent|rgba\(.*,\s*0\)', value[start:end]):
                    mine = mine[:start] + ink + mine[end:]
            out.append(f'{one} {{ {name}: {mine}; }}')
    extra = ROOT / 'shell/high-contrast.css'
    return '\n'.join([stock, "/* The design's own parts. */", *out, extra.read_text() if extra.exists() else ''])


def without_effect():
    """What was edited in shell/css and does nothing: the Shell does not know it, or a later rule with the same selector sets it again.
    shortcut: a value with a colour in it is not checked, because Yaru writes colours without names; compare the pictures."""
    def beaten(css):
        last = {}
        for selectors, name, value, start in reversed(declarations(css)):
            for one in selectors.split(','):
                winner = last.setdefault((one.strip(), name), (value, start))
                if winner[0] != value and 'var(' not in value and '!important' not in value and not colours(value):
                    yield one.strip(), name, value, start, winner[1]
    yaru = extract('Yaru/gnome-shell.css')
    # A line that Ubuntu has, overridden by a later one, is not an edit that failed.
    stock = {(one.strip(), name, value) for selectors, name, value, _ in declarations(yaru) for one in selectors.split(',')}
    library = next(Path('/usr/lib/gnome-shell').glob('libst-*.so')).read_bytes()
    known = {name for _, name, _, _ in declarations(yaru)}
    css, starts = '', {}
    for file in sorted((ROOT / 'shell/css').glob('*.css')):
        starts[len(css)] = file.name
        css += file.read_text() + '\n'

    def sheet(at):
        return starts[max(s for s in starts if s <= at)]
    families = ('background-', 'border-', 'font-', 'margin-', 'padding-', 'text-', '-')
    unknown = [(start, selectors, name, value, 'the Shell knows no calc()' if 'calc(' in value else 'the Shell knows no such property') for selectors, name, value, start in declarations(css)
               if 'calc(' in value or name not in known and not name.startswith(families) and f'{name}\0'.encode() not in library]
    again = [(start, one, name, value, f'is set again in {sheet(later)}') for one, name, value, start, later in beaten(css) if (one, name, value) not in stock]
    return [f'No effect: {sheet(start)} {selector} {{ {name}: {value} }} {why}' for start, selector, name, value, why in sorted(unknown + again)]


# --- Reading Ubuntu's stylesheet --------------------------------------------------------------------------------------

# file → the comment that opens it in Yaru's stylesheet, in order: later rules win, so the order must stay.
AREAS = {'01-base': None, '02-login-and-lock': 'System Elements', '03-widgets': 'WIDGETS', '04-menus': 'Popovers/Menus', '05-date-menu': 'Date/Time Menu',
         '06-notifications': 'Message List', '07-dialogs': 'Modal Dialogs', '08-osd': 'OSD', '09-switchers': 'App Switcher', '10-panel': 'Top Bar',
         '11-quick-settings': '.quick-settings {', '12-overview': 'OVERVIEW', '13-keyboard': 'On-screen Keyboard', '14-looking-glass': 'Looking Glass',
         '15-login-and-lock': '.login-dialog,\n.unlock-dialog {', '16-dock': 'Default Ubuntu Dock styling', '17-ubuntu': 'Yaru Tweaks for GNOME Shell'}
# Colours that Yaru mixes others from.
BASE = {'light': {'#222222': 'text', 'white': 'menu', '#f2f2f2': 'dark-text', '#d4d4d4': 'submenu', '#3b3b3b': 'dark-entry', '#e5e5e5': 'entry'},
        'dark': {'white': 'text', '#ffffff': 'text', '#36363a': 'menu', '#424247': 'menu-item', '#47474c': 'card', '#f2f2f2': 'dark-text', '#222222': 'overview', '#56565c': 'submenu',
                 '#353535': 'dark-entry', '#48484c': 'entry'},
        'both': {'#2f2f2f': 'osd', '#373737': 'search-card', '-st-accent-color': 'accent', '-st-accent-fg-color': 'on-accent'}}


def colours(value):
    """(start, end) of every colour in a CSS value, functions included."""
    at, found = 0, []
    while m := START.search(value, at):
        end = closing(value, m.end() - 1) + 1 if m[0].endswith('(') else m.end()
        found.append((m.start(), end))
        at = end
    return found


def declarations(css):
    """[selector, property, value, start, end] of every declaration, with the place of the value in the text."""
    blank = re.sub(r'/\*.*?\*/', lambda m: re.sub(r'\S', ' ', m[0]), css, flags=re.S)
    out = []
    for rule in re.finditer(r'([^{}]+)\{([^{}]*)\}', blank):
        for d in re.finditer(r'([\w-]+)\s*:\s*([^;]+)', rule[2]):
            out.append([' '.join(rule[1].split()), d[1], css[rule.start(2) + d.start(2):rule.start(2) + d.end(2)].rstrip(), rule.start(2) + d.start(2)])
    return out


def measure(expressions):
    """The final colour of each expression, computed by the Shell itself in both schemes."""
    from desktop import Desktop
    out = {}
    with Desktop() as d:
        for scheme, setting in zip(SCHEMES, ('default', 'prefer-dark')):
            d.js(f"new Gio.Settings({{schema_id: 'org.gnome.desktop.interface'}}).set_string('color-scheme', '{setting}'); await sleep(500)")
            out[scheme] = d.js('''const w = new St.Widget(), out = {}; Main.uiGroup.add_child(w);
                for (const e of %s) { w.style = `background-color: ${e};`; const c = w.get_theme_node().get_background_color();
                    out[e] = '#' + [c.red, c.green, c.blue, c.alpha].map(v => v.toString(16).padStart(2, '0')).join(''); }
                w.destroy(); return out''' % json.dumps(sorted(expressions)))
    return out


def rename(value, scheme, selector):
    """The same formula, with the names of the colours it starts from."""
    names = BASE[scheme] | BASE['both'] | ({'#f2f2f2': 'menu-item'} if scheme == 'light' and '.popup-menu-item' in selector else {})
    for literal, name in names.items():
        value = re.sub(rf'(?<![\w-]){re.escape(literal)}(?![\w-])', f'var(--shell-{name})', value)
    rgb = {'rgba(34, 34, 34,': 'text', 'rgba(242, 242, 242,': 'dark-text'} | ({'rgba(255, 255, 255,': 'text'} if scheme == 'dark' else {})
    for literal, name in rgb.items():
        value = re.sub(re.escape(literal) + r'\s*([\d.]+)\)', lambda m, n=name: f'st-transparentize(var(--shell-{n}), {1 - float(m[1]):.3g})', value)
    return value


def convert(light, dark, measured, named):
    """Yaru's two stylesheets become one, written with names."""
    a, b = declarations(light), declarations(dark)
    twins = {}
    for op, i, j, k, m in difflib.SequenceMatcher(None, [(*x[:2],) for x in a], [(*x[:2],) for x in b], autojunk=False).get_opcodes():
        if op == 'equal':
            twins.update(zip(range(i, j), range(k, m)))
    out, at = [], 0
    for i, (selector, name, value, start) in enumerate(a):
        other = b[twins[i]][2] if i in twins else value
        mine, theirs = colours(value), colours(other)
        if len(mine) != len(theirs):
            new = f'light-dark({value}, {other})'
        else:
            new, end = '', 0
            for (s, e), (s2, e2) in zip(mine, theirs):
                x, y = value[s:e], other[s2:e2]
                pair = (measured['light'][x], measured['dark'][y])
                known = [n for n in named.get(pair, ()) if n[1] is None or re.search(n[1], selector)]
                if x == y == 'transparent':
                    word = x
                elif known:
                    word = f'var({css_name(max(known, key=lambda n: n[1] is not None)[0])})'
                else:
                    x, y = rename(x, 'light', selector), rename(y, 'dark', selector)
                    word = x if x == y else f'light-dark({x}, {y})'
                new, end = new + value[end:s] + word, e
            new += value[end:]
        out.append(light[at:start] + new)
        at = start + len(value)
    return ''.join(out) + light[at:]


def extract(name):
    return subprocess.run(['gresource', 'extract', YARU, f'/org/gnome/shell/theme/{name}'], check=True, capture_output=True, text=True).stdout


def import_yaru():
    sheets = extract('Yaru/gnome-shell.css'), extract('Yaru/gnome-shell-dark.css')
    named = {}
    for name, (light, dark) in tokens('ubuntu').items():
        if name.startswith('shell/'):
            named.setdefault((light, dark), []).append((name, HINTS.get(name)))
    every = {value[s:e] for sheet in sheets for _, _, value, _ in declarations(sheet) for s, e in colours(value)}
    css = convert(*sheets, measure(every), named)
    marks, at = [], 0
    for area, title in AREAS.items():
        if title:
            at = css.index(title if title.startswith('.') else f'/* {title}', at)
        marks.append(at)
    header = css[css.index('/* Copyright'):css.index('*/', css.index('/* Copyright')) + 2]
    folder = ROOT / 'shell/css'
    for old in folder.glob('*.css'):
        old.unlink()
    for (area, _), start, end in zip(AREAS.items(), marks, [*marks[1:], len(css)]):
        text = css[start:end].strip()
        if start == 0:
            text = text[text.index(header) + len(header):].strip()
        (folder / f'{area}.css').write_text(('/* From Yaru, the Ubuntu theme. Copyright Canonical Ltd., Red Hat Inc., Intel Corporation. GPL-3.0-or-later. */\n\n' if not start else '') + text + '\n')


# Two names, one colour: the selector tells them apart.
HINTS = {'shell/panel': r'#panel', 'shell/panel-text': r'#panel', 'shell/panel-hover': r'#panel', 'shell/panel-pressed': r'#panel', 'shell/panel-pressed-hover': r'#panel',
         'shell/on-dark': r'^(?!.*(:focus|keyboard-brightness|toggle-switch|monitor-label|break-countdown|window-selector-check))'
                          r'.*(LookingGlass|lg-|screenshot-ui|switcher|osd-window|-label|caption|keyboard-key|word-suggestions|flashspot|#panel|web-login|progress-bar|number-overlay)',
         'shell/dock': r'dash', 'shell/calendar': r'calendar', 'shell/dialog': r'\.(modal|run)-dialog'}

if __name__ == '__main__':
    match sys.argv[1:]:
        case ['changed']:
            print('\n'.join(f'{n}: {" / ".join(v)}' for n, v in changed().items()) or 'Nothing: this is Ubuntu as it ships.')
        case ['set', first, *more]:
            file = ROOT / 'design/tokens.json'
            text = file.read_text()
            for name, _, value in (one.partition('=') for one in (first, *more)):
                both = [v.lower() + 'ff' * (len(v) == 7) for v in (value.split('/') * 2)[:2]]
                if not all(re.fullmatch('#[0-9a-f]{8}', v) for v in both):
                    sys.exit(f'{name}: {value} is not #rrggbb, #rrggbbaa or light/dark')
                text, found = re.subn(rf'^(  "{re.escape(name)}": )\[.*?\]', rf'\1{json.dumps(both)}', text, flags=re.M)
                if not found:
                    sys.exit(f'{name} is not in design/tokens.json')
            file.write_text(text)
        case ['import']:
            import_yaru()
        case _:
            sys.exit(__doc__)
