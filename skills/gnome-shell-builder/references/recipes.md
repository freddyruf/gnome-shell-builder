# Recipes for structural changes

Code that has been run on GNOME Shell 50. Each block starts with the file it belongs to. `tests/test_recipes.py` in the GNOME Shell Builder repository builds and opens every one of them, so copy first and adapt after.

Look for the cheapest level that does the job: **setting → token → CSS → `project.toml` → JavaScript → patch**. The further right, the more an Ubuntu update can break it.

The numbers in the code are the ones of a drawing, never those of a screen: places come from `monitor`, sizes that hold text from the text. [`adapt.md`](adapt.md) says how to turn a drawing into such rules.

- [Settings instead of code: dock, wallpaper, font, clock](#settings)
- [Order of the top bar](#panel-order)
- [Tall, floating or bottom top bar](#panel-shape)
- [A new button in the top bar](#panel-button)
- [Your own dock](#own-dock)
- [Quick settings: columns, order, what is there](#quick-settings)
- [Place of the volume display and of notifications](#osd)
- [App grid and overview](#app-grid)
- [Something the Shell creates later: lock screen, dialogs](#created-later)
- [Pictures and textures](#pictures)
- [A text or a number written in the code](#patch)

## Settings

Many "structural" changes of a design are options that already exist. Defaults for your session only:

```ini
# session/defaults.gschema.override
[org.gnome.shell.extensions.dash-to-dock:@DESKTOP@]
dock-position='BOTTOM'
extend-height=false
dash-max-icon-size=40
show-mounts=false
show-trash=false
show-apps-at-top=false
always-center-icons=true
custom-theme-shrink=true

[org.gnome.desktop.interface:@DESKTOP@]
accent-color='blue'
clock-show-weekday=true
clock-show-date=false

[org.gnome.desktop.wm.preferences:@DESKTOP@]
button-layout='close,minimize,maximize:'
```

`gsettings list-recursively org.gnome.shell.extensions.dash-to-dock` prints every option of the dock. `button-layout` puts the window buttons on the left.

These are defaults, not decisions for life: whoever installs the session can still change them in Settings, and what they choose there must keep working. So style the dock for its four sides (`16-dock.css` has `.top`, `.right`, `.bottom` and `.left`), and never write a setting from JavaScript.

A key that does not exist makes `glib-compile-schemas` skip it with a warning, not an error: when a setting has no effect, check its name first.

## Panel order

```toml
# project.toml
[shell]
remove_extensions = []
animation = 1.0
panel = { left = ["activities", "dateMenu"], center = [], right = ["screenRecording", "screenSharing", "dwellClick", "a11y", "keyboard", "quickSettings"] }
```

Notifications follow the clock: they open left, centre or right depending on the box that holds `dateMenu`. Leave an item out to hide it. Keep `quickSettings`: it is the only way to power off with the mouse. The lock screen has its own order and is not affected.

## Panel shape

Height, margins and corners are CSS. The Shell measures the bar, so windows make room by themselves.

```css
/* shell/css/10-panel.css */
#panel {
  height: 2.73em; /* 40 px in the drawing, more with larger text */
  margin: 8px 12px 0 12px;
  border-radius: 20px;
}
#panel .panel-button { border-radius: 20px; }
```

A bar with margins must not be transparent to clicks at the top edge of the screen: with `margin-top` the clock no longer reacts at y = 0, which people use without thinking. If the design floats, tell the user about this cost.

To move it to the bottom:

```js
// shell/js/bottom-panel.js
import {InjectionManager} from '../../extensions/extension.js';
import * as Main from '../main.js';
import {UnlockDialog} from '../unlockDialog.js';

export function bottomPanel() {
    const {layoutManager} = Main;
    const {panelBox} = layoutManager;
    const place = () => {
        const monitor = layoutManager.primaryMonitor;
        if (monitor)
            panelBox.set_position(monitor.x, monitor.y + monitor.height - panelBox.height);
    };
    // The Shell puts the bar back at the top whenever the screens change, right before this signal.
    layoutManager.connect('monitors-changed', place);
    panelBox.connect('notify::height', place);
    place();
    // The lock screen leaves room for a bar at the top only: its buttons at the bottom would lie under this one.
    new InjectionManager().overrideMethod(UnlockDialog.prototype, '_init', original => function (...args) {
        original.apply(this, args);
        this._stack.get_parent().get_constraints()[0].work_area = true;
    });
}
```

```js
// shell/js/index.js
import {bottomPanel} from './bottom-panel.js';

export function enable() {
    bottomPanel();
}
```

Menus turn upwards by themselves. The activities corner stays at the top left.

## Panel button

```js
// shell/js/note.js
import Clutter from 'gi://Clutter';
import St from 'gi://St';
import * as Main from '../main.js';
import * as PanelMenu from '../panelMenu.js';
import * as PopupMenu from '../popupMenu.js';

export function note() {
    const button = new PanelMenu.Button(0.5, 'Note');  // 0.5: the menu is centred under it; the name is read aloud
    button.add_child(new St.Icon({icon_name: 'document-edit-symbolic', style_class: 'system-status-icon'}));
    const entry = new St.Entry({hint_text: 'Write a note', can_focus: true, x_expand: true});
    const row = new PopupMenu.PopupBaseMenuItem({reactive: false, can_focus: false});
    row.add_child(entry);
    button.menu.addMenuItem(row);
    button.menu.addAction('Clear', () => entry.set_text(''));
    button.menu.connect('open-state-changed', (_menu, open) => open && entry.grab_key_focus());
    Main.panel.addToStatusArea('note', button, 0, 'right');  // role, button, position, box
    // The bar is on the lock screen too: without this, whoever passes by reads the note.
    const lock = () => { button.container.visible = !Main.sessionMode.isLocked; };  // braces: a handler that returns true stops the ones after it
    Main.sessionMode.connect('updated', lock);
    lock();
    return button;
}
```

```js
// shell/js/index.js
import {note} from './note.js';

export function enable() {
    note();
}
```

`addToStatusArea` also gives the button its place in keyboard navigation and closes the other menus when it opens. A plain `St.Button` in the bar gets neither.

## Own dock

For a dock that shares nothing with Ubuntu's (blocks, sides, drag and drop) see [rebuild](rebuild.md#dock-from-nothing).

Try the settings above and `shell/css/16-dock.css` first. Write your own only when the design does something Ubuntu's dock cannot, such as sitting inside the top bar. Start from the Shell's `Dash`: favourites, drag and drop, menus, running dots and labels are already in it.

```toml
# project.toml
[shell]
remove_extensions = ["ubuntu-dock@ubuntu.com"]
animation = 1.0
```

```js
// shell/js/dock.js
import St from 'gi://St';
import * as Main from '../main.js';
import {Dash} from '../dash.js';

const HEIGHT = 72;  // in the drawing, on a screen 1080 high

export function dock() {
    const {layoutManager, overview} = Main;
    const theme = St.ThemeContext.get_for_stage(global.stage);
    const dash = new Dash();
    const box = new St.Bin({name: 'dock', child: dash});
    layoutManager.addChrome(box, {affectsStruts: true, trackFullscreen: true});

    const place = () => {
        const monitor = layoutManager.primaryMonitor;
        if (!monitor)
            return;
        // The same height everywhere, but not more than its share of a low screen. The Dash picks the largest icons that fit in it.
        const height = Math.round(Math.min(HEIGHT * theme.scale_factor, monitor.height * HEIGHT / 1080));
        dash.setMaxSize(monitor.width, height);
        box.set_size(monitor.width, height);
        const {panelBox} = layoutManager, bar = panelBox.y > monitor.y ? panelBox.height : 0;  // a bar that was moved to the bottom
        box.set_position(monitor.x, monitor.y + monitor.height - bar - height);
    };
    layoutManager.connect('monitors-changed', place);
    layoutManager.panelBox.connect('notify::allocation', place);
    theme.connect('notify::scale-factor', place);
    place();

    // What is added to the desktop stands above the lock screen, and would open apps there.
    const lock = () => { box.visible = !Main.sessionMode.isLocked; };  // braces: a handler that returns true stops the ones after it
    Main.sessionMode.connect('updated', lock);
    lock();

    // The grid button only changes its own state: opening the grid is the overview's job.
    dash.showAppsButton.connect('notify::checked', button => {
        if (button.checked === overview.dash.showAppsButton.checked)
            return;
        if (button.checked)
            overview.showApps();
        else
            overview.dash.showAppsButton.checked = false;
    });
    overview.dash.showAppsButton.connect('notify::checked', button => (dash.showAppsButton.checked = button.checked));
    overview.connect('hidden', () => (dash.showAppsButton.checked = false));

    // The overview has a Dash of its own. Its layout asks for the dash's height even when it is hidden,
    // and a hidden dash cannot size its icons: without these lines the overview breaks on the first new window.
    const other = overview.dash;
    other._adjustIconSize = () => {};
    other.get_preferred_height = () => [0, 0];
    other.hide();
    other.connect('notify::visible', () => other.visible && other.hide());
    return box;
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
#dock .dash-background {
  background-color: var(--shell-menu);
  border-radius: 18px;
  margin-bottom: 8px;
}
```

`affectsStruts` keeps maximised windows off the dock. `trackFullscreen` hides it under a full-screen video.

## Quick settings

Its content arrives after the Shell has started, in an asynchronous function. Wait for it.

```js
// shell/js/quick.js
import GLib from 'gi://GLib';
import * as Main from '../main.js';

export function quickSettings(change) {
    const {quickSettings} = Main.panel.statusArea;
    GLib.timeout_add(GLib.PRIORITY_DEFAULT, 50, () => {
        if (!quickSettings._backgroundApps)  // the last one that the Shell adds
            return GLib.SOURCE_CONTINUE;
        change(quickSettings, quickSettings.menu);
        return GLib.SOURCE_REMOVE;
    });
}
```

```js
// shell/js/index.js
import {quickSettings} from './quick.js';

export function enable() {
    quickSettings((quick, menu) => {
        // Move: dark style before everything but the first row and the sliders.
        const [dark] = quick._darkMode.quickSettingsItems, [network] = quick._network.quickSettingsItems;
        menu._grid.set_child_below_sibling(dark, network);
        // Remove: destroy() would break the code that updates it.
        const [night] = quick._nightLight.quickSettingsItems;
        night.hide();
        night.connect('notify::visible', () => night.visible && night.hide());
    });
}
```

```python
# shell/patches.py
SHELL = {
    'ui/panel.js': [('const N_QUICK_SETTINGS_COLUMNS = 2;', 'const N_QUICK_SETTINGS_COLUMNS = 3;')],
}
EXTENSIONS = {}
```

Members of `quick`: `_system` (battery, screenshot, settings, lock, power), `_volumeOutput`, `_volumeInput`, `_brightness`, `_network` (one item for each kind of connection), `_bluetooth`, `_powerProfiles`, `_nightLight`, `_darkMode`, `_doNotDisturb`, `_backlight`, `_rfkill`, `_autoRotate`, `_backgroundApps`. `_network` and `_bluetooth` are null on a Shell built without them.

The width of the menu is `.quick-settings-grid`/`.quick-toggle { min-width }` in `11-quick-settings.css`; three columns need it smaller or the menu gets very wide.

## OSD

```js
// shell/js/index.js
import Clutter from 'gi://Clutter';
import * as Main from '../main.js';

export function enable() {
    // The volume display at the top, under the bar.
    for (const window of Main.osdWindowManager._osdWindows)
        window.y_align = Clutter.ActorAlign.START;
    // New screens get new windows.
    Main.layoutManager.connect('monitors-changed', () => {
        for (const window of Main.osdWindowManager._osdWindows)
            window.y_align = Clutter.ActorAlign.START;
    });
    // Notifications at the right. At every lock and unlock the bar puts them back where its clock is: here it cannot.
    const {messageTray} = Main;
    messageTray.bannerAlignment = Clutter.ActorAlign.END;
    Object.defineProperty(messageTray, 'bannerAlignment', {get: () => Clutter.ActorAlign.END, set: () => {}});
}
```

```css
/* shell/css/08-osd.css */
.osd-window { margin-top: 3em; }
```

Notifications at the bottom: `messageTray._bannerBin.y_align = Clutter.ActorAlign.END`.

## App grid

The Shell fits as many icons as it can. A drawing with 6 × 3 icons means "not more than this": a small or tall screen has room for fewer, and forcing the number there would cut the names. Distances are CSS: `.icon-grid { row-spacing; column-spacing }` and `.overview-tile` in `12-overview.css`.

```js
// shell/js/index.js
import * as Main from '../main.js';

export function enable() {
    const {layoutManager: grid} = Main.overview._overview.controls.appDisplay._grid;
    const {adaptToSize} = grid;
    grid.adaptToSize = function (width, height) {
        adaptToSize.call(this, width, height);  // as many as fit
        this.columns_per_page = Math.min(this.columns_per_page, 6);
        this.rows_per_page = Math.min(this.rows_per_page, 3);
    };
    // Open on the desktop after login, not on the overview.
    const {sessionMode, layoutManager} = Main;
    const {hasOverview} = sessionMode;
    sessionMode.hasOverview = false;
    layoutManager.connect('startup-complete', () => (sessionMode.hasOverview = hasOverview));
}
```

## Created later

The lock screen, dialogs and notifications do not exist when `enable()` runs. Change the class, before the first one is made:

```js
// shell/js/index.js
import * as Main from '../main.js';
import {InjectionManager} from '../../extensions/extension.js';
import {UnlockDialog} from '../unlockDialog.js';

export function enable() {
    new InjectionManager().overrideMethod(UnlockDialog.prototype, '_init', original => function (...args) {
        original.apply(this, args);
        // Clock and password a quarter of the screen to the left, but not over the edge when the screen is narrow or the text large.
        const place = () => {
            const {width} = Main.layoutManager.primaryMonitor, room = (width - this._stack.width) / 2;
            this._stack.translation_x = -Math.round(Math.max(0, Math.min(width / 4, room)));
        };
        this._stack.connect('notify::width', place);
        place();
    });
}
```

`UnlockDialog` itself is only as big as the clock and the password. A colour or a picture for the whole lock screen goes on `#lockDialogGroup`, and `this._backgroundGroup.hide()` takes the blurred wallpaper away.

Leave the password logic alone (`gdm/authPrompt.js`, `gdm/util.js`): change where it is and how it looks, never what it does.

For a new object that appears many times, such as every notification, `overrideMethod` on `_init` runs your code on each one. `ui/js` classes registered with GObject have `_init` or `constructor`: only `_init` can be overridden from outside. For `constructor` use a patch.

## Pictures

```css
/* shell/css/10-panel.css */
#panel {
  background-image: url("resource:///org/gnome/shell/ui/design/assets/wood.png");
  background-size: cover;
}
```

`background-repeat: repeat` works in the Shell, `background-size` takes `cover`, `contain` or a size. For a border that must not stretch use `border-image: url(…) 12 fill`. Draw pictures at twice their size: at 200 % scale they are shown one to one.

## Patch

For what is written inside a function and nobody exposes:

```python
# shell/patches.py
SHELL = {
    'ui/overviewControls.js': [('const SMALL_WORKSPACE_RATIO = 0.15;', 'const SMALL_WORKSPACE_RATIO = 0.10;')],
}
EXTENSIONS = {}
```

To read the installed file: `python3 -c "import sys; sys.path.insert(0, 'tools'); import build; print(build.stock('ui/overviewControls.js'))"`. Copy the old text from there, long enough to appear once. The build stops when it does not.
