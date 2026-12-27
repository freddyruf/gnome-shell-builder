"""Reads a GTK 3 window. Same functions as gtk4.py; here colours and borders come from the style of each widget."""
import cairo
import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, Gio, GLib, GObject, Gtk, Pango  # noqa: E402


def _r(n):
    n = round(n, 2)
    return int(n) if n == int(n) else n


def _hex(c):
    return '#' + ''.join(f'{max(0, min(255, round(v * 255))):02x}' for v in (c.red, c.green, c.blue, c.alpha))


def children(widget):
    found = []
    if isinstance(widget, Gtk.Container):
        widget.forall(found.append)
    return found


def walk(widget):
    yield widget
    for child in children(widget):
        yield from walk(child)


def windows():
    return [w for w in Gtk.Window.list_toplevels() if w.get_mapped() and w.get_type_hint() != Gdk.WindowTypeHint.TOOLTIP]


def everything():
    for window in windows():
        yield from walk(window)


def words(widget):
    for name in ('label', 'title', 'text', 'tooltip-text', 'icon-name'):
        if widget.find_property(name):
            value = widget.get_property(name)
            if isinstance(value, str) and value:
                yield value.replace('_', '') if name == 'label' else value


def css(widget):
    try:
        return widget.get_path().iter_get_object_name(-1) or type(widget).__name__.lower()
    except Exception:
        return type(widget).__name__.lower()


def find(text=None, kind=None, n=0, mapped=True, cls=None):
    found = [w for w in everything() if (not mapped or w.get_mapped()) and (not kind or type(w).__name__.endswith(kind) or css(w) == kind)
             and (not cls or w.get_style_context().has_class(cls)) and (text is None or text in words(w))]
    if len(found) <= n:
        raise LookupError(f'no widget {text or ""} {kind or ""} {cls or ""} [{n}]')
    return found[n]


def press(text=None, kind=None, n=0, cls=None):
    widget = target = text if isinstance(text, Gtk.Widget) else find(text, kind, n, cls=cls)
    while widget:
        if isinstance(widget, Gtk.Switch):
            widget.set_active(not widget.get_active())
            return True
        if isinstance(widget, Gtk.MenuButton) and widget.get_popup():
            widget.get_popup().popup_at_widget(widget, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)
            return True
        if isinstance(widget, Gtk.Expander):
            widget.set_expanded(not widget.get_expanded())
            return True
        if isinstance(widget, Gtk.Button):
            widget.clicked()
            return True
        if isinstance(widget, Gtk.MenuItem):
            if widget.get_submenu() and isinstance(widget.get_parent(), Gtk.MenuBar):
                widget.get_parent().select_item(widget)
                widget.get_submenu().popup_at_widget(widget, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)
            else:
                widget.activate()
            return True
        if isinstance(widget, Gtk.ListBoxRow):
            widget.get_parent().select_row(widget)
            widget.activate()
            return True
        widget = widget.get_parent()
    return target.activate()


def act(name, value=None, on=None):
    param = GLib.Variant.parse(None, value) if value else None
    group, _, short = name.partition('.')
    for widget in ([on] if on else [*everything()]):
        actions = widget.get_action_group(group)
        if actions and actions.has_action(short):
            actions.activate_action(short, param)
            return True
    app = Gtk.Application.get_default()
    if group == 'app' and app and app.lookup_action(short):
        app.activate_action(short, param)
        return True
    raise LookupError(name)


def popovers():
    return [w for w in everything() if isinstance(w, (Gtk.Popover, Gtk.Menu)) and w.get_mapped()]


def picture(widget, path, scale=1):
    w, h = widget.get_allocated_width(), widget.get_allocated_height()
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w * scale), int(h * scale))
    context = cairo.Context(surface)
    context.scale(scale, scale)
    widget.draw(context)
    if not any(surface.get_data()):  # some windows only draw on the screen
        done = []

        def copy(_, real):
            context.set_source_surface(real.get_target(), -real.get_matrix().x0, -real.get_matrix().y0)
            context.paint()
            done.append(1)
        handler = widget.connect_after('draw', copy)
        widget.queue_draw()
        end = GLib.get_monotonic_time() + 1_000_000
        while not done and GLib.get_monotonic_time() < end:
            GLib.MainContext.default().iteration(False)
        widget.disconnect(handler)
    surface.write_to_png(path)
    return [0, 0, w, h]


STATES = {Gtk.StateFlags.ACTIVE: 'active', Gtk.StateFlags.PRELIGHT: 'hover', Gtk.StateFlags.SELECTED: 'selected', Gtk.StateFlags.INSENSITIVE: 'disabled',
          Gtk.StateFlags.INCONSISTENT: 'mixed', Gtk.StateFlags.CHECKED: 'checked', Gtk.StateFlags.FOCUSED: 'focus'}
PROPS = ('label', 'title', 'subtitle', 'text', 'placeholder-text', 'tooltip-text', 'icon-name', 'primary-icon-name', 'secondary-icon-name', 'active', 'value',
         'fraction', 'spacing', 'orientation', 'xalign', 'halign', 'valign', 'hexpand', 'homogeneous', 'show-text', 'pixel-size', 'icon-size', 'wrap', 'ellipsize', 'justify')


def _paint(widget):
    style, flags = widget.get_style_context(), widget.get_state_flags()
    out = []
    background = style.get_property('background-color', flags)
    radius, border = style.get_property('border-radius', flags), style.get_border(flags)
    if background.alpha:
        out.append({'k': 'fill', 'color': _hex(background), 'radius': radius})
    widths = [border.top, border.right, border.bottom, border.left]
    color = style.get_border_color(flags)
    if any(widths) and color.alpha:
        out.append({'k': 'border', 'widths': widths, 'colors': [_hex(color)] * 4, 'radius': radius})
    if style.get_property('background-image', flags):
        out.append({'k': 'gradient'})
    return out


def _cell(cell, box, ink):
    """One thing inside a row: words, an icon, a mark."""
    found = {name: cell.get_property(name) for name in ('text', 'icon-name', 'active', 'radio', 'value', 'xalign', 'xpad') if cell.find_property(name)}
    out = {'cell': type(cell).__name__, 'box': box, 'color': ink, **{k: v for k, v in found.items() if v not in (None, '', False)}}
    if isinstance(cell, Gtk.CellRendererText):
        out['weight'] = cell.get_property('weight') if cell.get_property('weight-set') else 400
        for mark in (cell.get_property('attributes') or Pango.AttrList()).get_attributes() or []:  # words given with markup
            if mark.klass.type == Pango.AttrType.WEIGHT:
                out['weight'] = int(mark.as_int().value)
        if cell.get_property('foreground-set'):
            out['color'] = _hex(cell.get_property('foreground-rgba'))
    if isinstance(cell, Gtk.CellRendererPixbuf):
        gicon, picture = cell.get_property('gicon'), cell.get_property('pixbuf')
        if gicon and 'icon-name' not in out:
            out['icon-name'] = gicon.to_string()
        out['size'] = picture.get_width() if picture else Gtk.IconSize.lookup(cell.get_property('stock-size'))[1]
        out['drawn'] = bool(picture)
    return out


def _table(tree, root):
    """Rows of a GtkTreeView: they are drawn, not widgets."""
    model, rows = tree.get_model(), []
    first, last = tree.get_visible_range() or (None, None)
    if not model or first is None:
        return rows
    style, columns = tree.get_style_context(), [c for c in tree.get_columns() if c.get_visible()]
    path = first.copy()
    while path and path <= last and len(rows) < 60:
        row, selected = [], tree.get_selection().path_is_selected(path)
        flags = tree.get_state_flags() | (Gtk.StateFlags.SELECTED if selected else 0)
        inside = model.iter_has_child(model.get_iter(path))
        for column in columns:
            column.cell_set_cell_data(model, model.get_iter(path), inside, tree.row_expanded(path))
            area = tree.get_cell_area(path, column)
            x, y = tree.translate_coordinates(root, *tree.convert_bin_window_to_widget_coords(area.x, area.y))
            if inside and tree.get_show_expanders() and column is (tree.get_expander_column() or columns[0]):
                row.append({'cell': 'Expander', 'box': [x - 18, y, 16, area.height], 'color': _hex(style.get_color(flags)), 'icon-name': 'pan-down-symbolic' if tree.row_expanded(path) else 'pan-end-symbolic', 'size': 16})
            for cell in column.get_cells():
                if cell.get_visible():
                    start, width = column.cell_get_position(cell)[-2:]
                    row.append(_cell(cell, [x + start, y, width, area.height], _hex(style.get_color(flags))))
        whole = tree.get_background_area(path, columns[0])
        x, y = tree.translate_coordinates(root, *tree.convert_bin_window_to_widget_coords(whole.x, whole.y))
        rows.append({'selected': selected, 'fill': _hex(style.get_property('background-color', flags)), 'box': [x, y, tree.get_allocated_width(), whole.height], 'cells': row})
        if tree.row_expanded(path) and inside:
            path.down()
            continue
        while True:
            after = path.copy()
            after.next()
            try:
                model.get_iter(after)
                path = after
                break
            except ValueError:
                if path.get_depth() < 2 or not path.up():
                    return rows
    return rows


def _choice(view, box):
    """What a combo box shows: a GtkCellView."""
    model, path = view.get_model(), view.get_displayed_row()
    if not model or not path:
        return []
    area, cells = view.get_property('cell-area'), []
    area.apply_attributes(model, model.get_iter(path), False, False)
    ink = _hex(view.get_style_context().get_color(view.get_state_flags()))
    x, y, w, h = box
    for cell in view.get_cells():  # one after the other
        if cell.get_visible():
            width = cell.get_preferred_width(view)[1]
            cells.append(_cell(cell, [x, y, width, h], ink))
            x += width
    return [{'selected': False, 'fill': '#00000000', 'box': box, 'cells': cells}]


def _describe(widget, root):
    if not widget.get_mapped() or not widget.get_child_visible():
        return None
    a = widget.get_allocation()
    at = widget.translate_coordinates(root, 0, 0) or (0, 0)
    around = widget.get_style_context().get_margin(widget.get_state_flags()) if widget is not root else Gtk.Border()  # GTK 3 counts the margin of the stylesheet in the size
    out = {'type': type(widget).__name__, 'css': css(widget), 'box': [at[0] + around.left, at[1] + around.top, a.width - around.left - around.right, a.height - around.top - around.bottom]}
    if classes := widget.get_style_context().list_classes():
        out['cls'] = classes
    flags = widget.get_state_flags()
    if states := [name for flag, name in STATES.items() if flags & flag]:
        out['state'] = states
    for name in PROPS:
        spec = widget.find_property(name)
        if spec and spec.flags & GObject.ParamFlags.READABLE:
            value = widget.get_property(name)
            if isinstance(value, GObject.GEnum):
                value = value.value_nick
            if value not in (None, '', False, 'fill') and isinstance(value, (str, int, float, bool)):
                out[name] = _r(value) if isinstance(value, float) else value
    if any(grow := [int(widget.compute_expand(o)) for o in (Gtk.Orientation.HORIZONTAL, Gtk.Orientation.VERTICAL)]):
        out['grow'] = grow
    style = widget.get_style_context()
    if isinstance(widget, (Gtk.Label, Gtk.Entry)):
        font = style.get_property('font', flags)
        size = font.get_size() / Pango.SCALE * (1 if font.get_size_is_absolute() else 96 / 72)
        out['font'] = {'font': font.get_family(), 'size': _r(size), 'weight': int(font.get_weight()), 'color': _hex(style.get_color(flags))}
        out['text'] = widget.get_text()
    if isinstance(widget, Gtk.Label):
        layout = widget.get_layout()
        x, y = widget.get_layout_offsets()
        w, h = layout.get_pixel_size()
        out['ink'] = [at[0] + x - a.x, at[1] + y - a.y, w, h]
        out['lines'] = layout.get_line_count()
        out['faded'] = _r(style.get_property('opacity', flags))
    if isinstance(widget, Gtk.Image):
        out['color'] = _hex(style.get_color(flags))
        gicon = widget.get_property('gicon')
        if not out.get('icon-name') and gicon:
            out['icon-name'] = gicon.to_string()
    if isinstance(widget, (Gtk.TreeView, Gtk.CellView)):
        out['rows'] = _table(widget, root) if isinstance(widget, Gtk.TreeView) else _choice(widget, out['box'])
        font = style.get_property('font', flags)
        out['font'] = {'font': font.get_family(), 'size': _r(font.get_size() / Pango.SCALE * (1 if font.get_size_is_absolute() else 96 / 72)), 'weight': 400}
    if isinstance(widget, Gtk.ModelButton):  # its mark and its arrows are drawn, not widgets
        out['role'] = widget.get_property('role').value_nick
        out['way'] = 'back' if widget.get_property('inverted') else 'on' if widget.get_property('menu-name') else ''
    if isinstance(widget, Gtk.Expander):
        out['open'] = widget.get_expanded()
    if isinstance(widget, Gtk.Notebook):
        out['page'], out['tabs'] = widget.get_current_page(), widget.get_tab_pos().value_nick if widget.get_show_tabs() else ''
    if paints := _paint(widget):
        out['paint'] = paints
    kids = [k for k in (_describe(c, root) for c in children(widget) if not isinstance(c, (Gtk.Menu, Gtk.Popover))) if k]
    if kids:
        out['kids'] = kids
    return out


def dump(widget=None):
    widget = widget or windows()[0]
    return _describe(widget, widget)


def scheme(dark):
    """Switches the program between light and dark."""
    Gtk.Settings.get_default().set_property('gtk-application-prefer-dark-theme', dark)


FLAGS = {'hover': Gtk.StateFlags.PRELIGHT, 'pressed': Gtk.StateFlags.ACTIVE | Gtk.StateFlags.PRELIGHT, 'focus': Gtk.StateFlags.FOCUSED, 'checked': Gtk.StateFlags.CHECKED,
         'selected': Gtk.StateFlags.SELECTED, 'mixed': Gtk.StateFlags.INCONSISTENT}


def force(widget, state):
    """Makes a widget look hovered, pressed, focused… without touching it."""
    if state == 'disabled':
        widget.set_sensitive(False)
    elif state in FLAGS:
        for each in walk(widget) if state in ('checked', 'mixed', 'hover', 'pressed') else [widget]:
            each.set_state_flags(FLAGS[state], False)


def both(widget=None, path=None):
    """dump() in light and in dark. `path`: also save the light picture."""
    widget = widget or windows()[0]
    out = []
    for dark in (False, True):
        scheme(dark)
        for _ in range(60):
            if not GLib.MainContext.default().iteration(False):
                break
        out.append(dump(widget))
        if path and not dark:
            picture(widget, path)
    scheme(False)
    return out


def icon_source(name, size=16):
    """The picture behind an icon name: ('svg', text, path) or ('png', base64, path)."""
    import base64
    info = Gtk.IconTheme.get_default().lookup_icon(name, size, 0)
    path = info and info.get_filename()
    if not path:
        return None
    ok, data, _ = Gio.File.new_for_uri(path[path.index('resource:'):] if 'resource:' in path else f"{'resource' if path.startswith('/org/') else 'file'}://{path}").load_contents(None)
    return ['svg', data.decode(), path] if path.endswith('.svg') else ['png', base64.b64encode(data).decode(), path]
