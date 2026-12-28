# Rebuilding whole parts of the Shell

For drawings that do not restyle Ubuntu but replace it: a control centre with a dial, a dock in two blocks, a calendar in one column, a volume display nobody has seen before. Nothing here is a limit of GNOME: the Shell is JavaScript, and your code runs inside it with the same rights as its own.

The rule that keeps such a desktop alive: **replace the face, keep the engine.** GNOME's Wi-Fi toggle knows how to scan, ask for a password and report an error. A drawing says nothing about that, and you do not have to write it: the toggle goes on working out of sight, your tile shows what it knows and passes the click on.

- [Four ways to take over a part](#four-ways) · [Before you write code](#before-you-write-code) · [Where the engine is](#where-the-engine-is)
- Code that has been run on GNOME Shell 50, tested like the recipes: [Control centre](#control-centre) · [Dock from nothing](#dock-from-nothing) · [Volume display](#volume-display) · [Calendar in one column](#calendar-in-one-column) · [Fixed composition](#fixed-composition)
- [Order of the work](#order-of-the-work) · [What gets lost](#what-gets-lost)

## Four ways

From the cheapest to the most expensive. Choose for each part, not for the whole desktop: one panel usually mixes them.

| Way | What you do | When | Cost at the next GNOME version |
|---|---|---|---|
| **Restyle** | CSS on the Shell's actors | same pieces, same places | almost none |
| **Borrow** | take the Shell's actor out of its box and put it in yours | the piece is right, its place is not: the list of notifications, the calendar, the row with power and lock | low: a name that moved |
| **Mirror** | hide the Shell's actor, draw your own, bind the two | the piece looks or moves differently: tiles, dials, a slider that is now a knob | low: you use its properties, not its insides |
| **Stand in** | an object of yours with the same methods, put where the Shell looks for its own | others call the part: volume display, window switcher | medium: the methods can change |

Never delete the original and write its logic again. Permissions, wrong passwords, devices that disappear, languages, screen readers: that is what you would lose, and no picture would show it.

## Before you write code

1. **List what the old part does**, from the surfaces of `tools/shoot.py --list` and from its code (`build.stock('ui/…')`), and give each function a place in the new one. Add this table to `design/CHANGES.md`:

   ```markdown
   | Quick settings today | In the drawing |
   |---|---|
   | Wi-Fi: on/off, list, password | tile; the list opens in its place |
   | Sound output, with the list of devices | dial; the arrow under it opens the list |
   | Microphone, only while something records | **not drawn** → second dial, same style |
   | Battery, screenshot, settings, lock, power | top row |
   | Items that extensions add | **not drawn** → more tiles |
   ```

   Every "not drawn" is a question for the person, all of them together, each with your proposal. A function without a place is a bug that they will find on the first day.
2. **Split the drawing** into pieces that repeat (tile, dial, page) and write each one once. A component of the drawing is a function or a class in `shell/js/`.
3. **Ask for the states** that a picture does not show: nothing connected, forty networks, no battery, a name three times as long, pressed, focused. Where there is no answer, keep what Ubuntu does in the new shape.

## Where the engine is

| Part | Object that knows and does | How to take over | Do not lose |
|---|---|---|---|
| Quick settings | `Main.panel.statusArea.quickSettings`: `menu._grid` holds the toggles (`title`, `subtitle`, `gicon`, `checked`, `clicked`, `menu`) and the sliders (`slider.value`) | mirror: [Control centre](#control-centre) | items that arrive later, the submenus, the icons in the bar |
| Volume, brightness, … display | `Main.osdWindowManager._osdWindows`, one for each screen: `setIcon`, `setLabel`, `setLevel`, `setMaxLevel`, `show`, `cancel` | change its inside: [Volume display](#volume-display) | one window more for each new screen |
| Dock | `AppFavorites.getAppFavorites()`, `Shell.AppSystem.get_default()`; icons with menu, dot and drag: `AppIcon` in `appDisplay.js` | [Dock from nothing](#dock-from-nothing), or the Shell's `Dash` in [recipes](recipes.md#own-dock) | favourites by drag, the overview's own dash |
| Clock menu | `Main.panel.statusArea.dateMenu`: `_messageList`, `_calendar`, `_date`, `_eventsItem`, `_clocksItem`, `_weatherItem` | borrow: [Calendar](#calendar-in-one-column) | groups that open, "Clear", media players |
| One notification | `NotificationMessage`, `MediaMessage`, `NotificationMessageGroup` in `messageList.js` | `overrideMethod(…prototype, '_init')`, then move its children | actions, close, expand, urgent ones |
| Window in the overview | `WindowPreview` in `windowPreview.js` | override `_init`, add children | close button, drag to another workspace |
| Search | `SearchResultsView` in `search.js`, `Main.overview._overview.controls._searchController` | restyle, or borrow its lists | the providers of the apps |
| App grid, folders | `Main.overview._overview.controls.appDisplay`, `AppFolderDialog` | [recipes](recipes.md#app-grid); override `AppFolderDialog` `_init` | folders by drag, pages |
| Alt+Tab | `AppSwitcherPopup`, `WindowSwitcherPopup` in `altTab.js`, `SwitcherList` in `switcherPopup.js` | override `_init`; keep the key handling | mouse, arrows, Esc |
| Dialogs | `ModalDialog`, `MessageDialogContent`, `Main.endSessionDialog` | restyle; override `open` to reorder | focus on the safe button, Esc, the countdown |
| Lock screen | `UnlockDialog`: `_stack`, `_clock`, `_notificationsBox`, `_authPrompt` | borrow and move, see [recipes](recipes.md#created-later) | never touch how the password is checked |
| Screenshot | `Main.screenshotUI`: `_panel`, `_typeButtonContainer`, `_bottomRowContainer`, `_captureButton` | borrow its buttons | recording, the keys |
| On-screen keyboard | `Main.keyboard`, `Keyboard` in `keyboard.js` | restyle: `.keyboard-key` | layouts of other languages, emoji |
| Menu of an app, of the desktop, of a window | `AppMenu`, `BackgroundMenu`, `WindowMenu` | override the constructor's helper methods, or restyle | entries that appear only for some apps |

Names that start with `_` are private: they work, and they are what breaks when GNOME changes. Keep each one in a single place of your code, so that the repair is one line.

## Control centre

Quick settings drawn from scratch: a dial for the volume, a slider for the brightness, square tiles in three columns, submenus that open in place of the tiles. It works with any toggle, also those of extensions, because it reads them instead of naming them.

The menu stays the Shell's: the bar opens it, Super+S works, one menu closes the other. Only its content is yours.

```js
// shell/js/knob.js
import GObject from 'gi://GObject';
import {Slider} from '../slider.js';

const TURN = 270;  // degrees between the lowest and the highest value, open at the bottom
const radians = degrees => degrees * Math.PI / 180;

// The Shell's slider drawn as a knob. Dragging, wheel, arrows, touch and screen readers are the slider's.
export const Knob = GObject.registerClass(
class Knob extends Slider {
    vfunc_repaint() {
        const cr = this.get_context(), node = this.get_theme_node(), [width, height] = this.get_surface_size();
        const radius = Math.min(width, height) / 2, first = radians(270 - TURN / 2), last = first + radians(TURN);
        const at = first + (last - first) * this.value / this.maximumValue;
        const arc = (color, to) => {
            cr.setSourceColor(node.get_color(color));
            cr.arc(0, 0, radius * 0.92, first, to);
            cr.stroke();
        };
        cr.translate(width / 2, height / 2);
        cr.setLineWidth(radius * 0.12);
        arc('-knob-track', last);
        if (this.value > 0)
            arc('-knob-value', at);
        cr.setSourceColor(node.get_color('-knob-body'));
        cr.arc(0, 0, radius * 0.74, 0, 2 * Math.PI);
        cr.fill();
        cr.setSourceColor(node.get_foreground_color());
        cr.moveTo(radius * 0.36 * Math.cos(at), radius * 0.36 * Math.sin(at));
        cr.lineTo(radius * 0.62 * Math.cos(at), radius * 0.62 * Math.sin(at));
        cr.stroke();
        cr.$dispose();
    }

    // The slider calls this with the place of the pointer, inside the actor.
    _moveHandle(x, y) {
        const degrees = Math.atan2(x - this.width / 2, this.height / 2 - y) * 180 / Math.PI;  // 0 is up
        this.value = Math.clamp((degrees + TURN / 2) / TURN, 0, 1) * this.maximumValue;
    }
});
```

A knob that is a photograph works the same way: leave `vfunc_repaint` empty, put the picture in a child with `pivot_point` in the middle, and turn it with `rotation_angle_z` on `notify::value`.

```js
// shell/js/control-centre.js
import Atk from 'gi://Atk';
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import St from 'gi://St';
import * as Main from '../main.js';
import {Slider} from '../slider.js';
import {Knob} from './knob.js';

const COLUMNS = 3;
const {SYNC_CREATE, BIDIRECTIONAL} = GObject.BindingFlags;
const column = (style_class, ...children) => {
    const box = new St.BoxLayout({style_class, orientation: Clutter.Orientation.VERTICAL, x_expand: true});
    children.forEach(child => box.add_child(child));
    return box;
};

// An item has its icon in `gicon` or in `icon_name`.
function iconOf(item, style_class) {
    const icon = new St.Icon({style_class, x_align: Clutter.ActorAlign.START});
    const sync = () => item.gicon ? (icon.gicon = item.gicon) : (icon.icon_name = item.icon_name);
    item.connect('notify::gicon', sync);
    item.connect('notify::icon-name', sync);
    sync();
    return icon;
}

// The arrow that opens an item's own menu: networks, devices, power modes.
function more(item) {
    const button = new St.Button({style_class: 'cc-more', icon_name: 'go-next-symbolic', can_focus: true,
        x_expand: true, y_expand: true, x_align: Clutter.ActorAlign.END, y_align: Clutter.ActorAlign.START});
    item.bind_property('menu-enabled', button, 'visible', SYNC_CREATE);
    item.bind_property('menu-button-accessible-name', button, 'accessible-name', SYNC_CREATE);
    button.connect('clicked', () => item.menu.open());
    return button;
}

// A new face for one of the Shell's toggles: it shows what the toggle knows and passes the click on.
function tile(toggle) {
    const title = new St.Label({style_class: 'cc-title'}), state = new St.Label({style_class: 'cc-state'});
    const button = new St.Button({style_class: 'cc-tile', can_focus: true, x_expand: true, y_expand: true, label_actor: title,
        accessible_role: Atk.Role.TOGGLE_BUTTON, child: column('cc-tile-box', iconOf(toggle, 'cc-icon'), title, state)});
    toggle.bind_property('title', title, 'text', SYNC_CREATE);
    toggle.bind_property('subtitle', state, 'text', SYNC_CREATE);
    toggle.bind_property('checked', button, 'checked', SYNC_CREATE);
    toggle.bind_property('reactive', button, 'reactive', SYNC_CREATE);
    button.connect('clicked', (_button, which) => toggle.emit('clicked', which));
    button.connect('popup-menu', () => toggle.emit('popup-menu'));
    const whole = new St.Widget({layout_manager: new Clutter.BinLayout(), x_expand: true});
    whole.add_child(button);
    if (toggle.menuEnabled !== undefined) {
        const arrow = more(toggle);
        toggle.bind_property('checked', arrow, 'checked', SYNC_CREATE);  // for its colour
        whole.add_child(arrow);
    }
    return whole;
}

// A knob or a slider of yours that moves one of the Shell's sliders, and follows it.
function level(item, mine) {
    for (const property of ['maximum-value', 'overdrive-start', 'value'])
        item.slider.bind_property(property, mine, property, SYNC_CREATE | BIDIRECTIONAL);
    for (const signal of ['drag-begin', 'drag-end'])  // on the second one the Shell plays the sound
        mine.connect(signal, () => item.slider.emit(signal));
    mine.accessible_name = item.slider.accessible_name;
    const icon = new St.Button({style_class: 'cc-mute', child: iconOf(item, 'cc-icon'), y_align: Clutter.ActorAlign.CENTER});
    item.bind_property('icon-reactive', icon, 'reactive', SYNC_CREATE);
    item.bind_property('icon-reactive', icon, 'can-focus', SYNC_CREATE);
    item.bind_property('icon-label', icon, 'accessible-name', SYNC_CREATE);
    icon.connect('clicked', () => item.emit('icon-clicked'));
    const row = new St.BoxLayout({style_class: 'cc-level', x_expand: true});
    const arrow = more(item);
    arrow.set({x_expand: false, y_expand: false, y_align: Clutter.ActorAlign.CENTER});  // at the end of the row, not in a corner
    [icon, mine, arrow].forEach(child => row.add_child(child));
    item.bind_property('visible', row, 'visible', SYNC_CREATE);
    return row;
}

export function controlCentre(quick) {
    const {menu} = quick, engine = menu._grid;
    const [system] = quick._system.quickSettingsItems, [apps] = quick._backgroundApps.quickSettingsItems;
    const sound = [...quick._volumeOutput.quickSettingsItems, ...quick._volumeInput.quickSettingsItems];
    const control = item => {
        if (!sound.includes(item))
            return new Slider(0);
        const knob = new Knob(0);
        knob.add_style_class_name('cc-knob');
        return knob;
    };

    const layout = new Clutter.GridLayout({column_homogeneous: true, row_homogeneous: true});
    const tiles = new St.Widget({style_class: 'cc-tiles', layout_manager: layout, x_expand: true});
    layout.hookup_style(tiles);  // reads spacing-rows and spacing-columns from the CSS
    const levels = column('cc-levels');
    const face = column('cc-face', levels, tiles);
    const back = new St.Button({style_class: 'cc-back', icon_name: 'go-previous-symbolic', can_focus: true,
        x_align: Clutter.ActorAlign.START, accessible_name: _('Back')});
    back.connect('clicked', () => menu._activeMenu?.close());
    const page = column('cc-page', back);
    page.hide();
    const view = new St.ScrollView({style_class: 'cc', child: column('', face, page),
        hscrollbar_policy: St.PolicyType.NEVER, overlay_scrollbars: true});
    menu.box.insert_child_at_index(view, 0);
    engine.hide();  // hidden, not destroyed: it is still what turns things on and off
    menu._setDimmed = () => {};  // the Shell darkens what is behind a submenu, and here nothing is

    // A low screen or a large text: the panel scrolls.
    menu.connect('open-state-changed', (_menu, open) => {
        const {primaryIndex} = Main.layoutManager, {scale_factor: scale} = St.ThemeContext.get_for_stage(global.stage);
        if (open && primaryIndex >= 0)
            view.style = `max-height: ${Math.round(Main.layoutManager.getWorkAreaForMonitor(primaryIndex).height * 0.94 / scale)}px;`;
    });

    const dressed = new Map();
    const dress = item => {
        const own = item === system || item === apps;
        dressed.set(item, own ? item : item.slider ? level(item, control(item)) : tile(item));
        if (own) {  // borrowed as they are
            engine.remove_child(item);
            face.insert_child_at_index(item, item === system ? 0 : -1);
        } else if (item.slider) {
            levels.add_child(dressed.get(item));
        }
        if (item.menu) {  // its page takes the place of the tiles
            item.menu.actor.clear_constraints();
            item.menu.actor.get_parent()?.remove_child(item.menu.actor);
            page.add_child(item.menu.actor);
            item.menu.connect('open-state-changed', (_menu, open) => {
                face.visible = !open;
                page.visible = open;
            });
        }
        item.connect('notify::visible', arrange);
        item.connect('destroy', () => {
            if (!own)
                dressed.get(item).destroy();
            dressed.delete(item);
            arrange();
        });
    };
    function arrange() {
        const focused = global.stage.key_focus;  // Bluetooth may come or go while somebody is using the keys
        tiles.remove_all_children();
        [...dressed].filter(([item, mine]) => item.visible && mine !== item && !item.slider)
            .forEach(([, mine], i) => layout.attach(mine, i % COLUMNS, Math.floor(i / COLUMNS), 1, 1));
        if (focused && tiles.contains(focused))
            focused.grab_key_focus();
    }
    const dressAll = () => {
        engine.get_children().filter(item => (item.slider || item.title !== undefined || item === system) && !dressed.has(item)).forEach(dress);
        arrange();
    };
    dressAll();
    // Extensions add items later. The menu finishes adding one after this signal.
    engine.connect('child-added', () => GLib.idle_add(GLib.PRIORITY_DEFAULT, () => (dressAll(), GLib.SOURCE_REMOVE)));
}
```

```js
// shell/js/quick.js
import GLib from 'gi://GLib';
import * as Main from '../main.js';

export function quickSettings(change) {
    const {quickSettings: quick} = Main.panel.statusArea;
    GLib.timeout_add(GLib.PRIORITY_DEFAULT, 50, () => {
        if (!quick._backgroundApps?.quickSettingsItems[0]?.get_parent())  // the last one that the Shell adds
            return GLib.SOURCE_CONTINUE;
        change(quick);
        return GLib.SOURCE_REMOVE;
    });
}
```

```js
// shell/js/index.js
import {controlCentre} from './control-centre.js';
import {quickSettings} from './quick.js';

export function enable() {
    quickSettings(controlCentre);
}
```

```css
/* shell/css/11-quick-settings.css */
.cc { width: 25em; }
.cc-face, .cc-page { spacing: 14px; }
.cc-levels { spacing: 10px; }
.cc-level { spacing: 10px; }
.cc-level .slider { width: 8em; }
.cc-level .cc-knob {
  width: 6em;
  height: 6em;
  color: var(--shell-text);
  -knob-body: var(--shell-control);
  -knob-track: var(--shell-control-pressed);
  -knob-value: var(--shell-accent);
}
.cc-tiles { spacing-rows: 10px; spacing-columns: 10px; }
.cc-tile {
  background-color: var(--shell-control);
  color: var(--shell-text);
  border-radius: 14px;
  padding: 12px;
  min-height: 5em;
}
.cc-tile:hover, .cc-tile:focus { background-color: var(--shell-control-hover); }
.cc-tile:checked { background-color: var(--shell-accent); color: var(--shell-on-accent); }
.cc-tile:checked:hover, .cc-tile:checked:focus { background-color: var(--shell-accent-hover); }
.cc-tile-box { spacing: 4px; }
.cc-icon { icon-size: 1.2em; }
.cc-title { font-weight: bold; }
.cc-state { font-size: 0.85em; }
.cc-more, .cc-mute, .cc-back { padding: 8px; border-radius: 999px; }
.cc-more StIcon, .cc-back StIcon { icon-size: 1em; }
.cc-more:checked { color: var(--shell-on-accent); }
.cc-more:checked:hover, .cc-more:checked:focus { background-color: var(--shell-accent-pressed); }
.cc-more:hover, .cc-mute:hover, .cc-back:hover, .cc-more:focus, .cc-mute:focus, .cc-back:focus { background-color: var(--shell-control-hover); }
```

```python
# tests/test_control_centre.py
"""The new face moves the Shell's own controls, and follows them."""
import pytest

TILE = "find(a => a.has_style_class_name?.('cc-tile') && a.label_actor.text === 'Dark Style')"
QUICK = 'const quick = Main.panel.statusArea.quickSettings; '


@pytest.fixture
def centre(surfaces):
    surfaces.open('quick-settings')
    yield surfaces
    surfaces.reset()


def press(centre, actor):
    x, y, width, height = centre.box(actor)
    centre.desktop.click(x + width / 2, y + height / 2)


def test_a_tile_turns_the_real_toggle(centre):
    dark = QUICK + 'return quick._darkMode.quickSettingsItems[0].checked'
    before = centre.desktop.js(dark)
    press(centre, TILE)
    centre.desktop.wait(f'(() => {{ {dark} }})() !== {str(before).lower()}')
    assert centre.desktop.js(f'return {TILE}.checked') is not before
    press(centre, TILE)


def test_the_knob_moves_the_volume_from_the_keyboard(centre):
    volume = QUICK + 'return quick._volumeOutput.quickSettingsItems[0].slider.value'
    centre.desktop.js(QUICK + "quick._volumeOutput.quickSettingsItems[0].slider.value = 0.5; find(a => a.constructor.name.includes('Knob')).grab_key_focus()")
    centre.desktop.key('Left')
    assert centre.desktop.js(volume) == pytest.approx(0.4, abs=0.001)  # the sound server rounds


def test_a_submenu_takes_the_place_of_the_tiles(centre):
    shown = "return [find('.cc-face').visible, find('.cc-page').visible]"
    centre.desktop.js(QUICK + "quick.menu._grid.get_children().find(a => a.title === 'Wi-Fi').menu.open(); await sleep(400)")
    assert centre.desktop.js(shown) == [False, True]
    press(centre, "find('.cc-back')")
    centre.desktop.js('await sleep(400)')
    assert centre.desktop.js(shown) == [True, False]
```

## Dock from nothing

Two blocks that float at the edge: the apps, and the button of the grid. The Shell's `Dash` in [recipes](recipes.md#own-dock) is less code, but it only lies flat at the bottom. This one also stands at the sides, and follows what the person chooses under Settings, Ubuntu Desktop: side, size of the icons, one screen or all.

Each icon is the `AppIcon` of the app grid, which brings the menu, the dot of a running app, middle click for a new window and dragging.

```toml
# project.toml
[shell]
remove_extensions = ["ubuntu-dock@ubuntu.com"]
animation = 1.0
```

```js
// shell/js/dock.js
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import '../dash.js';  // first: it and appDisplay.js import each other, and the other way round the Shell does not start
import * as AppFavorites from '../appFavorites.js';
import {AppIcon} from '../appDisplay.js';
import * as DND from '../dnd.js';
import * as Main from '../main.js';

const {Side} = St;
const ROOM = 16;    // around an icon, in the drawing
const SIZES = [96, 64, 48, 40, 32, 24, 16];
const favorites = AppFavorites.getAppFavorites(), system = Shell.AppSystem.get_default();
const scale = () => St.ThemeContext.get_for_stage(global.stage).scale_factor;

const DockIcon = GObject.registerClass(
class DockIcon extends AppIcon {
    _init(app, side) {
        super._init(app, {showLabel: false, popupMenuSide: side});
        this.accessible_name = app.get_name();
        const name = new St.Label({style_class: 'dash-label', text: app.get_name(), visible: false});
        Main.layoutManager.addTopChrome(name);
        this.connect('destroy', () => name.destroy());
        this.connect('notify::hover', () => {
            name.visible = this.shouldShowTooltip();
            if (!name.visible)
                return;
            const [x, y] = this.get_transformed_position(), gap = 8 * scale();
            const along = (start, size, own) => Math.round(start + (size - own) / 2);
            const spot = {
                [Side.BOTTOM]: [along(x, this.width, name.width), y - name.height - gap],
                [Side.LEFT]: [x + this.width + gap, along(y, this.height, name.height)],
                [Side.RIGHT]: [x - name.width - gap, along(y, this.height, name.height)],
            }[side];
            name.set_position(...spot);
        });
        this.connect('sync-tooltip', () => (name.visible = false));
    }

    // Answers to drag and drop that make sense in the app grid, not here.
    scaleAndFade() {}
    undoScaleAndFade() {}
    handleDragOver() {
        return DND.DragMotionResult.CONTINUE;
    }
    acceptDrop() {
        return false;
    }
});

class Dock {
    constructor(monitor, side, wanted) {
        Object.assign(this, {monitor, side, wanted, icons: new Map()});
        const orientation = side === Side.BOTTOM ? Clutter.Orientation.HORIZONTAL : Clutter.Orientation.VERTICAL;
        const block = name => new St.BoxLayout({style_class: `dock-block ${name}`, orientation, reactive: true});
        this.apps = block('dock-apps');
        this.apps._delegate = this;  // for drag and drop
        this.gridButton = new St.Button({style_class: 'dock-grid', can_focus: true, accessible_name: _('Show Apps'),
            child: new St.Icon({icon_name: 'view-app-grid-symbolic'})});
        this.gridButton.connect('clicked', () => {
            const open = Main.overview.visible && Main.overview.dash.showAppsButton.checked;
            open ? Main.overview.hide() : Main.overview.showApps();
        });
        const second = block('dock-second');
        second.add_child(this.gridButton);
        const row = new St.BoxLayout({style_class: 'dock-row', orientation,
            x_align: Clutter.ActorAlign.CENTER, y_align: Clutter.ActorAlign.CENTER, x_expand: true, y_expand: true});
        row.add_child(this.apps);
        row.add_child(second);
        // As long as the edge, or the Shell would not know which side to keep free of windows. Clicks beside the blocks pass through.
        this.actor = new St.Bin({name: 'dock', style_class: {[Side.BOTTOM]: 'bottom', [Side.LEFT]: 'left', [Side.RIGHT]: 'right'}[side], child: row});
        Main.layoutManager.addChrome(this.actor, {affectsStruts: true, trackFullscreen: true});
        Main.ctrlAltTabManager.addGroup(this.actor, _('Dash'), 'user-bookmarks-symbolic');
        // What is added to the desktop stands above the lock screen, and would open apps there.
        const lock = () => { this.actor.visible = !Main.sessionMode.isLocked; };  // braces: a handler that returns true stops the ones after it
        Main.sessionMode.connectObject('updated', lock, this);
        lock();
        favorites.connectObject('changed', () => this.fill(), this);
        system.connectObject('app-state-changed', () => this.fill(), 'installed-changed', () => this.fill(), this);
        this.fill();
    }

    fill() {
        const pinned = favorites.getFavorites();
        const apps = [...pinned, ...system.get_running().filter(app => !favorites.isFavorite(app.get_id()))];
        for (const [app, icon] of this.icons) {
            if (!apps.includes(app)) {
                icon.destroy();
                this.icons.delete(app);
            }
        }
        const focused = global.stage.key_focus;
        this.apps.remove_all_children();  // the icons stay alive: one of them may have its menu open
        const {monitor, side} = this, length = (side === Side.BOTTOM ? monitor.width : monitor.height) / scale();
        const size = SIZES.find(s => s <= this.wanted && (apps.length + 2) * (s + ROOM) <= length) ?? SIZES.at(-1);
        for (const app of apps) {
            if (!this.icons.has(app))
                this.icons.set(app, new DockIcon(app, side));
            this.icons.get(app).icon.setIconSize(size);
            this.apps.add_child(this.icons.get(app));
        }
        if (focused && this.apps.contains(focused))
            focused.grab_key_focus();
        this.gridButton.child.icon_size = size / 2;
        this.gridButton.set_size((size + ROOM) * scale(), (size + ROOM) * scale());
        this.place();
    }

    place() {
        const {actor, monitor, side} = this, {panelBox, primaryMonitor} = Main.layoutManager;
        const bar = monitor === primaryMonitor ? panelBox.height : 0, low = panelBox.y > monitor.y;  // the bar may have been moved to the bottom
        if (side === Side.BOTTOM) {
            actor.width = monitor.width;
            actor.set_position(monitor.x, monitor.y + monitor.height - (low ? bar : 0) - actor.get_preferred_height(monitor.width)[1]);
        } else {
            const top = low ? 0 : bar;
            actor.height = monitor.height - bar;
            actor.set_position(side === Side.LEFT ? monitor.x : monitor.x + monitor.width - actor.get_preferred_width(-1)[1], monitor.y + top);
        }
    }

    // How much room the overview must leave at the bottom.
    get height() {
        return this.side === Side.BOTTOM ? this.actor.get_preferred_height(this.monitor.width)[1] : 0;
    }

    handleDragOver(source) {
        return source.app && !source.app.is_window_backed() && global.settings.is_writable('favorite-apps')
            ? DND.DragMotionResult.MOVE_DROP : DND.DragMotionResult.NO_DROP;
    }

    acceptDrop(source, _actor, x, y) {
        const {app} = source;
        if (!app || app.is_window_backed())
            return false;
        const flat = this.side === Side.BOTTOM, mirrored = flat && this.apps.get_text_direction() === Clutter.TextDirection.RTL;
        const before = icon => flat ? (icon.x + icon.width / 2 < x) !== mirrored : icon.y + icon.height / 2 < y;
        const position = favorites.getFavorites().filter(other => other !== app && before(this.icons.get(other))).length;
        // After the drop: the icon that is being dragged is still in use now.
        global.compositor.get_laters().add(Meta.LaterType.BEFORE_REDRAW, () => {
            if (favorites.isFavorite(app.get_id()))
                favorites.moveFavoriteToPos(app.get_id(), position);
            else
                favorites.addFavoriteAtPos(app.get_id(), position);
            return false;
        });
        return true;
    }

    destroy() {
        Main.sessionMode.disconnectObject(this);
        favorites.disconnectObject(this);
        system.disconnectObject(this);
        this.icons.forEach(icon => icon.destroy());
        this.actor.destroy();
    }
}

export function dock() {
    const {layoutManager} = Main, settings = new Gio.Settings({schema_id: 'org.gnome.shell.extensions.dash-to-dock'});
    let docks = [];
    const build = () => {
        docks.forEach(old => old.destroy());
        const side = {LEFT: Side.LEFT, RIGHT: Side.RIGHT}[settings.get_string('dock-position')] ?? Side.BOTTOM;
        const monitors = settings.get_boolean('multi-monitor') ? layoutManager.monitors : [layoutManager.primaryMonitor];
        docks = monitors.filter(Boolean).map(monitor => new Dock(monitor, side, settings.get_int('dash-max-icon-size')));
    };
    for (const key of ['dock-position', 'multi-monitor', 'dash-max-icon-size'])
        settings.connect(`changed::${key}`, build);
    layoutManager.connect('monitors-changed', build);
    layoutManager.panelBox.connect('notify::allocation', () => docks.forEach(one => one.place()));
    St.ThemeContext.get_for_stage(global.stage).connect('notify::scale-factor', build);
    build();

    // The overview has a dash of its own: it stays hidden, and asks for the room of ours.
    const {dash} = Main.overview;
    dash._adjustIconSize = () => {};
    dash.get_preferred_height = () => [docks[0]?.height ?? 0, docks[0]?.height ?? 0];
    dash.hide();
    dash.connect('notify::visible', () => dash.visible && dash.hide());
}
```

```js
// shell/js/index.js
import {dock} from './dock.js';

export function enable() {
    dock();
}
```

```css
/* shell/css/16-dock.css */
#dock.bottom { padding-bottom: 10px; }
#dock.left { padding-left: 10px; }
#dock.right { padding-right: 10px; }
.dock-row { spacing: 10px; }
.dock-block { background-color: var(--shell-menu); border-radius: 18px; padding: 6px; spacing: 0; }
.dock-block .overview-tile { padding: 8px; border-radius: 12px; }
.dock-second { background-color: var(--shell-accent); }
.dock-grid { color: var(--shell-on-dark); border-radius: 12px; }
.dock-grid:hover, .dock-grid:focus { background-color: var(--shell-accent-hover); }
```

```python
# tests/test_dock.py
"""The dock opens apps, takes dragged icons and follows Settings."""


def stand(desktop, side):  # what Settings writes, on the test desktop's own settings
    desktop.js(f"new Gio.Settings({{schema_id: 'org.gnome.shell.extensions.dash-to-dock'}}).set_string('dock-position', '{side}'); await sleep(600)")


def back(desktop):  # the other tests use the same desktop: leave it as it was
    desktop.js("new Gio.Settings({schema_id: 'org.gnome.shell.extensions.dash-to-dock'}).reset('dock-position'); await sleep(600)")


def test_it_stands_where_the_person_wants_it(surfaces):
    desktop, where = surfaces.desktop, "const a = find('.dock-apps'); const [x, y] = a.get_transformed_position(); return [x, y, a.width, a.height]"
    stand(desktop, 'BOTTOM')
    x, y, width, height = desktop.js(where)
    assert y > 900 and width > height
    stand(desktop, 'RIGHT')
    x, y, width, height = desktop.js(where)
    assert x > 1800 and height > width
    back(desktop)


def test_windows_do_not_end_up_under_it(surfaces):
    stand(surfaces.desktop, 'BOTTOM')
    area = surfaces.desktop.js('const a = Main.layoutManager.getWorkAreaForMonitor(0); return a.y + a.height')
    top = surfaces.desktop.js("find('.dock-apps').get_transformed_position()[1]")
    back(surfaces.desktop)
    assert area <= top


def test_nobody_opens_apps_on_the_lock_screen(surfaces):
    surfaces.open('lock')
    assert not surfaces.desktop.js("return find('#dock').visible")
    surfaces.reset()
    assert surfaces.desktop.js("return find('#dock').visible")


def test_the_keys_stay_where_they_were(surfaces):
    assert surfaces.desktop.js("""const icon = find('.dock-apps').get_children()[1]; icon.grab_key_focus();
        (await load('ui/appFavorites')).getAppFavorites().emit('changed'); return global.stage.key_focus === icon""")


def test_dragging_changes_the_order(surfaces):
    desktop, order = surfaces.desktop, "return (await load('ui/appFavorites')).getAppFavorites().getFavorites().map(a => a.get_id())"
    first, second, *rest = desktop.js(order)
    middle = "(i => { const a = find('.dock-apps').get_children()[i], [x, y] = a.get_transformed_position(); return [x + a.width / 2, y + a.height / 2]; })"
    (x1, y1), (x2, y2) = desktop.js(f'return {middle}(0)'), desktop.js(f'return {middle}(1)')
    desktop.drag(x1, y1, x2 + 15, y2 + 15)  # past the middle of the second icon, on a flat or a standing dock
    desktop.js('await sleep(600)')
    assert desktop.js(order) == [second, first, *rest]
```

It leaves out what the drawing did not ask for. Say so, or add it: hiding when a window comes near (`dock-fixed`), disks and trash (`show-mounts`, `show-trash`), numbers and progress on the icons, minimising with a click on the app in front.

## Volume display

The Shell's window stays: it knows when to appear, on which screen, for how long, and above a full-screen video. Only what is inside is new, here sixteen marks in a column at the right edge.

```js
// shell/js/volume-display.js
import Clutter from 'gi://Clutter';
import St from 'gi://St';
import * as Main from '../main.js';

const MARKS = 16;

function dress(window) {
    if (window.marks)
        return;
    window.marks = new St.BoxLayout({style_class: 'osd-marks', orientation: Clutter.Orientation.VERTICAL});
    for (let i = 0; i < MARKS; i++)
        window.marks.add_child(new St.Widget({style_class: 'osd-mark', x_expand: true}));
    window.x_align = Clutter.ActorAlign.END;
    window.y_align = Clutter.ActorAlign.CENTER;
    window._hbox.orientation = Clutter.Orientation.VERTICAL;
    window._hbox.insert_child_at_index(window.marks, 0);
    // The Shell goes on moving its own level, which nobody sees any more.
    const level = window._level;
    level.get_parent().remove_child(level);
    window.connect('destroy', () => level.destroy());
    const sync = () => {
        window.marks.visible = level.visible;
        const lit = Math.round(MARKS * level.value / level.maximum_value);
        window.marks.get_children().forEach((mark, i) => mark[i >= MARKS - lit ? 'add_style_class_name' : 'remove_style_class_name']('lit'));
    };
    for (const property of ['value', 'maximum-value', 'visible'])
        level.connect(`notify::${property}`, sync);
    sync();
}

export function volumeDisplay() {
    const dressAll = () => Main.osdWindowManager._osdWindows.forEach(dress);
    Main.layoutManager.connect('monitors-changed', dressAll);  // a new screen has a new window
    dressAll();
}
```

```js
// shell/js/index.js
import {volumeDisplay} from './volume-display.js';

export function enable() {
    volumeDisplay();
}
```

```css
/* shell/css/08-osd.css */
.osd-window { margin: 0 24px; padding: 18px 14px; border-radius: 18px; spacing: 12px; }
.osd-marks { spacing: 4px; }
.osd-mark { width: 34px; height: 7px; border-radius: 2px; background-color: var(--shell-control-pressed); }
.osd-mark.lit { background-color: var(--shell-accent); }
```

```python
# tests/test_volume_display.py
"""The marks say the same as the Shell's level."""
import pytest


@pytest.mark.parametrize('level, maximum, lit', [(0, 1, 0), (0.5, 1, 8), (1, 1, 16), (0.75, 1.5, 8)])
def test_marks(surfaces, level, maximum, lit):
    count = surfaces.desktop.js(f"""Main.osdWindowManager.showAll(new Gio.ThemedIcon({{name: 'audio-volume-high-symbolic'}}), null, {level}, {maximum});
        await sleep(500); return Main.osdWindowManager._osdWindows[0].marks.get_children().filter(m => m.has_style_class_name('lit')).length""")
    surfaces.reset()
    assert count == lit
```

A display that shares nothing with the Shell's is an object with the methods `setIcon`, `setLabel`, `setLevel`, `setMaxLevel`, `show`, `cancel` and `destroy`, put into `Main.osdWindowManager._osdWindows[i]`. You then write the timer, the fade and `global.compositor.disable_unredirect()` yourself.

## Calendar in one column

Everything is borrowed: the calendar on top, the notifications under it, events, clocks and weather at the end.

```js
// shell/js/calendar.js
import Clutter from 'gi://Clutter';
import St from 'gi://St';
import * as Main from '../main.js';

export function calendar() {
    const {dateMenu: dates} = Main.panel.statusArea, messages = dates._messageList, second = dates._calendar.get_parent();
    const area = messages.get_parent(), rest = dates._displaysSection;
    area.orientation = Clutter.Orientation.VERTICAL;
    area.set_child_below_sibling(second, messages);
    // The Shell scrolls the messages and the events separately, side by side. One above the other they scroll together.
    second.remove_child(rest);
    area.add_child(rest);
    rest.vscrollbar_policy = St.PolicyType.NEVER;
    messages._scrollView.vscrollbar_policy = St.PolicyType.NEVER;
    const holder = area.get_parent();
    holder.remove_child(area);
    const view = new St.ScrollView({style_class: 'dates', child: area, hscrollbar_policy: St.PolicyType.NEVER, overlay_scrollbars: true});
    holder.add_child(view);
}
```

```js
// shell/js/index.js
import {calendar} from './calendar.js';

export function enable() {
    calendar();
}
```

```css
/* shell/css/05-date-menu.css */
.dates { width: 24em; }
.dates .message-list { width: auto; min-height: 15em; }  /* room for "No Notifications" above "Clear" */
```

## Fixed composition

Some drawings are one picture with controls at exact places: a machined panel, a radio, a cockpit. Boxes that grow with the text would take it apart. Keep the drawing's coordinates and multiply them all by one number, which follows the text size and the scale and never exceeds the screen.

```js
// shell/js/composition.js
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import St from 'gi://St';
import * as Main from '../main.js';

const desktop = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});

// place(actor, x, y, width, height) takes the numbers of the drawing. `draw` is called again whenever they change.
export function composition(width, height, draw) {
    const theme = St.ThemeContext.get_for_stage(global.stage);
    const panel = new St.Widget({style_class: 'composition', reactive: true, layout_manager: new Clutter.FixedLayout()});
    const redraw = () => {
        const monitor = Main.layoutManager.primaryMonitor;
        if (!monitor)
            return;
        const wanted = desktop.get_double('text-scaling-factor') * theme.scale_factor;
        const factor = Math.min(wanted, monitor.width * 0.9 / width, monitor.height * 0.85 / height);
        panel.destroy_all_children();
        panel.set_size(Math.round(width * factor), Math.round(height * factor));
        panel.style = `font-size: ${(14.67 * factor / theme.scale_factor).toFixed(2)}px;`;  // `em` inside follows too
        draw((actor, x, y, w, h) => {
            actor.set_position(Math.round(x * factor), Math.round(y * factor));
            if (w !== undefined)
                actor.set_size(Math.round(w * factor), Math.round(h * factor));
            panel.add_child(actor);
            return actor;
        });
    };
    desktop.connectObject('changed::text-scaling-factor', redraw, panel);
    theme.connectObject('notify::scale-factor', redraw, panel);
    Main.layoutManager.connectObject('monitors-changed', redraw, panel);
    redraw();
    return panel;
}
```

```js
// shell/js/index.js
import St from 'gi://St';
import * as Main from '../main.js';
import * as PanelMenu from '../panelMenu.js';
import {composition} from './composition.js';

export function enable() {
    const button = new PanelMenu.Button(0.5, 'Radio');
    button.add_child(new St.Icon({icon_name: 'audio-x-generic-symbolic', style_class: 'system-status-icon'}));
    button.menu.box.add_child(composition(520, 260, place => {
        place(new St.Label({style_class: 'radio-name', text: 'RADIO'}), 24, 20);
        for (let i = 0; i < 6; i++)
            place(new St.Button({style_class: 'radio-key', can_focus: true, label: String(i + 1)}), 24 + i * 80, 170, 72, 66);
    }));
    Main.panel.addToStatusArea('radio', button, 0, 'right');
    // The bar is on the lock screen too.
    const lock = () => { button.container.visible = !Main.sessionMode.isLocked; };  // braces: a handler that returns true stops the ones after it
    Main.sessionMode.connect('updated', lock);
    lock();
}
```

```css
/* shell/css/18-composition.css */
.radio-name { font-size: 1.6em; font-weight: bold; }
.radio-key { background-color: var(--shell-control); border-radius: 0.6em; }
.radio-key:hover, .radio-key:focus { background-color: var(--shell-control-hover); }
```

A photograph behind it is a `background-image` of `.composition`, exported at twice its size. Two versions, light and dark, if the drawing has them.

## Order of the work

1. Tokens, icons, settings, as always: they already carry half of the look into the parts you have not rebuilt yet.
2. One part at a time, each in its own file under `shell/js/`, with its CSS in the sheet of that part. Start `index.js` like this, so that a part that fails leaves Ubuntu's in its place and not a desktop without a bar:

   ```js
   export function enable() {
       for (const part of [dock, volumeDisplay, calendar]) {
           try {
               part();
           } catch (e) {
               logError(e, part.name);
           }
       }
   }
   ```

3. For each part: engine first (does the tile turn the real toggle?), then the look, then the states, then `tools/adapt.py`. A control that looks right and does nothing is the typical defect of a rebuilt desktop, and no picture shows it.
4. A test for each part in `tests/`, like the ones above: press it with the mouse, use it from the keyboard, look at what the engine did. Logic without drawing (sorting networks, which icons fit) goes in a file that imports nothing from the Shell, so that `gjs -m` can test it in an instant.
5. When a surface opens in a new way, change its line in `SURFACES`, `tools/surfaces.py`. New surfaces of yours get a line there: the tests, the pictures and `adapt.py` pick them up.
6. Texts of your own: `_('…')` finds the words that the Shell already translates. For the others say in the report that they stay in one language.

## What gets lost

Check each of these on every rebuilt part. They are never in the drawing.

- **Keyboard.** Tab and arrows reach every control, in an order that makes sense; Esc closes; the focus is visible.
- **Screen reader.** `accessible_name` on what has no text, the right `accessible_role`, `label_actor`.
- **Wheel, touch, right click, long press, middle click**: Ubuntu's part had them.
- **Things that come and go**: a Bluetooth adapter, a second screen, an app installed now, a microphone only while it records.
- **Extensions.** They look for the Shell's objects: leave them where they are, even hidden.
- **The lock screen.** The bar is shown there too, and everything added with `addChrome` stands above it: a dock left there opens apps without a password. Hide each part of yours while `Main.sessionMode.isLocked`, as the recipes do. `tools/adapt.py` reports buttons it can press there.
- **Memory.** What you connect, you disconnect. Open and close the panel fifty times and look at `global.stage` with `tree()`: the number of actors must not grow.
