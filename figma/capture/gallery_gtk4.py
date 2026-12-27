"""Runs inside a blank app: every widget of Ubuntu's modern apps (GTK 4, libadwaita) in every state."""
import gi

gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk, Pango  # noqa: E402

COMPONENTS = {}
STATE = ['Normal', 'Hover', 'Pressed', 'Focus', 'Disabled']


def component(name, selector, note='', **axes):
    """Registers a function that builds one variant. `selector` is the CSS that styles it in code."""
    def keep(make):
        COMPONENTS[name] = {'make': make, 'axes': axes, 'selector': selector, 'note': note}
        return make
    return keep


def variants(name):
    combos = [{}]
    for axis, values in COMPONENTS[name]['axes'].items():
        combos = [{**c, axis: v} for c in combos for v in values]
    return [c for c in combos if COMPONENTS[name]['make'](**c) is not None]


def build(name, box):
    """Puts every variant in the window and returns them, ready to be read."""
    made = []
    for combo in variants(name):
        widget = COMPONENTS[name]['make'](**combo)
        holder = Gtk.Box(halign=Gtk.Align.START)
        holder.append(widget)
        box.append(holder)
        state = combo.get('State', 'Normal').lower()
        target = getattr(widget, 'stateful', widget)
        if state != 'normal':
            GLib.idle_add(lambda t=target, s=state: force(t, s) and False)  # noqa: F821  (from gtk4.py)
        made.append((combo, widget))
    return made


def button_style(style):
    return {'Default': [], 'Suggested': ['suggested-action'], 'Destructive': ['destructive-action'], 'Flat': ['flat']}[style]


@component('Button', 'button.text-button', 'Text button. Use Suggested once per view, for the main action.', Style=['Default', 'Suggested', 'Destructive', 'Flat'], State=STATE)
def _(Style, State):
    return Gtk.Button(label='Button', css_classes=[*button_style(Style), 'text-button'])


@component('Pill Button', 'button.pill', 'Large rounded button for empty pages and wizards.', Style=['Default', 'Suggested', 'Destructive'], State=STATE)
def _(Style, State):
    return Gtk.Button(label='Button', css_classes=[*button_style(Style), 'pill'])


@component('Icon Button', 'button.image-button', 'Square button with one symbolic icon.', Style=['Flat', 'Raised', 'Circular', 'Suggested'], State=STATE)
def _(Style, State):
    b = Gtk.Button(icon_name='list-add-symbolic', css_classes={'Flat': ['flat'], 'Raised': [], 'Circular': ['circular'], 'Suggested': ['suggested-action']}[Style] + ['image-button'])
    return b


@component('Icon Label Button', 'button > buttoncontent', 'Button with an icon and a label.', Style=['Default', 'Suggested', 'Flat'], State=['Normal', 'Hover', 'Disabled'])
def _(Style, State):
    return Gtk.Button(child=Adw.ButtonContent(icon_name='document-open-symbolic', label='Open'), css_classes=button_style(Style))


@component('Toggle Button', 'button.toggle', 'Stays pressed while it is on.', Content=['Text', 'Icon'], On=['False', 'True'], State=['Normal', 'Hover', 'Disabled'])
def _(Content, On, State):
    b = Gtk.ToggleButton(active=On == 'True')
    if Content == 'Text':
        b.set_label('Toggle')
    else:
        b.set_icon_name('view-grid-symbolic')
        b.add_css_class('flat')
    return b


@component('Menu Button', 'menubutton', 'Opens a popover.', Content=['Text', 'Icon'], State=['Normal', 'Hover', 'Pressed', 'Disabled'])
def _(Content, State):
    b = Gtk.MenuButton(menu_model=Gio.Menu())
    if Content == 'Text':
        b.set_label('Open')
    else:
        b.set_icon_name('open-menu-symbolic')
        b.add_css_class('flat')
    b.stateful = b.get_first_child()
    return b


@component('Split Button', 'splitbutton', 'A main action with more choices beside it.', State=['Normal', 'Hover', 'Disabled'])
def _(State):
    return Adw.SplitButton(label='Open', menu_model=Gio.Menu())


@component('Window Button', 'windowcontrols > button', 'Minimise, maximise and close, in every title bar.', Action=['Minimize', 'Maximize', 'Restore', 'Close'], State=['Normal', 'Hover', 'Pressed'])
def _(Action, State):
    b = Gtk.Button(icon_name=f'window-{Action.lower()}-symbolic', css_classes=['maximize' if Action == 'Restore' else Action.lower(), 'image-button'])
    controls = Gtk.WindowControls()
    del controls
    box = Gtk.HeaderBar(show_title_buttons=False)
    wrap = Gtk.Box(css_name='windowcontrols')
    wrap.append(b)
    b.wrap, b.bar = wrap, box
    wrap.stateful = b
    return wrap


@component('Switch', 'switch', 'On or off, applied at once.', On=['False', 'True'], State=STATE)
def _(On, State):
    return Gtk.Switch(active=On == 'True')


@component('Checkbox', 'checkbutton > check', 'One choice, or several independent ones.', Value=['Off', 'On', 'Mixed'], State=STATE)
def _(Value, State):
    b = Gtk.CheckButton(active=Value == 'On', inconsistent=Value == 'Mixed')
    return b


@component('Radio', 'checkbutton > radio', 'One choice among several.', On=['False', 'True'], State=STATE)
def _(On, State):
    b = Gtk.CheckButton(active=On == 'True')
    b.other = Gtk.CheckButton()
    b.set_group(b.other)
    return b


@component('Entry', 'entry', 'One line of text.', Content=['Placeholder', 'Text'], State=['Normal', 'Focus', 'Disabled', 'Error'])
def _(Content, State):
    e = Gtk.Entry(width_chars=24, placeholder_text='Placeholder', text='Text' if Content == 'Text' else '')
    if State == 'Error':
        e.add_css_class('error')
    return e


@component('Search Entry', 'entry.search', 'Filters what is on screen.', Content=['Placeholder', 'Text'], State=['Normal', 'Focus'])
def _(Content, State):
    return Gtk.SearchEntry(width_request=280, placeholder_text='Search', text='Text' if Content == 'Text' else '')


@component('Password Entry', 'entry.password', 'Hidden text with a button to show it.', State=['Normal', 'Focus'])
def _(State):
    return Gtk.PasswordEntry(width_request=280, show_peek_icon=True, text='password')


@component('Spin Button', 'spinbutton', 'A number with steps.', State=['Normal', 'Focus', 'Disabled'])
def _(State):
    return Gtk.SpinButton(adjustment=Gtk.Adjustment(value=8, upper=100, step_increment=1), numeric=True)


@component('Drop Down', 'dropdown', 'Picks one item of a list.', State=['Normal', 'Hover', 'Pressed', 'Disabled'])
def _(State):
    d = Gtk.DropDown.new_from_strings(['First choice', 'Second choice'])
    d.stateful = d.get_first_child()
    return d


@component('Slider', 'scale', 'Picks a value along a line.', State=['Normal', 'Hover', 'Disabled'])
def _(State):
    s = Gtk.Scale(adjustment=Gtk.Adjustment(value=60, upper=100), width_request=280, draw_value=False)
    return s


@component('Progress Bar', 'progressbar', 'How far a task is.', Text=['False', 'True'])
def _(Text):
    return Gtk.ProgressBar(fraction=.6, width_request=280, show_text=Text == 'True')


@component('Level Bar', 'levelbar', 'How full something is.', Level=['Low', 'Middle', 'Full'])
def _(Level):
    return Gtk.LevelBar(value={'Low': .15, 'Middle': .5, 'Full': .9}[Level], width_request=280)


@component('Avatar', 'avatar', 'A person.', Size=['32', '48', '96'])
def _(Size):
    return Adw.Avatar(size=int(Size), text='Ada Example', show_initials=True)


@component('Separator', 'separator', 'A line between groups.', Direction=['Horizontal', 'Vertical'])
def _(Direction):
    return Gtk.Separator(orientation=Direction == 'Vertical', width_request=280 if Direction == 'Horizontal' else -1, height_request=32 if Direction == 'Vertical' else -1)


@component('Scrollbar', 'scrollbar', 'Shown while scrolling.', State=['Normal', 'Hover'])
def _(State):
    s = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=Gtk.Adjustment(value=10, upper=100, page_size=40), height_request=200)
    s.add_css_class('overlay-indicator')
    return s


@component('Link', 'button.link', 'Opens a page.', State=['Normal', 'Hover', 'Disabled'])
def _(State):
    return Gtk.LinkButton(uri='https://example.org', label='Learn more')


@component('Banner', 'banner', 'A message about the whole view, below the title bar.', Button=['False', 'True'])
def _(Button):
    b = Adw.Banner(title='Something worth knowing', revealed=True, width_request=600)
    if Button == 'True':
        b.set_button_label('Action')
    return b


@component('Toast', 'toast', 'Confirms what just happened, then leaves.', Button=['False', 'True'])
def _(Button):
    box = Gtk.Box(css_name='toast', spacing=6)
    box.append(Gtk.Label(label='File moved to the trash', css_classes=['heading']))
    if Button == 'True':
        box.append(Gtk.Button(label='Undo', css_classes=['flat']))
    box.append(Gtk.Button(icon_name='window-close-symbolic', css_classes=['circular', 'flat']))
    return box


@component('Status Page', 'statuspage', 'What to show when there is nothing to show.')
def _():
    return Adw.StatusPage(icon_name='edit-find-symbolic', title='No Results Found', description='Try a different search', width_request=480, height_request=300)


@component('Tooltip', 'tooltip', 'The name of a control with no label.')
def _():
    box = Gtk.Box(css_name='tooltip', css_classes=['background'])
    inner = Gtk.Box()
    inner.append(Gtk.Label(label='New Folder'))
    box.append(inner)
    return box


@component('Toggle Group Item', 'toggle-group > toggle', 'One segment of a segmented control.', On=['False', 'True'], State=['Normal', 'Hover'])
def _(On, State):
    g = Adw.ToggleGroup()
    g.add(Adw.Toggle(label='First', name='a'))
    g.add(Adw.Toggle(label='Second', name='b'))
    g.set_active_name('a' if On == 'True' else 'b')
    g.stateful = [k for k in walk(g) if k.get_css_name() == 'toggle'][0]  # noqa: F821
    g.read = g.stateful
    return g


@component('View Switcher Button', 'viewswitcher > button', 'Moves between the main views of an app.', Layout=['Wide', 'Narrow'], On=['False', 'True'], State=['Normal', 'Hover'])
def _(Layout, On, State):
    stack = Adw.ViewStack()
    stack.add_titled_with_icon(Gtk.Box(), 'a', 'World', 'globe-symbolic')
    stack.add_titled_with_icon(Gtk.Box(), 'b', 'Alarms', 'alarm-symbolic')
    s = Adw.ViewSwitcher(stack=stack, policy=Adw.ViewSwitcherPolicy.WIDE if Layout == 'Wide' else Adw.ViewSwitcherPolicy.NARROW)
    stack.set_visible_child_name('a' if On == 'True' else 'b')
    s.stack = stack
    s.stateful = s.read = [k for k in walk(s) if isinstance(k, Gtk.ToggleButton)][0]  # noqa: F821
    return s


@component('Tab', 'tabbar tab', 'One open document.', Selected=['False', 'True'], State=['Normal', 'Hover'])
def _(Selected, State):
    v = Adw.TabView()
    pages = [v.append(Gtk.Box()) for _ in range(2)]
    for i, p in enumerate(pages):
        p.set_title(f'Document {i + 1}')
    v.set_selected_page(pages[0 if Selected == 'True' else 1])
    bar = Adw.TabBar(view=v, autohide=False, width_request=600)
    bar.v = v
    bar.stateful = bar.read = [k for k in walk(bar) if k.get_css_name() == 'tab' and 'Document 1' in str([w.get_text() for w in walk(k) if isinstance(w, Gtk.Label)])][0]  # noqa: F821
    return bar


@component('Sidebar Row', '.navigation-sidebar > row', 'One place in a sidebar.', State=['Normal', 'Hover', 'Selected', 'Disabled'])
def _(State):
    box = Gtk.ListBox(css_classes=['navigation-sidebar'], width_request=240)
    row = Gtk.ListBoxRow(child=Gtk.Box(spacing=8))
    row.get_child().append(Gtk.Image(icon_name='folder-symbolic'))
    row.get_child().append(Gtk.Label(label='Documents', hexpand=True, xalign=0))
    box.append(row)
    box.select_row(row if State == 'Selected' else None)
    box.stateful = box.read = row
    return box


def boxed(*rows, width=600):
    box = Gtk.ListBox(css_classes=['boxed-list'], width_request=width, selection_mode=Gtk.SelectionMode.NONE)
    for row in rows:
        box.append(row)
    box.stateful = box.read = rows[len(rows) // 2]
    return box


@component('Row', 'row.activatable', 'A line of a settings list. Put a control in the Suffix slot.', State=['Normal', 'Hover', 'Pressed', 'Disabled'])
def _(State):
    row = Adw.ActionRow(title='Title', subtitle='Subtitle', activatable=True)
    row.add_prefix(Gtk.Image(icon_name='preferences-system-symbolic'))
    end = Gtk.Box(valign=Gtk.Align.CENTER)
    end.append(Gtk.Image(icon_name='go-next-symbolic'))
    row.add_suffix(end)
    return boxed(Adw.ActionRow(title='Before'), row, Adw.ActionRow(title='After'))


@component('Property Row', 'row.property', 'A fact: a small name above its value.')
def _():
    return boxed(Adw.ActionRow(title='Before'), Adw.ActionRow(title='Property', subtitle='Value', css_classes=['property']), Adw.ActionRow(title='After'))


@component('Entry Row', 'row.entry', 'A list line you can type in.', Content=['Empty', 'Text'], State=['Normal', 'Focus'])
def _(Content, State):
    row = Adw.EntryRow(title='Name', text='Ada' if Content == 'Text' else '')
    return boxed(Adw.ActionRow(title='Before'), row, Adw.ActionRow(title='After'))


@component('Spin Row', 'row.spin', 'A list line with a number.')
def _():
    return boxed(Adw.ActionRow(title='Before'), Adw.SpinRow(title='Delay', adjustment=Gtk.Adjustment(value=8, upper=100, step_increment=1)), Adw.ActionRow(title='After'))


@component('Button Row', 'row.button', 'A list line that is one action.', Style=['Default', 'Suggested', 'Destructive'], State=['Normal', 'Hover'])
def _(Style, State):
    row = Adw.ButtonRow(title='Add', start_icon_name='list-add-symbolic', css_classes=['button', *button_style(Style), 'activatable'])
    return boxed(Adw.ActionRow(title='Before'), row, Adw.ActionRow(title='After'))


@component('Group', 'preferencesgroup', 'A titled card. Fill the Rows slot with rows.')
def _():
    g = Adw.PreferencesGroup(title='Group title', description='What this group is about', width_request=600)
    for t in ('First', 'Second'):
        g.add(Adw.ActionRow(title=t))
    return g


@component('Header Bar', 'headerbar', 'The title bar of a window. Slots at both ends.', Subtitle=['False', 'True'])
def _(Subtitle):
    bar = Adw.HeaderBar(width_request=600, title_widget=Adw.WindowTitle(title='Title', subtitle='Subtitle' if Subtitle == 'True' else ''))
    bar.pack_start(Gtk.Button(icon_name='list-add-symbolic'))
    bar.pack_end(Gtk.Button(icon_name='open-menu-symbolic'))
    return bar


@component('Menu Item', 'popover.menu modelbutton', 'One line of a menu.', Kind=['Plain', 'Check on', 'Check off', 'Radio on', 'Radio off', 'Submenu'], State=['Normal', 'Hover', 'Disabled'])
def _(Kind, State):
    b = GObject.new(GObject.type_from_name('GtkModelButton'), text='Menu item')
    if Kind.startswith(('Check', 'Radio')):
        b.set_property('role', 1 if Kind.startswith('Check') else 2)
        b.set_property('active', Kind.endswith('on'))
    if Kind == 'Submenu':
        b.set_property('menu-name', 'more')
    if Kind != 'Submenu':
        b.set_property('accel', '<Control>n')
    pop = Gtk.Box(css_name='popover', css_classes=['menu', 'background'])
    inner = Gtk.Box(css_name='contents', orientation=1, width_request=220)
    inner.append(b)
    b.set_property('hexpand', True)
    pop.append(inner)
    pop.stateful = pop.read = b
    return pop


@component('Popover', 'popover > contents', 'Floats above the window. Fill it with menu items or controls.')
def _():
    pop = Gtk.Box(css_name='popover', css_classes=['menu', 'background'])
    inner = Gtk.Box(css_name='contents', orientation=1, width_request=220)
    inner.append(Gtk.Box(height_request=80))
    pop.append(inner)
    return pop


@component('Shortcut Key', '.keycap', 'One key of a shortcut.')
def _():
    label = Gtk.ShortcutLabel(accelerator='<Control>N')
    label.read = label.get_first_child()
    return label


@component('Card', '.card', 'A raised surface.')
def _():
    card = Gtk.Box(css_classes=['card'], width_request=280, height_request=120)
    card.append(Gtk.Box(css_classes=['content'], hexpand=True))
    return card


@component('Calendar', 'calendar', 'A month to pick a day from.')
def _():
    return Gtk.Calendar(date=GLib.DateTime.new_utc(2026, 12, 15, 0, 0, 0))


TEXT = ['large-title', 'title-1', 'title-2', 'title-3', 'title-4', 'heading', 'body', 'caption-heading', 'caption', 'monospace', 'numeric', 'document']


def read(name, box):
    """[(variant, light, dark)] for one component."""
    made = COMPONENTS[name]['made']
    trees = {}
    for dark in (False, True):
        scheme(dark)  # noqa: F821
        settle()
        for i, (combo, widget) in enumerate(made):
            trees[i, dark] = dump(getattr(widget, 'read', widget))  # noqa: F821
    scheme(False)  # noqa: F821
    return [[combo, trees[i, False], trees[i, True]] for i, (combo, _) in enumerate(made)]


def settle(rounds=200):
    context = GLib.MainContext.default()
    for _ in range(rounds):
        if not context.iteration(False):
            break
