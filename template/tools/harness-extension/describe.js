// Turns what is on screen into plain data: position, text, icon, state and computed style of every visible actor.
import Clutter from 'gi://Clutter';
import Pango from 'gi://Pango';
import St from 'gi://St';

const round = n => Math.round(n * 10) / 10;
const hex = c => `#${[c.red, c.green, c.blue, c.alpha].map(v => v.toString(16).padStart(2, '0')).join('')}`;

// Pango.Weight has no name for the in-between weights of variable fonts, and reading one throws.
function weight(font) {
    try {
        return font.get_weight();
    } catch (e) {
        return Number(`${e}`.match(/\d+/)[0]);
    }
}

function style(actor) {
    let node;
    try {
        node = actor.get_theme_node();
    } catch {
        return {};
    }
    const out = {};
    const bg = node.get_background_color();
    if (bg.alpha)
        out.bg = hex(bg);
    const [isGradient, kind, from, to] = node.get_background_gradient();
    if (isGradient && kind)
        out.gradient = [kind, hex(from), hex(to)];
    const image = node.get_background_image();
    if (image)
        out.image = image.get_basename();
    const corners = [St.Corner.TOPLEFT, St.Corner.TOPRIGHT, St.Corner.BOTTOMRIGHT, St.Corner.BOTTOMLEFT].map(c => node.get_border_radius(c));
    if (corners.some(Boolean))
        out.radius = corners.every(c => c === corners[0]) ? corners[0] : corners;
    const width = node.get_border_width(St.Side.TOP);
    if (width && node.get_border_color(St.Side.TOP).alpha)
        out.border = [width, hex(node.get_border_color(St.Side.TOP))];
    const shadow = node.get_box_shadow();
    if (shadow)
        out.shadow = [shadow.xoffset, shadow.yoffset, shadow.blur, shadow.spread, hex(shadow.color), shadow.inset];
    const pad = [St.Side.TOP, St.Side.RIGHT, St.Side.BOTTOM, St.Side.LEFT].map(s => node.get_padding(s));
    if (pad.some(Boolean))
        out.pad = pad;
    out.color = hex(node.get_foreground_color());
    const font = node.get_font();
    out.font = [font.get_family(), round(font.get_size() / Pango.SCALE * (font.get_size_is_absolute() ? 1 : 96 / 72)), weight(font)];
    return out;
}

function iconName(icon) {
    return icon.icon_name ?? icon.gicon?.names?.[0] ?? icon.gicon?.get_file?.()?.get_basename() ?? null;
}

/** Describes an actor and everything visible inside it, positions relative to the parent. */
export function describe(actor, parent = null) {
    if (!actor.mapped || actor.opacity === 0)
        return null;
    const [x, y] = actor.get_transformed_position(), [w, h] = actor.get_transformed_size();
    // Menus hang from an actor without a size of its own.
    if (![x, y, w, h].every(Number.isFinite) || (w < 1 || h < 1) && !actor.get_n_children())
        return null;
    const [px, py] = parent ?? [0, 0];
    const out = {type: actor.constructor.name.replace(/^.*_/, ''), box: [round(x - px), round(y - py), round(w), round(h)]};
    if (actor.name)
        out.name = actor.name;
    if (actor.opacity < 255)
        out.opacity = round(actor.opacity / 255);
    if (actor instanceof St.Widget) {
        if (actor.style_class)
            out.cls = actor.style_class;
        const pseudo = actor.get_style_pseudo_class();
        if (pseudo)
            out.state = pseudo;
        out.style = style(actor);
    }
    if (actor instanceof St.Label || actor instanceof Clutter.Text)
        out.text = actor.text;
    if (actor instanceof Clutter.Text) {
        const pango = actor.get_layout(), [left, top] = actor.get_layout_offsets();
        out.lines = pango.get_line_count();
        out.ink = pango.get_pixel_size();
        out.at = [round(left), round(top + pango.get_baseline() / Pango.SCALE)];
    }
    if (actor instanceof St.Icon) {
        out.icon = iconName(actor);
        out.size = actor.icon_size;
    }
    if (actor instanceof St.DrawingArea) {
        out.drawn = true;
        let dock = actor;
        while (dock && !dock._dot)
            dock = dock.get_parent();
        if (dock)  // the dots of running apps in Ubuntu's dock
            out.dots = [dock.running ? Math.min(dock.windowsCount || 1, 4) : 0, actor.width / 22, hex(dock._dot.get_theme_node().get_background_color())];
        const node = actor.get_theme_node(), [known, height] = node.lookup_length('-barlevel-height', false);
        if (known) {  // a slider or a level: described, so that it can be drawn again
            const colour = name => hex(node.get_color(name));
            const [round_, radius] = node.lookup_length('-slider-handle-radius', false);
            out.level = {value: actor.value / (actor.maximumValue || 1), height, active: colour('-barlevel-active-background-color'), back: colour('-barlevel-background-color'),
                handle: round_ ? [radius, hex(node.get_foreground_color())] : null};
        }
    }
    if (actor.constructor === Clutter.Actor && actor.content && !(actor.get_parent() instanceof St.Icon))
        out.drawn = true;  // a picture from a file, such as the logo of the login screen
    if (actor.has_clip || actor.clip_to_allocation || actor instanceof St.ScrollView || actor instanceof St.Viewport)
        out.clips = true;
    out.grow = [actor.needs_expand(Clutter.Orientation.HORIZONTAL), actor.needs_expand(Clutter.Orientation.VERTICAL)].map(Number);
    out.align = [actor.x_align, actor.y_align];
    if (actor instanceof St.Entry && actor.hint_text)
        out.hint = actor.hint_text;
    const layout = actor.layout_manager;
    if (layout instanceof Clutter.BoxLayout) {
        out.flow = layout.orientation === Clutter.Orientation.VERTICAL ? 'v' : 'h';
        out.gap = layout.spacing;
    }
    const kids = actor.get_children().map(c => describe(c, [x, y])).filter(Boolean);
    if (kids.length)
        out.kids = kids;
    else if (w < 1 || h < 1)
        return null;
    return out;
}
