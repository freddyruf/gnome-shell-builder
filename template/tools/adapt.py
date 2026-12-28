"""Opens the main surfaces on other screens and with other preferences, and says what does not fit.

    python3 tools/adapt.py                      every case; pictures in shots/adapt/
    python3 tools/adapt.py small large-text     only these; --list prints them all
    python3 tools/adapt.py --stock small        the same on Ubuntu as it ships

The drawing shows one screen with one person's settings. These are the others."""
import argparse
import sys
import tempfile
from pathlib import Path

import build
from desktop import Desktop
from shoot import shoot
from surfaces import Surfaces

LOOK = ('desktop', 'overview', 'app-grid', 'quick-settings', 'date-menu', 'banner', 'osd-volume', 'power-off', 'lock', 'unlock')
INTERFACE, DOCK = '[org/gnome/desktop/interface]', '[org/gnome/shell/extensions/dash-to-dock]'
# name → (what it stands for, how the desktop starts)
CASES = {
    'small': ('1366 × 768, a small laptop', {'size': '1366x768'}),
    'wide': ('3440 × 1440, a very wide screen', {'size': '3440x1440'}),
    'tall': ('1080 × 1920, a screen on its side', {'size': '1080x1920'}),
    'scaled': ('3840 × 2160 at 200 %', {'size': '3840x2160'}),
    'two-screens': ('1920 × 1080 with a smaller screen next to it', {'monitors': ['1280x1024']}),
    'large-text': ('text at 150 %', {'dconf': [INTERFACE, 'text-scaling-factor=1.5']}),
    'right-to-left': ('Arabic, Hebrew: everything is mirrored', {'env': {'CLUTTER_TEXT_DIRECTION': 'rtl'}}),
    'high-contrast': ('high contrast, from the accessibility settings', {'dconf': ['[org/gnome/desktop/a11y/interface]', 'high-contrast=true']}),
    'preferences': ('green accent, dock on the right with large icons, long clock, battery percentage',
                    {'dconf': [INTERFACE, "accent-color='green'", 'clock-show-weekday=true', 'clock-show-seconds=true', 'show-battery-percentage=true',
                               DOCK, "dock-position='RIGHT'", 'dash-max-icon-size=64']}),
    'plain-computer': ('no battery, Wi-Fi, mobile network, Bluetooth', {'env': {'GSB_PLAIN': '1'}}),
}

SCALE = '''const name = 'org.gnome.Mutter.DisplayConfig', path = '/org/gnome/Mutter/DisplayConfig';
const call = (method, values) => new Promise((done, failed) => Gio.DBus.session.call(name, path, name, method, values, null, Gio.DBusCallFlags.NONE, 5000, null,
    (bus, answer) => { try { done(bus.call_finish(answer)); } catch (e) { failed(e); } }));
const [serial, [[[connector], [[mode]]]]] = (await call('GetCurrentState', null)).recursiveUnpack();
await call('ApplyMonitorsConfig', new GLib.Variant('(uua(iiduba(ssa{sv}))a{sv})', [serial, 1, [[0, 0, 2, 0, true, [[connector, mode, {}]]]], {}]));
await until(() => Main.layoutManager.primaryMonitor.width === 1920); await sleep(500)'''

# Buttons and texts that are off the screen, texts that are cut, buttons that work while the screen is locked. Lists scroll and workspaces lie next to the screen: their place says nothing.
MISFITS = '''const found = new Set(), screens = Main.layoutManager.monitors;
const box = a => { const e = a.get_transformed_extents(); return [e.origin.x, e.origin.y, e.origin.x + e.size.width, e.origin.y + e.size.height]; };
const inside = ([a, b, c, d], [e, f, g, h]) => a >= e - 1 && b >= f - 1 && c <= g + 1 && d <= h + 1;
const name = a => a.text || a.label || a.accessible_name || a.get_name() || a.style_class || a.constructor.name;
const look = (actor, place, app) => {
    if (!actor.mapped || !actor.opacity || actor === global.window_group || /^(Meta_|Workspace|Thumbnails|Keyboard)/.test(actor.constructor.name)) return;
    if (actor instanceof St.ScrollView) place = false;
    if (actor instanceof St.Widget && actor.has_style_class_name('overview-icon')) app = true;  // its name is shown whole when the pointer is over it
    const text = actor instanceof Clutter.Text && actor.text && !(actor.get_parent() instanceof St.Entry);
    if (place && (text || actor instanceof St.Button || actor instanceof St.Entry) && !screens.some(m => inside(box(actor), [m.x, m.y, m.x + m.width, m.y + m.height])))
        found.add(`off the screen: ${name(actor)}`);
    if (text && actor.width && actor.height) {  // the lock screen keeps the login name at size 0
        if (actor.get_layout().get_pixel_size()[1] / actor.get_resource_scale() > actor.height + 1) found.add(`cut in height: ${actor.text}`);
        if (!actor.line_wrap && !app && actor.width < actor.get_preferred_width(-1)[1] / 2) found.add(`less than half can be read: ${actor.text}`);
    }
    actor.get_children().forEach(child => look(child, place, app));
};
look(Main.layoutManager.uiGroup, true, false);
if (Main.sessionMode.isLocked) {  // a part of yours that stands above the lock screen works without a password
    const {screenShieldGroup, keyboardBox} = Main.layoutManager, shells = Object.values(Main.sessionMode.panel).flat().map(role => Main.panel.statusArea[role]);
    const press = actor => {
        if (!actor.mapped || !actor.opacity || [screenShieldGroup, keyboardBox, ...shells].includes(actor)) return;
        if (actor.reactive && (actor instanceof St.Button || actor.menu)) found.add(`works on the lock screen, without a password: ${name(actor)}`);
        actor.get_children().forEach(press);
    };
    press(Main.layoutManager.uiGroup);
}
return [...found]'''


def misfits(desktop):
    return desktop.js(MISFITS)


def adapt(case, design, out):
    """Opens the surfaces in one case and saves their pictures. Returns what is wrong, one line for each thing."""
    (Path(out) / case).mkdir(parents=True, exist_ok=True)
    wrong = []
    with Desktop(design=design, **CASES[case][1]) as desktop:
        if case == 'scaled':
            desktop.js(SCALE)
        surfaces = Surfaces(desktop)
        for name in LOOK:
            _, errors = shoot(surfaces, name, Path(out) / case, schemes=('light',), look=lambda: wrong.extend(f'{name}: {m}' for m in misfits(desktop)))
            wrong += [f'{name}: {e}' for e in errors]
    return wrong


if __name__ == '__main__':
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument('cases', nargs='*')
    options.add_argument('--out', help='folder, normally shots/adapt/')
    for flag in ('stock', 'list'):
        options.add_argument(f'--{flag}', action='store_true')
    given = options.parse_args()
    if given.list:
        print(*(f'{name:16}{title}' for name, (title, _) in CASES.items()), sep='\n')
        sys.exit()
    if unknown := set(given.cases) - set(CASES):
        sys.exit(f'Unknown: {", ".join(unknown)}. See --list')
    failed = False
    with tempfile.TemporaryDirectory(prefix='gsb-') as folder:
        try:
            design = None if given.stock else build.build(Path(folder) / 'design')
        except build.Changed as problem:
            sys.exit(f'Not built: {problem}')
        for case in given.cases or CASES:
            wrong = adapt(case, design, given.out or build.ROOT / 'shots' / ('stock/adapt' if given.stock else 'adapt'))
            print(f'{case}: {"fits" if not wrong else ""}', *wrong, sep='\n    ', flush=True)
            failed |= bool(wrong)
    sys.exit(failed)
