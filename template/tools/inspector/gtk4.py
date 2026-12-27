"""Reads a GTK 4 window: its widgets, and exactly what each one draws."""
import re

import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Gsk', '4.0')
from gi.repository import Gdk, Gio, GLib, GObject, Graphene, Gsk, Gtk  # noqa: E402

Kind = Gsk.RenderNodeType


def _r(n):
    n = round(n, 2)
    return int(n) if n == int(n) else n


def _hex(c):
    alpha = c.alpha
    # Colours that the style computes in Oklab arrive unconverted. Their lightness is exactly 0.5 or 0.85, which no 8-bit colour is.
    if min(abs(c.red - .5), abs(c.red - .85)) < 1e-4:
        light, a, b = c.red, c.green, c.blue
        l, m, s = (light + .3963377774 * a + .2158037573 * b) ** 3, (light - .1055613458 * a - .0638541728 * b) ** 3, (light - .0894841775 * a - 1.291485548 * b) ** 3
        rgb = (4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.707614701 * s)
        c = Gdk.RGBA()
        c.red, c.green, c.blue = (12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055 for v in (max(0, v) for v in rgb))
        c.alpha = alpha
    return '#' + ''.join(f'{max(0, min(255, round(v * 255))):02x}' for v in (c.red, c.green, c.blue, c.alpha))


def children(widget):
    child = widget.get_first_child()
    while child:
        yield child
        child = child.get_next_sibling()


def walk(widget):
    yield widget
    for child in children(widget):
        yield from walk(child)


def windows():
    """Visible top-level windows, last opened first."""
    return [w for w in Gtk.Window.get_toplevels() if w.get_mapped()][::-1]


def everything():
    for window in windows():
        yield from walk(window)


def words(widget):
    """The text a person would use to name a widget."""
    for name in ('label', 'title', 'text', 'tooltip-text', 'icon-name'):
        if widget.find_property(name):
            value = widget.get_property(name)
            if isinstance(value, str) and value:
                yield value.replace('_', '') if name == 'label' else value


def find(text=None, kind=None, n=0, mapped=True, cls=None):
    found = [w for w in everything() if (not mapped or w.get_mapped()) and (not kind or type(w).__name__.endswith(kind) or w.get_css_name() == kind)
             and (not cls or w.has_css_class(cls)) and (text is None or text in words(w))]
    if len(found) <= n:
        raise LookupError(f'no widget {text or ""} {kind or ""} {cls or ""} [{n}]')
    return found[n]


def press(text=None, kind=None, n=0, cls=None):
    """Activates the button, row or menu item that carries this text."""
    widget = target = text if isinstance(text, Gtk.Widget) else find(text, kind, n, cls=cls)
    while widget:
        if isinstance(widget, Gtk.Switch):
            widget.set_active(not widget.get_active())
            return True
        if isinstance(widget, (Gtk.MenuButton,)):
            widget.popup()
            return True
        if isinstance(widget, Gtk.ListBoxRow):
            box = widget.get_parent()
            if isinstance(box, Gtk.ListBox) and box.get_selection_mode() != Gtk.SelectionMode.NONE:
                box.select_row(widget)
            widget.activate()
            return True
        if isinstance(widget, (Gtk.Button, Gtk.CheckButton)) or widget.get_css_name() == 'modelbutton':
            if widget.get_css_name() == 'modelbutton':
                widget.emit('clicked')
            else:
                widget.activate()
            return True
        widget = widget.get_parent()
    return target.activate()


def act(name, value=None, on=None):
    """Runs an action such as 'win.about'."""
    param = GLib.Variant.parse(None, value) if value else None
    for widget in ([on] if on else windows()):
        if widget.activate_action(name, param):
            return True
        focus = widget.get_focus() if isinstance(widget, Gtk.Window) else None
        if focus and focus.activate_action(name, param):
            return True
    group, _, short = name.partition('.')
    app = Gtk.Application.get_default()
    if group == 'app' and app and app.lookup_action(short):
        app.activate_action(short, param)
        return True
    raise LookupError(name)


def popovers():
    return [w for w in everything() if isinstance(w, Gtk.Popover) and w.get_mapped()]


def _paint_text(node, x, y, out):
    font, glyphs = node.get_font(), node.get_num_glyphs()
    d = font.describe()
    ox, oy = node.get_offset().x, node.get_offset().y
    out.append({'k': 'text', 'font': d.get_family(), 'size': _r(d.get_size() / 1024 * (1 if d.get_size_is_absolute() else 96 / 72)), 'weight': int(d.get_weight()),
                'italic': d.get_style().value_nick != 'normal', 'color': _hex(node.get_color()), 'at': [_r(x + ox), _r(y + oy)], 'glyphs': glyphs})


class _Paint:
    """Collects what a render node draws, grouped by the widget that drew it."""

    def __init__(self):
        self.by_widget, self.names = {}, {}

    def read(self, node, x=0.0, y=0.0, owner=None, alpha=1.0, radius=None, scale=1.0):
        kind = node.get_node_type()
        out = self.by_widget.setdefault(owner, [])
        go = lambda child, **k: self.read(child, **{'x': x, 'y': y, 'owner': owner, 'alpha': alpha, 'radius': radius, 'scale': scale, **k})  # noqa: E731
        b = node.get_bounds()
        box = [_r(x + b.origin.x), _r(y + b.origin.y), _r(b.size.width), _r(b.size.height)]

        def put(k, **more):
            item = {'k': k, 'box': box, **more}
            if alpha < 1:
                item['alpha'] = round(alpha, 3)
            if radius:
                item['clip'] = radius
            out.append(item)
        if kind == Kind.DEBUG_NODE:
            message = node.get_message()
            if message.startswith('RenderNode for '):
                name, pointer = message[15:].rsplit(' ', 1)
                owner = pointer
                self.names[pointer] = name
            go(node.get_child(), owner=owner)
        elif kind == Kind.CONTAINER_NODE:
            for i in range(node.get_n_children()):
                go(node.get_child(i))
        elif kind == Kind.TRANSFORM_NODE:
            transform = node.get_transform()
            if transform.get_category() >= Gsk.TransformCategory['2D_AFFINE']:
                sx, _sy, dx, dy = transform.to_affine()
                go(node.get_child(), x=x + dx, y=y + dy, scale=scale * sx) if sx == 1 else put('transformed', what=transform.to_string())
                if sx != 1:
                    go(node.get_child(), x=x + dx, y=y + dy, scale=scale * sx)
            else:
                put('transformed', what=transform.to_string())
                go(node.get_child())
        elif kind == Kind.OPACITY_NODE:
            go(node.get_child(), alpha=alpha * node.get_opacity())
        elif kind == Kind.COLOR_NODE:
            put('fill', color=_hex(node.get_color()))
        elif kind == Kind.BORDER_NODE:
            outline = node.get_outline()
            put('border', widths=[_r(v) for v in node.get_widths()], colors=[_hex(c) for c in node.get_colors()], radius=_corners(outline))
        elif kind in (Kind.OUTSET_SHADOW_NODE, Kind.INSET_SHADOW_NODE):
            outline = node.get_outline()
            o = outline.bounds
            put('shadow' if kind == Kind.OUTSET_SHADOW_NODE else 'inset', color=_hex(node.get_color()), dx=_r(node.get_dx()), dy=_r(node.get_dy()),
                spread=_r(node.get_spread()), blur=_r(node.get_blur_radius()), radius=_corners(outline),
                outline=[_r(x + o.origin.x), _r(y + o.origin.y), _r(o.size.width), _r(o.size.height)])
        elif kind == Kind.ROUNDED_CLIP_NODE:
            clip = node.get_clip()
            c = clip.bounds
            go(node.get_child(), radius=[_r(x + c.origin.x), _r(y + c.origin.y), _r(c.size.width), _r(c.size.height), _corners(clip)])
        elif kind == Kind.CLIP_NODE:
            go(node.get_child())
        elif kind == Kind.TEXT_NODE:
            _paint_text(node, x, y, out)
            if alpha < 1:
                out[-1]['alpha'] = round(alpha, 3)
        elif kind in (Kind.LINEAR_GRADIENT_NODE, Kind.REPEATING_LINEAR_GRADIENT_NODE):
            s, e = node.get_start(), node.get_end()
            put('gradient', at=[_r(x + s.x), _r(y + s.y), _r(x + e.x), _r(y + e.y)], stops=[[_r(c.offset), _hex(c.color)] for c in node.get_color_stops()])
        elif kind == Kind.SHADOW_NODE:
            go(node.get_child())
        elif kind == Kind.COLOR_MATRIX_NODE:
            m = node.get_color_matrix()
            put('matrix', offset=[round(v, 3) for v in (node.get_color_offset().get_x(), node.get_color_offset().get_y(), node.get_color_offset().get_z(), node.get_color_offset().get_w())])
            del m
            go(node.get_child())
        elif kind == Kind.MASK_NODE:
            put('mask')
            go(node.get_source())
            go(node.get_mask())
        elif kind == Kind.FILL_NODE:
            put('path', d=node.get_path().to_string(), rule=node.get_fill_rule().value_nick, scale=scale, at=[_r(x), _r(y)])
            go(node.get_child())
        elif kind == Kind.STROKE_NODE:
            s = node.get_stroke()
            put('stroke', d=node.get_path().to_string(), width=_r(s.get_line_width()), scale=scale, at=[_r(x), _r(y)])
            go(node.get_child())
        elif kind in (Kind.TEXTURE_NODE, Kind.TEXTURE_SCALE_NODE):
            t = node.get_texture()
            put('texture', size=[t.get_width(), t.get_height()])
        elif kind == Kind.CAIRO_NODE:
            put('cairo')
        elif kind == Kind.SUBSURFACE_NODE or kind in (Kind.BLUR_NODE, Kind.REPEAT_NODE):
            go(node.get_child())
        elif kind == Kind.CROSS_FADE_NODE:
            go(node.get_end_child())
        elif kind == Kind.BLEND_NODE:
            go(node.get_bottom_child())
            go(node.get_top_child())
        else:
            put(kind.value_nick)


def _corners(rounded):
    c = [_r(size.width) for size in rounded.corner]
    return c[0] if len(set(c)) == 1 else c


def node_of(widget):
    paintable, snapshot = Gtk.WidgetPaintable.new(widget), Gtk.Snapshot()
    paintable.snapshot(snapshot, paintable.get_intrinsic_width() or 1, paintable.get_intrinsic_height() or 1)
    return snapshot.to_node()


def picture(widget, path, scale=1):
    """Saves exactly what the widget draws, without the desktop around it."""
    node, native = node_of(widget), widget.get_native()
    if scale != 1:
        node = Gsk.TransformNode.new(node, Gsk.Transform.new().scale(scale, scale))
    native.get_renderer().render_texture(node, None).save_to_png(path)
    b = node.get_bounds()
    return [_r(b.origin.x), _r(b.origin.y), _r(b.size.width), _r(b.size.height)]


STATES = {Gtk.StateFlags.ACTIVE: 'active', Gtk.StateFlags.PRELIGHT: 'hover', Gtk.StateFlags.SELECTED: 'selected', Gtk.StateFlags.INSENSITIVE: 'disabled',
          Gtk.StateFlags.INCONSISTENT: 'mixed', Gtk.StateFlags.CHECKED: 'checked', Gtk.StateFlags.FOCUS_VISIBLE: 'focus', Gtk.StateFlags.BACKDROP: 'backdrop'}
PROPS = ('label', 'title', 'subtitle', 'text', 'placeholder-text', 'tooltip-text', 'icon-name', 'active', 'value', 'fraction', 'spacing', 'orientation', 'xalign',
         'halign', 'valign', 'hexpand', 'homogeneous', 'show-text', 'pixel-size', 'wrap', 'ellipsize', 'use-markup', 'justify', 'title-lines', 'subtitle-lines')


def _address(widget):
    return re.search(r'\(\w+ at (0x\w+)\)', repr(widget))[1]


def _said(view):
    """The words in a GtkCellView: they are drawn, not widgets."""
    model, path, said = view.get_model(), view.get_displayed_row(), []
    if model and path:
        view.get_property('cell-area').apply_attributes(model, model.get_iter(path), False, False)
        said = [c.get_property('text') for c in view.get_cells() if isinstance(c, Gtk.CellRendererText) and c.get_visible()]
    return [s for s in said if s]


def _describe(widget, root, paint):
    ok, b = widget.compute_bounds(root)
    ox, oy = paint.origin  # widgets count from the content, drawings from the outer edge
    if not ok or not widget.get_mapped() or not widget.get_child_visible():
        return None
    out = {'type': type(widget).__name__, 'css': widget.get_css_name(), 'box': [_r(b.origin.x - ox), _r(b.origin.y - oy), _r(b.size.width), _r(b.size.height)]}
    if classes := widget.get_css_classes():
        out['cls'] = classes
    flags = widget.get_state_flags()
    if states := [name for flag, name in STATES.items() if flags & flag and name != 'backdrop']:
        out['state'] = states
    for name in PROPS:
        spec = widget.find_property(name)
        if spec and spec.flags & GObject.ParamFlags.READABLE:
            value = widget.get_property(name)
            if isinstance(value, GObject.GEnum):
                value = value.value_nick
            if value not in (None, '', 'fill') and value is not False and isinstance(value, (str, int, float, bool)):
                out[name] = _r(value) if isinstance(value, float) else value
    if any(grow := [int(widget.compute_expand(o)) for o in (Gtk.Orientation.HORIZONTAL, Gtk.Orientation.VERTICAL)]):
        out['grow'] = grow
    if isinstance(widget, Gtk.Label):
        out['text'] = widget.get_text()
        out['lines'] = widget.get_layout().get_line_count()
        out['ink'] = list(widget.get_layout().get_pixel_size())
    if isinstance(widget, Gtk.CellView):
        out['said'] = _said(widget)
    if isinstance(widget, Gtk.TextView):
        view, text = widget.get_visible_rect(), widget.get_buffer()
        end = widget.get_iter_at_location(view.x + view.width, view.y + view.height)
        out['text'] = text.get_text(text.get_start_iter(), end[1] if isinstance(end, tuple) else end, False)[:4000]
    if isinstance(widget, Gtk.Image) and not out.get('icon-name'):
        icon = widget.get_gicon()
        if icon:
            out['icon-name'] = icon.to_string()
    if paints := paint.by_widget.get(_address(widget)):
        out['paint'] = paints
    kids = [k for k in (_describe(c, root, paint) for c in children(widget) if not isinstance(c, Gtk.Native)) if k]
    if kids:
        out['kids'] = kids
    return out


def dump(widget=None):
    """The whole window (or widget) as nested data: every widget with its box, text, state and what it paints."""
    widget = widget or windows()[0]
    paint = _Paint()
    paint.read(node_of(widget))
    b = widget.compute_bounds(widget)[1]
    paint.origin = b.origin.x, b.origin.y
    tree = _describe(widget, widget, paint)
    tree['unowned'] = paint.by_widget.get(None, [])
    return tree


def scheme(dark):
    """Switches the program between light and dark."""
    try:
        gi.require_version('Adw', '1')
        from gi.repository import Adw
        manager = Adw.StyleManager.get_default()
        manager.set_color_scheme(Adw.ColorScheme.FORCE_DARK if dark else Adw.ColorScheme.FORCE_LIGHT)
    except (ValueError, ImportError):
        Gtk.Settings.get_default().set_property('gtk-application-prefer-dark-theme', dark)


FLAGS = {'hover': Gtk.StateFlags.PRELIGHT, 'pressed': Gtk.StateFlags.ACTIVE | Gtk.StateFlags.PRELIGHT, 'disabled': Gtk.StateFlags.INSENSITIVE,
         'focus': Gtk.StateFlags.FOCUSED | Gtk.StateFlags.FOCUS_VISIBLE | Gtk.StateFlags.FOCUS_WITHIN, 'checked': Gtk.StateFlags.CHECKED, 'selected': Gtk.StateFlags.SELECTED,
         'mixed': Gtk.StateFlags.INCONSISTENT}


def force(widget, state):
    """Makes a widget look hovered, pressed, focused… without touching it."""
    if state == 'disabled':
        widget.set_sensitive(False)
    elif state in FLAGS:
        for each in walk(widget) if state in ('checked', 'mixed') else [widget]:
            each.set_state_flags(FLAGS[state], False)


def both(widget=None, path=None):
    """dump() in light and in dark. `path`: also save the light picture."""
    widget = widget or windows()[0]
    out = []
    for dark in (False, True):
        scheme(dark)
        context, end = GLib.MainContext.default(), GLib.get_monotonic_time() + 2_000_000
        for _ in range(60):
            if not context.iteration(False):
                break
        while not node_of(widget) and GLib.get_monotonic_time() < end:  # not drawn yet
            context.iteration(False)
            GLib.usleep(5000)
        out.append(dump(widget))
        if path and not dark:
            picture(widget, path)
    scheme(False)
    return out


def icon_source(name, size=16):
    """The picture behind an icon name: ('svg', text) or ('png', base64)."""
    import base64
    if name.startswith('asset:'):  # drawn by the style sheet, not by the icon theme
        return ['svg', Gio.resources_lookup_data(f'/org/gnome/Adwaita/styles/assets/{name[6:]}.svg', 0).get_data().decode(), name]
    theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
    if not theme.has_icon(name):
        return None
    file = theme.lookup_icon(name, None, size, 1, Gtk.TextDirection.NONE, 0).get_file()
    ok, data, _ = file.load_contents(None)
    path = file.get_uri()
    return ['svg', data.decode(), path] if path.endswith('.svg') else ['png', base64.b64encode(data).decode(), path]
