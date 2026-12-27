"""The components of the template: what is editable in each one, and how to recognise it in a real window."""
from collections import Counter

from spec import _group, flow
from spec import look as look_of


def state(node, known):
    order = (('disabled', 'Disabled'), ('active', 'Pressed'), ('hover', 'Hover'), ('focus', 'Focus'))
    if node.css == 'entry' and node.border and 'Focus' in known and 'error' not in node.cls:  # the ring shows it, not always the state
        return 'Focus'
    return next((name for flag, name in order if flag in node.state and name in known), 'Normal')


def content(node, slots=()):
    """How many words, icons and pictures the widget shows, without what is in its slots."""
    if node in slots or min(node.box[2:]) < .5 and not node.shell:
        return Counter()
    return sum((content(kid, slots) for kid in node.kids), Counter(T=bool(node.text and node.text['v'].strip()), V=bool(node.icon), P=bool(node.picture)))


class Component:
    """`text`, `icon`, `show` and `slot` map a property name to the selector of the widget it controls."""

    def __init__(self, name, match, variant=None, text=None, icon=None, show=None, slot=None, line=None, page='Apps', toolkit='gtk4'):
        self.name, self.match, self.variant = name, match, variant or (lambda n: {})
        self.text, self.icon, self.show, self.slot = text or {}, icon or {}, show or {}, slot or {}
        self.page, self.toolkit, self.line = page, toolkit, line

    def pick(self, node, selectors, shows=None):
        """The first widget that matches: 'label.title', 'button label' (inside), 'label#1' (second one), or a list to try in order."""
        for selector in [selectors] if isinstance(selectors, str) else selectors:
            place, _, index = selector.partition('#')
            *inside, last = place.split()
            roots = [node]
            for step in inside:
                roots = [n for root in roots for n in root if n is not root and n.matches(step)]
            found = [n for root in roots for n in root if n.matches(last) and (n is not node or not inside)]
            if shows:
                found = [n for n in found if getattr(n, shows)]
            if len(found) > int(index or 0):
                return found[int(index or 0)]
        return None

    def mark(self, node):
        """Labels the editable parts of a tree that is about to become a main component."""
        for prop, selector in self.text.items():
            if found := self.pick(node, selector, 'text'):
                found.text_prop = prop
        for prop, selector in self.icon.items():
            if found := self.pick(node, selector, 'icon'):
                found.icon_prop = prop
        for prop, selector in self.show.items():
            if found := self.pick(node, selector):
                found.show = prop
        for prop, selector in self.slot.items():
            if found := self.pick(node, selector):
                found.slot = prop
        if self.line:
            node.line_prop = self.line

    def instance(self, composer, node):
        if not self.match(node):
            return None
        variant = self.variant(node)
        if variant is None:
            return None
        out = {'t': 'I', 'n': self.name, 'b': list(node.box), 'c': self.name, 'v': variant}
        props, wraps = {}, {}
        for prop, selector in self.text.items():
            if found := self.pick(node, selector, 'text'):
                props[prop] = found.text['v']
                if found.text['lines'] > 1:
                    wraps[prop] = composer.text(found)['s']
            elif prop == 'Text' and node.css == 'entry':
                props[prop] = ''
        for prop, selector in self.icon.items():
            if found := self.pick(node, selector, 'icon'):
                props[prop] = {'icon': found.icon['name']}
                composer.icons.setdefault(found.icon['name'], set()).add((round(found.icon['box'][2]), bool(found.icon['pair'])))
        for prop, selector in self.show.items():
            found = self.pick(node, selector)
            props[prop] = bool(found and found.box[2] > 0 and found.box[3] > 0 and (found.css != 'image' or found.icon or found.picture))
        if self.line:
            props[self.line] = bool(node.border)
        if props:
            out['p'] = props
        if wraps:
            out['wraps'] = wraps
        slots = {}
        for prop, selector in self.slot.items():
            found = self.pick(node, selector)
            kids = [k for kid in found.kids for k in composer.convert(kid)] if found else []
            layout = flow(list(found.box), kids) if len(kids) > 1 else None
            if layout:  # grids become lines; what runs against the slot of the main component gets a frame of its own
                way, kids = layout['d'], layout['order']
                there, gap = composer.slots.get((self.name, prop), (way, layout['g']))
                if len(kids) > 1 and (there != way or abs(gap - layout['g']) > 1):
                    kids = [_group(kids, way) or kids[0]]
            slots[prop] = kids
        if slots:
            out['slots'] = slots
        master = composer.masters.get((self.name, key(variant)))
        if master is None or content(node, [self.pick(node, s) for s in self.slot.values()]) - master['holds']:
            return None  # this combination is not in the library, or something in the widget would get lost
        whole = composer.whole(node)
        now = look_of(whole) if whole else master
        if tint := {k: now.get(k) for k in {*now, *master} - {'holds'} if now.get(k) != master.get(k) and (k in 'fr' or now.get(k)) and not (k in 'TV' and slots) and (k not in 'as' or 'Button' in self.name)}:
            out['tint'] = tint
        for prop in ('text_prop', 'icon_prop'):
            if outer := next((getattr(n, prop) for n in node if getattr(n, prop, None)), None):
                out['n'], out['inner'] = outer, 1  # part of a bigger component, which edits it from outside
        return out


def key(variant):
    return ', '.join(f'{k}={v}' for k, v in variant.items())


def has(node, selector):
    return bool(node.find(selector))


def only(node, *kinds):
    """The widget shows exactly these things, in this order: 'text' and 'icon'."""
    seen = ['text' if n.text and n.text['v'].strip() else 'icon' for n in node if (n.text and n.text['v'].strip()) or n.icon]
    return seen == list(kinds)


def look(node):
    """Button style, judged by what it paints."""
    if 'suggested-action' in node.cls:
        return 'Suggested'
    if 'destructive-action' in node.cls:
        return 'Destructive'
    faint = [p for p, _, _ in node.fills if int(p[0][7:9], 16) >= 0x18]
    return 'Default' if faint and ('disabled' not in node.state) or (node.fills and 'flat' not in node.cls and 'disabled' in node.state) else 'Flat'


BUTTONS = ('Normal', 'Hover', 'Pressed', 'Focus', 'Disabled')


def button(node):
    return node.css == 'button' and not ({'minimize', 'maximize', 'close', 'link', 'keyboard-button'} & set(node.cls)) and 'checked' not in node.state


def text_button(node):
    return button(node) and only(node, 'text') and 'pill' not in node.cls and node.text is None and 26 <= node.box[3] <= 46 and not {'circular'} & set(node.cls)


def icon_button(node):
    return button(node) and only(node, 'icon') and abs(node.box[2] - node.box[3]) <= 8 and node.box[2] <= 48


def icon_look(node):
    style = look(node)
    if style == 'Suggested':
        return 'Suggested' if 'circular' not in node.cls else None
    if style == 'Destructive' or 'osd' in node.cls:
        return None
    return 'Flat' if style == 'Flat' else 'Circular' if 'circular' in node.cls else 'Raised'


def is_row(node):
    return node.css == 'row' and has(node, 'box.header') and not {'entry', 'spin', 'expander', 'button'} & set(node.cls) and has(node, '.title')


def indented(item):
    """In a menu where other items have a mark, all the words begin after it."""
    return item.find('label').box[0] - item.box[0] > 24


GTK4 = [
    Component('Window Button', lambda n: n.css == 'button' and n.parent and {'minimize', 'maximize', 'close'} & set(n.cls) and n.icon is None and n.box[2] <= 40,
              lambda n: {'Action': next(c for c in ('Minimize', 'Maximize', 'Close') if c.lower() in n.cls) if 'restore' not in (n.find('image').props.get('icon-name', '') if n.find('image') else '') else 'Restore',
                         'State': state(n, ('Normal', 'Hover', 'Pressed'))}),
    Component('Pill Button', lambda n: button(n) and 'pill' in n.cls and only(n, 'text'), lambda n: {'Style': look(n) if look(n) != 'Flat' else 'Default', 'State': state(n, BUTTONS)}, text={'Label': 'label'}),
    Component('Button', text_button, lambda n: {'Style': look(n), 'State': state(n, BUTTONS)}, text={'Label': 'label'}),
    Component('View Switcher Button', lambda n: n.css == 'button' and n.parent and 'viewswitcher' in (n.parent.css, n.parent.parent.css if n.parent.parent else '') and only(n, 'icon', 'text'),
              lambda n: {'Layout': 'Wide' if n.find('image').box[0] + n.find('image').box[2] <= n.find('label').box[0] + 2 else 'Narrow', 'On': str('checked' in n.state), 'State': state(n, ('Normal', 'Hover'))},
              text={'Label': 'label'}, icon={'Icon': 'image'}),
    Component('Icon Label Button', lambda n: button(n) and only(n, 'icon', 'text') and n.box[3] <= 46 and look(n) != 'Destructive',
              lambda n: {'Style': look(n), 'State': state(n, ('Normal', 'Hover', 'Disabled'))}, text={'Label': 'label'}, icon={'Icon': 'image'}),
    Component('Icon Button', icon_button, lambda n: (lambda s: s and {'Style': s, 'State': state(n, BUTTONS)})(icon_look(n)), icon={'Icon': 'image'}),
    Component('Toggle Button', lambda n: n.css == 'button' and 'toggle' in n.cls and 'checked' in n.state and (only(n, 'text') or only(n, 'icon')) and n.box[3] <= 46 and n.box[2] < 200,
              lambda n: {'Content': 'Text' if only(n, 'text') else 'Icon', 'On': 'True', 'State': state(n, ('Normal', 'Hover', 'Disabled'))}, text={'Label': 'label'}, icon={'Icon': 'image'}),
    Component('Menu Button', lambda n: n.css == 'menubutton' and only(n, 'text', 'icon') and len(n.kids) == 1 and n.box[3] <= 46 and look(n.kids[0]) == 'Default',
              lambda n: {'Content': 'Text', 'State': state(n.kids[0], ('Normal', 'Hover', 'Pressed', 'Disabled'))}, text={'Label': 'label'}),
    Component('Split Button', lambda n: n.css == 'splitbutton' and only(n, 'text', 'icon') and len(n.kids) > 1 and look(n.kids[0]) == 'Default',
              lambda n: {'State': state(n.kids[0], ('Normal', 'Hover', 'Disabled'))}, text={'Label': 'label'}),
    Component('Switch', lambda n: n.css == 'switch', lambda n: {'On': str('checked' in n.state), 'State': state(n, BUTTONS)}),
    Component('Checkbox', lambda n: n.css == 'check' and n.parent and n.parent.css == 'checkbutton' and (n.paints or n.icon),
              lambda n: {'Value': 'Mixed' if 'mixed' in n.state else 'On' if 'checked' in n.state else 'Off', 'State': state(n, ('Normal', 'Hover', 'Pressed', 'Disabled'))}),
    Component('Radio', lambda n: n.css == 'radio' and n.parent and n.parent.css == 'checkbutton' and 'theme-selector' not in n.parent.cls and (n.paints or n.icon), lambda n: {'On': str('checked' in n.state), 'State': state(n, ('Normal', 'Hover', 'Pressed', 'Disabled'))}),
    Component('Search Entry', lambda n: n.css == 'entry' and 'search' in n.cls and not has(n, 'tag'), lambda n: {'Content': 'Placeholder' if has(n, 'placeholder') else 'Text', 'State': state(n, ('Normal', 'Focus'))},
              text={'Text': ['placeholder', 'text']}),
    Component('Password Entry', lambda n: n.css == 'entry' and 'password' in n.cls, lambda n: {'State': state(n, ('Normal', 'Focus'))}),
    Component('Entry', lambda n: n.css == 'entry' and not {'search', 'password', 'flat'} & set(n.cls) and not any(k.icon for k in n) and n.box[3] <= 40,
              lambda n: {'Content': 'Placeholder' if has(n, 'placeholder') else 'Text', 'State': 'Error' if 'error' in n.cls else state(n, ('Normal', 'Focus', 'Disabled'))}, text={'Text': ['placeholder', 'text']}),
    Component('Spin Button', lambda n: n.css == 'spinbutton' and n.fills and 'vertical' not in n.cls, lambda n: {'State': state(n, ('Normal', 'Focus', 'Disabled'))}, text={'Value': 'text'}),
    Component('Drop Down', lambda n: n.css == 'dropdown' and only(n, 'text', 'icon') and n.box[3] <= 46 and look(n.kids[0]) == 'Default', lambda n: {'State': state(n.kids[0], ('Normal', 'Hover', 'Pressed', 'Disabled'))}, text={'Value': 'label'}),
    Component('Avatar', lambda n: n.css == 'avatar' and round(n.box[2]) in (32, 48, 96) and has(n, 'label'), lambda n: {'Size': str(round(n.box[2]))}, text={'Initials': 'label'}),
    Component('Link', lambda n: n.css == 'button' and 'link' in n.cls and only(n, 'text'), lambda n: {'State': state(n, ('Normal', 'Hover', 'Disabled'))}, text={'Label': 'label'}),
    Component('Banner', lambda n: n.css == 'banner' and has(n, 'label'), lambda n: {'Button': str(has(n, 'button'))}, text={'Title': 'label', 'Action': 'label#1'}),
    Component('Toast', lambda n: n.css == 'toast', lambda n: {'Button': str(len(n.all('button')) > 1)}, text={'Title': 'label', 'Action': 'label#1'}),
    Component('Toggle Group Item', lambda n: n.css == 'toggle' and only(n, 'text'), lambda n: {'On': str('checked' in n.state), 'State': state(n, ('Normal', 'Hover'))}, text={'Label': 'label'}),
    Component('Tab', lambda n: n.css == 'tab' and n.type == 'AdwTab', lambda n: {'Selected': str('selected' in n.state), 'State': state(n, ('Normal', 'Hover'))}, text={'Title': 'label'}),
    Component('Sidebar Row', lambda n: n.css == 'row' and n.parent and ('navigation-sidebar' in n.parent.cls) and only(n, 'icon', 'text') and n.box[3] <= 48,
              lambda n: {'State': 'Selected' if 'selected' in n.state else state(n, ('Normal', 'Hover', 'Disabled'))}, text={'Label': 'label'}, icon={'Icon': 'image'}),
    Component('Entry Row', lambda n: n.css == 'row' and 'entry' in n.cls, lambda n: {'Content': 'Text' if n.find('text') and n.find('text').text or 'focused' in n.cls else 'Empty', 'State': 'Focus' if 'focused' in n.cls else 'Normal'},
              text={'Title': ['label.title', 'label.subtitle'], 'Text': 'text'}, line='Separator'),
    Component('Spin Row', lambda n: n.css == 'row' and 'spin' in n.cls, text={'Title': 'label.title', 'Value': 'text'}, line='Separator'),
    Component('Button Row', lambda n: n.css == 'row' and 'button' in n.cls and only(n, 'icon', 'text') and look(n) != 'Default', lambda n: {'Style': look(n) if look(n) != 'Flat' else 'Default', 'State': state(n, ('Normal', 'Hover'))},
              text={'Label': 'label'}, icon={'Icon': 'image'}, line='Separator'),
    Component('Property Row', lambda n: is_row(n) and 'property' in n.cls and not has(n, 'box.suffixes') and not has(n, 'box.prefixes'), text={'Title': 'label.title', 'Value': 'label.subtitle'}, line='Separator'),
    Component('Row', lambda n: is_row(n) and 'property' not in n.cls, lambda n: {'State': state(n, ('Normal', 'Hover', 'Pressed', 'Disabled'))}, text={'Title': 'label.title', 'Subtitle': 'label.subtitle'},
              show={'Show subtitle': 'label.subtitle', 'Show prefix': 'box.prefixes'}, slot={'Prefix': 'box.prefixes', 'Suffix': 'box.suffixes'}, line='Separator'),
    Component('Menu Item', lambda n: n.css == 'modelbutton' and only(n, *(['icon'] * (len([k for k in n if k.icon]) == 1 and [k for k in n if k.icon][0].css in ('check', 'radio')) + ['text'] * (1 + has(n, 'accelerator')) + ['icon'] * has(n, 'arrow'))),
              lambda n: None if has(n, 'arrow') and indented(n) else {'Kind': 'Submenu' if has(n, 'arrow') else 'Check off' if indented(n) and not has(n, 'check') and not has(n, 'radio') else 'Check ' + ('on' if 'checked' in n.find('check').state else 'off') if has(n, 'check') else 'Radio ' + ('on' if 'checked' in n.find('radio').state else 'off') if has(n, 'radio') else 'Plain',
                         'State': state(n, ('Normal', 'Hover', 'Disabled'))}, text={'Label': 'label', 'Shortcut': 'accelerator'}, show={'Show shortcut': 'accelerator'}),
    Component('Header Bar', lambda n: n.css == 'headerbar' and has(n, 'windowtitle') and has(n, 'box.start') and has(n, 'box.end') and n.find('windowtitle').box[2] > 0,
              lambda n: {'Subtitle': str(has(n, 'label.subtitle'))}, text={'Title': 'label.title', 'Subtitle text': 'label.subtitle'}, slot={'Start': 'box.start', 'End': 'box.end'}),
    Component('Status Page', lambda n: n.css == 'statuspage' and 'compact' not in n.cls and not n.all('button') and has(n, 'label.description'), text={'Title': 'label.title', 'Description': 'label.description'}, icon={'Icon': 'image.icon'}),
    Component('Slider', lambda n: False), Component('Progress Bar', lambda n: False), Component('Level Bar', lambda n: False), Component('Separator', lambda n: False),
    Component('Scrollbar', lambda n: False), Component('Tooltip', lambda n: n.css == 'tooltip', text={'Label': 'label'}), Component('Shortcut Key', lambda n: 'keycap' in n.cls, text={'Key': 'label'}),
    Component('Popover', lambda n: False, slot={'Content': 'box.horizontal'}), Component('Card', lambda n: False, slot={'Content': 'box.content'}),
    Component('Group', lambda n: False, text={'Title': 'label.heading', 'Description': 'label.body'}, slot={'Rows': 'list'}), Component('Calendar', lambda n: False),
]
