"""Reads every component of the Shell in every state. The switches really work: never use one that changes how the Shell looks. Usage: gallery_shell.py gallery.json (adds to it, or creates it)"""
import itertools
import json
import re
import sys
import tempfile
from pathlib import Path

from shell import icon_source, icons, stock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'template/tools'))
from surfaces import Surfaces  # noqa: E402

STATES = {'Normal': [], 'Hover': ['hover'], 'Pressed': ['active'], 'Open': ['active'], 'Focus': ['focus'], 'Selected': ['selected'], 'Disabled': ['insensitive'], 'Latched': ['latched'],
          'On': ['checked'], 'Off': []}
BUTTON = 'Normal Hover Pressed Focus Disabled'
PAINT = '''
const paint = (actor, classes) => { for (const c of ['hover', 'active', 'focus', 'selected', 'insensitive', 'checked', 'latched']) classes.includes(c) ? actor.add_style_pseudo_class(c) : actor.remove_style_pseudo_class(c); return actor; };
const all = test => { const out = [], walk = a => { if (a.mapped !== false && test(a)) out.push(a); a.get_children().forEach(walk); }; walk(global.stage); return out; };
const cls = (name, index = 0) => all(a => a.has_style_class_name?.(name))[index];
const typed = (name, index = 0) => all(a => a.constructor.name.includes(name))[index];
const item = text => all(a => a.constructor.name.includes('MenuItem') && a.label?.text?.startsWith(text))[0];
const dock = name => all(a => a._dot && a.app?.get_name() === name)[0];
const area = Main.panel.statusArea;
'''


def C(selector, note, *sources, states='Normal', axis='State'):
    """`sources`: (values of the other properties, surface, the actor in JavaScript, and optionally another actor that takes the state)."""
    return {'selector': selector, 'note': note, 'sources': sources, 'states': states.split(), 'axis': axis}


ON = [({'On': 'False'}, []), ({'On': 'True'}, ['checked'])]
COMPONENTS = {
    # Top bar
    'Panel Clock': C('#panel .clock-display .clock', 'Date and time in the middle of the top bar. Opens the calendar.', ({}, 'desktop', 'area.dateMenu'), states='Normal Hover Open Focus'),
    'Panel Button': C('#panel .panel-button', 'A button of the top bar with a short text or an icon.', ({'Content': 'Text'}, 'desktop', 'area.keyboard'), ({'Content': 'Icon'}, 'accessibility-menu', 'area.a11y'), states='Normal Hover Open Focus'),
    'Panel Status': C('#panel .panel-status-indicators-box', 'Network, sound and battery at the end of the top bar. Opens the quick settings.', ({}, 'desktop', 'area.quickSettings'), states='Normal Hover Open Focus'),
    'Activities Button': C('#panel #panelActivities .workspace-dot', 'Workspaces at the start of the top bar. Opens the overview.', ({}, 'desktop', 'area.activities'), states='Normal Hover Open Focus'),
    'Top Bar': C('#panel', 'The whole top bar. "Open" shows which menu is open.', ({'Open': 'None'}, 'desktop', 'Main.panel'), ({'Open': 'Overview'}, 'desktop', 'Main.panel', 'area.activities', ['active']),
                 ({'Open': 'Calendar'}, 'desktop', 'Main.panel', 'area.dateMenu', ['active']), ({'Open': 'Quick settings'}, 'desktop', 'Main.panel', 'area.quickSettings', ['active']),
                 ({'Open': 'Keyboard'}, 'desktop', 'Main.panel', 'area.keyboard', ['active']), ({'Open': 'Lock screen'}, 'lock', 'Main.panel'), states='', axis=''),
    # Dock
    'Dock Icon': C('#dash .dash-item-container .overview-tile', 'An app in the dock. The dots say how many windows are open.',
                   *(({'Windows': str(n)}, 'desktop', f"(d => {{ for (const [k, v] of [['running', {str(n > 0).lower()}], ['windowsCount', {n}]]) Object.defineProperty(d, k, {{value: v, configurable: true}}); return d; }})(dock('Files'))") for n in (0, 1, 2)),
                   states='Normal Hover Pressed Active'),
    'Dock App Grid': C('#dash .show-apps', 'The last button of the dock. Opens the app grid. Its picture is icon/view-app-grid-ubuntu-symbolic.', ({}, 'desktop', "cls('show-apps')"), states='Normal Hover Pressed On'),
    'Dock': C('#dash .dash-background', 'Pinned and running apps, drives and trash, on the left of the screen.', ({}, 'desktop', "all(a => a.name === 'dashtodockBox')[0]"), states='', axis=''),
    'Dock Label': C('.dash-label', 'The name of what is under the pointer in the dock and in the screenshot window.', ({}, 'dock-label', "cls('dash-label')"), states='', axis=''),
    # Menus
    'Popup Menu Item': C('.popup-menu-item', 'One line of a menu.', ({'Kind': 'Plain'}, 'desktop-menu', "item('Settings')"), ({'Kind': 'Checked'}, 'window-menu', "(i => { i.setOrnament(2); return i; })(item('Always on Top'))"), ({'Kind': 'Chosen'}, 'input-menu', "item('English') ?? typed('LayoutMenuItem')"),
                         ({'Kind': 'Icon'}, 'quick-power-mode', "item('Balanced')"), states='Normal Hover Pressed Focus Disabled'),
    'Popup Switch Item': C('.popup-menu-item .toggle-switch', 'A line of a menu with a switch.', *(({'On': str(on)}, 'accessibility-menu', f"(i => {{ i._switch.state = {str(on).lower()}; return i; }})(item('Bounce Keys'))") for on in (False, True)), states='Normal Hover'),
    'Popup Separator': C('.popup-separator-menu-item', 'The line between two groups of a menu.', ({}, 'desktop-menu', "typed('PopupSeparatorMenuItem')"), states='', axis=''),
    'Popup Menu': C('.popup-menu-content', 'The container of the menus: put the lines in the slot.', ({}, 'desktop-menu', "cls('background-menu')"), states='', axis=''),
    'Shell Switch': C('.toggle-switch', 'The switch of the menus of the Shell.', *(({'On': str(on)}, 'accessibility-menu', f"(i => {{ i._switch.state = {str(on).lower()}; return i._switch; }})(item('Bounce Keys'))") for on in (False, True)), states='', axis=''),
    # Quick settings
    'Quick Toggle': C('.quick-toggle', 'An on/off button of the quick settings.', *(({'On': str(on)}, 'quick-settings', "toggle('Airplane')", None, ['checked'] * on) for on in (False, True)), states='Normal Hover Pressed Focus'),
    'Quick Toggle with Menu': C('.quick-toggle-has-menu', 'The same with an arrow that opens a menu below.', *(({'On': str(on)}, 'quick-settings', "toggle('Wi-Fi')", "[toggle('Wi-Fi'), toggle('Wi-Fi')._box.get_first_child(), toggle('Wi-Fi')._menuButton]", ['checked'] * on) for on in (False, True)), states='Normal Hover Focus'),
    'Quick Slider': C('.quick-slider', 'Volume, microphone and brightness.', ({'Menu': 'True'}, 'quick-settings', 'quick._volumeOutput._output'), ({'Menu': 'False'}, 'quick-settings', 'quick._brightness.quickSettingsItems[0]'), states='', axis=''),
    'Round Icon Button': C('.icon-button', 'A round button with an icon.', ({'Style': 'Filled'}, 'quick-settings', "typed('ScreenshotItem')"), ({'Style': 'Flat'}, 'quick-settings', "cls('flat')"), states='Normal Hover Pressed Focus'),
    'Battery Button': C('.quick-toggle.power-item', 'How much battery is left.', ({}, 'quick-settings', "typed('PowerToggle')"), states='Normal Hover Pressed'),
    'Quick Menu Header': C('.quick-toggle-menu .header', 'Icon and title at the top of an open quick menu.', ({'Active': 'True'}, 'quick-wifi', "all(a => a.has_style_class_name?.('header') && a.get_height() > 20)[0]"), ({'Active': 'False'}, 'quick-output', "all(a => a.has_style_class_name?.('header') && a.get_height() > 20)[0]"), states='', axis=''),
    'Quick Menu': C('.quick-toggle-menu', 'The menu that opens under a quick toggle.', ({}, 'quick-power-mode', "all(a => a.has_style_class_name?.('quick-toggle-menu') && a.get_height() > 20)[0]"), states='', axis=''),
    'Background App': C('.background-app-item', 'An app that runs without a window.', ({}, 'quick-background-apps', "typed('BackgroundAppMenuItem')"), states='Normal Hover'),
    # Calendar and notifications
    'Calendar Day': C('.calendar-day', 'One day of the calendar.', *(({'Kind': kind, 'Events': 'False'}, 'date-menu', js) for kind, js in
                      (('Weekday', "all(a => a.style_class === 'button calendar-day calendar-weekday' || a.style_class === 'calendar-day calendar-weekday')[0]"), ('Other month', "cls('calendar-other-month')"), ('Today', "cls('calendar-today')"))),
                      ({'Kind': 'Weekday', 'Events': 'True'}, 'date-menu', "all(a => a.has_style_class_name?.('calendar-day-with-events') && a.has_style_class_name('calendar-weekday') && !a.has_style_class_name('calendar-other-month') && !a.has_style_class_name('calendar-today'))[0]"),
                      states='Normal Hover Pressed Selected Focus'),
    'Calendar Day Name': C('.calendar-day-heading', 'The first letter of a day of the week.', ({}, 'date-menu', "cls('calendar-day-heading')"), states='', axis=''),
    'Calendar Arrow': C('.calendar .pager-button', 'Previous and next month.', ({'Way': 'Back'}, 'date-menu', "cls('calendar-change-month-back')"), ({'Way': 'Forward'}, 'date-menu', "cls('calendar-change-month-forward')"), states='Normal Hover Pressed Focus'),
    'Today Button': C('.datemenu-today-button', 'Day and date above the calendar.', ({}, 'date-menu', "cls('datemenu-today-button')"), states='Normal Hover Pressed Focus'),
    'Events Card': C('.events-button', 'The events of the chosen day.', ({}, 'date-menu', "cls('events-button')"), states='Normal Hover Pressed Focus'),
    'World Clocks Card': C('.world-clocks-button', 'The time in other cities.', ({}, 'date-menu', "cls('world-clocks-button')"), states='Normal Hover Pressed Focus'),
    'Message Button': C('.message-close-button, .message-expand-button', 'Small round buttons on a notification.', ({}, 'date-menu-full', "cls('message-close-button')"), states='Normal Hover Pressed Focus'),
    'Notification Action': C('.notification-button', 'A button inside a notification.', ({}, 'banner-actions', "cls('notification-button')"), states='Normal Hover Pressed Focus'),
    'Notification': C('.message', 'A notification in the list. The banner on the desktop looks the same.', ({'Place': 'List'}, 'date-menu-full', "cls('message')"), ({'Place': 'Banner'}, 'banner', "cls('message') ?? cls('notification-banner')"), states='Normal Hover'),
    'Clear Button': C('.message-list-clear-button', 'Removes all notifications.', ({}, 'date-menu-full', "cls('message-list-clear-button')"), states=BUTTON),
    # Displays and switchers
    'OSD': C('.osd-window', 'What appears for a moment when you press a volume or brightness key.', ({'Content': 'Level'}, 'osd-volume', "cls('osd-window')"), ({'Content': 'Label and level'}, 'osd-device', "cls('osd-window')"), ({'Content': 'Label'}, 'osd-text', "cls('osd-window')"), states='', axis=''),
    'Monitor Number': C('.osd-monitor-label', 'The number shown on each screen while you arrange them.', ({}, 'monitor-label', "cls('osd-monitor-label')"), states='', axis=''),
    'Switcher Item': C('.switcher-list .item-box', 'One app, window or choice in a switcher.', ({}, 'app-switcher', "cls('item-box')"), states='Normal Selected'),
    'Switcher': C('.switcher-list', 'The panel of Alt+Tab and of the other switchers.', ({}, 'app-switcher', "cls('switcher-list')"), states='', axis=''),
    'Workspace Indicator': C('.workspace-switcher', 'Shows the workspace you moved to.', ({}, 'workspace-switcher', "cls('workspace-switcher')"), states='', axis=''),
    # Overview
    'Overview Search': C('.search-entry', 'Type here to search apps, files and settings.', ({'Content': 'Hint'}, 'overview', "cls('search-entry')"), ({'Content': 'Text'}, 'search', "cls('search-entry')"), states='Normal Hover Focus'),
    'App Grid Icon': C('.icon-grid .overview-tile', 'An app in the grid.', ({}, 'app-grid', "all(a => a.constructor.name.includes('AppIcon') && a.mapped && !a.constructor.name.includes('Dock') && a.app?.get_name() === 'Clocks')[0]"), states='Normal Hover Pressed Focus Selected'),
    'App Folder': C('.app-folder', 'A folder in the app grid.', ({}, 'app-grid', "typed('FolderIcon')"), states='Normal Hover Pressed Focus'),
    'App Folder Dialog': C('.app-folder-dialog', 'An open folder.', ({}, 'app-folder', "cls('app-folder-dialog')"), states='', axis=''),
    'Search Result': C('.list-search-result', 'One line found by an app.', ({}, 'search', "cls('list-search-result', 1)"), states='Normal Hover Pressed Focus'),
    'Search Provider': C('.search-section-content', 'The results of one app: its icon on the left, the lines in the slot.', ({}, 'search', "cls('search-section-content')"), states='', axis=''),
    'Window Caption': C('.window-caption', 'The title under a window in the overview.', ({}, 'overview', "cls('window-caption')"), states='', axis=''),
    'Window Close': C('.window-close', 'Closes a window from the overview.', ({}, 'overview', "cls('window-close')"), states='Normal Hover Pressed'),
    # Dialogs
    'Dialog Button': C('.modal-dialog-button', 'A button at the bottom of a dialog.', ({'Style': 'Plain'}, 'power-off', "cls('modal-dialog-button')"), ({'Style': 'Default'}, 'keyring', "all(a => a.has_style_class_name?.('modal-dialog-button') && a.has_style_pseudo_class('default'))[0] ?? cls('modal-dialog-button', 1)"), states=BUTTON),
    'Dialog Entry': C('.modal-dialog StEntry', 'A field to fill in.', ({'Kind': 'Text'}, 'run', "(e => { e.text = 'Text'; return e; })(typed('Entry'))"), ({'Kind': 'Password'}, 'keyring', "all(a => a.constructor.name.includes('PasswordEntry'))[0]"), states='Normal Hover Focus Disabled'),
    'Dialog Check Box': C('.check-box', 'A choice to tick.', *(({'On': str(on)}, 'mount-password', "cls('check-box')", None, ['checked'] * on) for on in (False, True)), states='Normal Hover Focus'),
    'Dialog List Item': C('.dialog-list-item', 'An app or a person in a dialog.', ({}, 'power-off-busy', "cls('dialog-list-item')"), states='', axis=''),
    'Dialog': C('.modal-dialog', 'The window of the questions of the system: text and fields in the first slot, buttons in the second.', ({}, 'power-off', "cls('modal-dialog')"), states='', axis=''),
    # Screenshot, keyboard
    'Screenshot Kind': C('.screenshot-ui-type-button', 'What to photograph.', *(({'On': str(on)}, 'screenshot', 'Main.screenshotUI._screenButton', None, ['checked'] * on) for on in (False, True)), states='Normal Hover Pressed Disabled'),
    'Screenshot Shutter': C('.screenshot-ui-capture-button', 'Takes the picture or starts the recording.', ({'Mode': 'Picture'}, 'screenshot', 'Main.screenshotUI._captureButton'), ({'Mode': 'Video'}, 'screenshot-record', 'Main.screenshotUI._captureButton'), states='Normal Hover Pressed'),
    'Screenshot Switch': C('.screenshot-ui-shot-cast-button', 'Chooses between picture and video.', *(({'Of': of, 'On': str(on)}, 'screenshot', f'Main.screenshotUI._{key}Button', None, ['checked'] * on) for of, key in (('Picture', 'shot'), ('Video', 'cast')) for on in (False, True)), states='Normal Hover'),
    'Screenshot Pointer': C('.screenshot-ui-show-pointer-button', 'Includes the pointer in the picture.', *(({'On': str(on)}, 'screenshot', 'Main.screenshotUI._showPointerButton', None, ['checked'] * on) for on in (False, True)), states='Normal Hover'),
    'Screenshot Close': C('.screenshot-ui-close-button', 'Leaves without a picture.', ({}, 'screenshot', 'Main.screenshotUI._closeButton'), states='Normal Hover Pressed'),
    'Screenshot Panel': C('.screenshot-ui-panel', 'The controls at the bottom of the screenshot window.', ({}, 'screenshot', 'Main.screenshotUI._panel'), states='', axis=''),
    'Key': C('.keyboard-key', 'A key of the on-screen keyboard.', ({'Kind': 'Letter'}, 'keyboard', "all(a => a.has_style_class_name?.('keyboard-key') && a.label === 'q')[0] ?? cls('keyboard-key')"),
             ({'Kind': 'Function'}, 'keyboard', "all(a => a.has_style_class_name?.('keyboard-key') && a.has_style_class_name('default-key'))[0]"), states='Normal Hover Pressed Focus'),
    'Candidate': C('.candidate-box', 'A suggestion of an input method.', ({}, 'candidates', "cls('candidate-box')"), states='Normal Hover Selected'),
    # Lock
    'Lock Clock': C('.unlock-dialog-clock', 'Time and date on the lock screen.', ({}, 'lock', "cls('unlock-dialog-clock')"), states='', axis=''),
    'Password Prompt': C('.login-dialog-prompt-entry', 'The password field of the lock and login screens.', ({}, 'unlock', "all(a => a.constructor.name.includes('PasswordEntry') || a.has_style_class_name?.('login-dialog-prompt-entry'))[0]"), states='Normal Focus Disabled'),
}


def wanted(names):
    """surface → [(component, values, actor, who takes the state, classes)]"""
    out = {}
    for name in names:
        c = COMPONENTS[name]
        for state, (combo, surface, actor, *more) in itertools.product(c['states'] or [None], c['sources']):
            target, always = (more + [None, []])[:2]
            values = {**combo, **({c['axis']: state} if state else {})}
            out.setdefault(surface, []).append((name, values, actor, target, [*(always or []), *STATES.get(state or 'Normal', ['checked' if state == 'On' else ''])]))
    return out


def read(s, job):
    name, _, actor, target, classes = job
    extra = "actor.remove_style_class_name('focused'); " if name.startswith('Dock') else ''
    if classes == ['']:  # the app you are using
        classes, extra = [], "actor.add_style_class_name('focused'); "
    return s.js(f'''{PAINT} const actor = {actor}; if (!actor) throw new Error('not found'); {extra}
        const before = [{target or 'actor'}].flat(); before.forEach(a => paint(a, {json.dumps(classes)}));
        const out = describe(actor); before.forEach(a => paint(a, [])); if (!out) throw new Error('nothing to see'); return out''')


if __name__ == '__main__':
    file, only = Path(sys.argv[1]), sys.argv[2:] or list(COMPONENTS)
    gallery = json.loads(file.read_text()) if file.exists() else {'components': {}, 'icons': {}}
    found = {}
    with tempfile.TemporaryDirectory(prefix='gsb-', ignore_cleanup_errors=True) as base, stock(base) as d:
        s = Surfaces(d)
        for surface, jobs in wanted(only).items():
            for scheme in (0, 1):
                try:
                    s.scheme(bool(scheme))
                    s.open(surface)
                except Exception as e:  # noqa: BLE001
                    print(surface, 'FAILED to open', re.sub(r'\s+', ' ', str(e))[:200])
                    break
                for job in jobs:
                    try:
                        found.setdefault((job[0], json.dumps(job[1])), {})[scheme] = read(s, job)
                    except Exception as e:  # noqa: BLE001
                        print(job[0], job[1], 'FAILED', re.sub(r'\s+', ' ', str(e))[60:260])
                s.reset()
    for name in only:
        variants = [[json.loads(combo), pair[0], pair[1]] for (n, combo), pair in found.items() if n == name and len(pair) == 2]
        if variants:
            gallery['components'][name] = {'variants': variants, 'toolkit': 'shell', **{k: COMPONENTS[name][k] for k in ('selector', 'note')}}
    names = {i for c in gallery['components'].values() if c.get('toolkit') == 'shell' for v in c['variants'] for i in icons(v[1])}
    gallery['icons'] |= {n: i for n in sorted(names) if n not in gallery['icons'] and (i := icon_source(n))}
    file.write_text(json.dumps(gallery))
    print(len(only), 'components,', len(found), 'variants')
