"""Runs inside a program after gtk4.py or gtk3.py: finds what can be pressed and what is on screen, so that every window can be visited."""
import hashlib

import gi
from gi.repository import GLib, Gtk

FOUR = Gtk.get_major_version() == 4
SKIP = {'minimize', 'maximize', 'close', 'titlebutton', 'link'}
Gtk.Settings.get_default().set_property('gtk-enable-animations', False)
START = [w for w in windows()]  # noqa: F821


def classes(widget):
    return set(widget.get_css_classes() if FOUR else widget.get_style_context().list_classes())


def name_of(widget):
    return widget.get_css_name() if FOUR else css(widget)  # noqa: F821


def shown(widget):
    return widget.get_mapped() and (FOUR or widget.get_child_visible())


def kids(widget):
    return children(widget)  # noqa: F821


def surfaces():
    """[(kind, widget)] from the back to the front."""
    out, now = [], windows()[::-1] if FOUR else windows()  # noqa: F821
    for window in [w for w in START if w in now] + [w for w in now if w not in START]:
        if not FOUR and isinstance(window, Gtk.Window) and window.get_window_type() == Gtk.WindowType.POPUP:
            menu = window.get_child()
            if isinstance(menu, Gtk.Menu):
                out.append(('menu', menu))
            continue
        out.append(('window', window))
        for w in walk(window):  # noqa: F821
            if FOUR and name_of(w) in ('floating-sheet', 'bottom-sheet') and shown(w):
                sheet = next((k for k in walk(w) if name_of(k) == 'sheet' and shown(k)), None)  # noqa: F821
                if sheet and sheet.get_height() > 20:
                    out.append(('dialog', sheet))
    for w in walk_all():
        if isinstance(w, Gtk.Popover) and w.get_mapped() and 'osk' not in classes(w):
            out.append(('popover', next((k for k in kids(w) if name_of(k) == 'contents'), w) if FOUR else w))
    return out


def walk_all():
    for window in windows():  # noqa: F821
        yield from walk(window)  # noqa: F821
    if not FOUR:
        for window in windows():  # noqa: F821
            for w in list(walk(window)):  # noqa: F821
                if isinstance(w, Gtk.MenuButton) and w.get_popover():
                    yield w.get_popover()


def front():
    return surfaces()[-1]


def text_of(widget):
    """What a person would call it: its words, else its tooltip, else its icon."""
    for w in walk(widget):  # noqa: F821
        if isinstance(w, Gtk.Label) and w.get_text().strip() and w.get_visible():
            return w.get_text().strip().split('\n')[0][:60]
    for w in walk(widget):  # noqa: F821
        if w.get_tooltip_text():
            return w.get_tooltip_text().split('\n')[0][:60]
    for w in walk(widget):  # noqa: F821
        for value in words(w):  # noqa: F821
            if value.strip():
                return value.strip().replace('_', '').removesuffix('-symbolic').split('\n')[0][:60]
    return ''


def signature(widget=None):
    """The same for the same screen, whatever the time, the numbers or the content it shows."""
    kind, front_widget = front()
    widget = widget or front_widget
    parts, last = [kind], None
    for w in walk(widget):  # noqa: F821
        if not shown(w):
            continue
        said = ''
        if isinstance(w, Gtk.Label) and (kind != 'window' or {'title', 'heading', 'title-1', 'title-2'} & classes(w) or pressable(w.get_parent()) == 'button' and w.get_parent().get_allocated_width() > 60):
            said = ''.join(c for c in w.get_text() if not c.isdigit())
        part = name_of(w) + said
        if part != last or kind != 'window':  # a longer list is still the same window
            parts.append(part)
        last = part
    return hashlib.md5('|'.join(parts).encode()).hexdigest()[:12]


def shape():
    """Changes as long as something still moves on the front surface."""
    parts = []
    for w in walk(front()[1]):  # noqa: F821
        if shown(w):
            a = w.get_allocation()
            parts.append((name_of(w), a.x, a.y, a.width, a.height, round(w.get_opacity(), 2)))
    return hashlib.md5(repr(parts).encode()).hexdigest()


def title():
    kind, widget = front()
    for w in walk(widget):  # noqa: F821
        if shown(w) and isinstance(w, Gtk.Label) and ({'title', 'heading', 'title-1', 'title-2'} & classes(w)) and w.get_text().strip():
            return kind, w.get_text().strip()[:60]
    if kind == 'window' and widget.get_title():
        return kind, widget.get_title()
    return kind, text_of(widget)


def pressable(widget):
    if not shown(widget) or not widget.is_sensitive() or SKIP & classes(widget):
        return None
    if isinstance(widget, Gtk.MenuButton) or type(widget).__name__ in ('SplitButton',):
        return 'menu'
    if isinstance(widget, Gtk.LinkButton):
        return None
    if FOUR and isinstance(widget, Gtk.DropDown) or isinstance(widget, Gtk.ComboBox):
        return 'menu'
    if name_of(widget) == 'modelbutton' or not FOUR and isinstance(widget, Gtk.MenuItem) and not isinstance(widget, Gtk.SeparatorMenuItem):
        return 'item'
    if isinstance(widget, Gtk.Button) or not FOUR and isinstance(widget, Gtk.Expander):
        return 'button'
    if isinstance(widget, Gtk.ListBoxRow) and widget.get_activatable() and 'entry' not in classes(widget):
        return 'row'
    return None


def tabs():
    """[(notebook, page, title)] for the tabs that are not in front."""
    out = []
    for w in walk(front()[1]):  # noqa: F821
        if isinstance(w, Gtk.Notebook) and shown(w) and w.get_show_tabs():
            pages = [(i, w.get_nth_page(i)) for i in range(w.get_n_pages())]
            out += [(w, i, text_of(w.get_tab_label(p)) if w.get_tab_label(p) else f'Tab {i + 1}') for i, p in pages if p.get_visible() and i != w.get_current_page()]
    return out


def targets():
    """[[kind, text, n]] for everything that can be pressed on the front surface."""
    out, count, inside = [], {}, set()
    for w in walk(front()[1]):  # noqa: F821
        kind = pressable(w)
        if not kind or (w.get_parent() and w.get_parent() in inside):
            if w.get_parent() in inside:
                inside.add(w)
            continue
        if kind == 'menu':
            inside.add(w)  # not the buttons it is made of
        text = text_of(w)
        n = count[kind, text] = count.get((kind, text), -1) + 1
        if n < 2:  # lists repeat the same thing: two are enough
            out.append([kind, text, n, len(out)])
    return out + [['tab', title, 0, len(out) + i] for i, (_, _, title) in enumerate(tabs())]


def hit(kind, text, n, place=0):
    if kind == 'tab':
        for book, page, title in tabs():
            if title == text:
                book.set_current_page(page)
                return True
        raise LookupError(f'tab {text}')
    if not any(t[:3] == [kind, text, n] for t in targets()):  # its text changed: go by position
        now = targets()
        if place < len(now) and now[place][0] == kind:
            kind, text, n = now[place][:3]
    count = -1
    for w in walk(front()[1]):  # noqa: F821
        if pressable(w) == kind and text_of(w) == text:
            count += 1
            if count == n:
                if kind == 'row':
                    box = w.get_parent()
                    while box and not isinstance(box, Gtk.ListBox):
                        box = box.get_parent()
                    if not w.activate():
                        box.emit('row-activated', w)
                    elif not FOUR:
                        box.emit('row-activated', w)
                    return True
                if kind == 'menu' and FOUR and isinstance(w, Gtk.DropDown):
                    next(k for k in walk(w) if isinstance(k, Gtk.ToggleButton)).set_active(True)  # noqa: F821
                    return True
                if kind == 'menu' and isinstance(w, Gtk.ComboBox):
                    w.popup()
                    return True
                GLib.idle_add(lambda: press(w) and False)  # noqa: F821  (a classic dialog does not return until it is closed)
                return True
    raise LookupError(f'{kind} {text} {n}')


def back():
    """Closes everything that was opened and returns to the first page."""
    for kind, w in reversed(surfaces()):
        if kind == 'popover':
            (w if isinstance(w, Gtk.Popover) else w.get_parent()).popdown()
        elif kind == 'menu':
            w.popdown()
        elif kind == 'dialog':
            while w and not hasattr(w, 'force_close'):
                w = w.get_parent()
            if w:
                w.force_close()
        elif w not in START and len(windows()) > 1:  # noqa: F821
            w.destroy() if not FOUR or not w.get_hide_on_close() else w.close()
    for window in windows():  # noqa: F821
        for w in list(walk(window)):  # noqa: F821
            if isinstance(w, Gtk.Notebook):
                w.set_current_page(0)
            elif not FOUR and isinstance(w, Gtk.Expander):
                w.set_expanded(False)
            if w.__gtype__.name == 'AdwNavigationView' and w.get_mapped():  # by its name: a program written in C has not loaded the Adw module
                for _ in range(5):
                    w.activate_action('navigation.pop', None)
            elif isinstance(w, Gtk.ToggleButton) and w.get_active() and name_of(w.get_parent()) in ('menubutton', 'dropdown', 'splitbutton'):
                w.set_active(False)
    return len(surfaces())
