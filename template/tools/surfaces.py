"""Every surface GNOME Shell can show, and how to open it. One list for pictures, tests and the Figma file.

    with Desktop() as d:
        Surfaces(d).open('quick-settings')"""
from desktop import INSIDE

# Small helpers for the JavaScript below.
PRELUDE = '''
const call = {get_sender: () => ':1.1', get_connection: () => Gio.DBus.session, return_value() {}, return_error_literal() {}, return_gerror() {}, return_dbus_error() {}};
const settings = (schema, key, value) => new Gio.Settings({schema_id: schema}).set_value(key, value);
const quick = Main.panel.statusArea.quickSettings, dates = Main.panel.statusArea.dateMenu;
const component = name => Main.componentManager._ensureComponent(name);
const top = () => Main.layoutManager.modalDialogGroup.get_children().filter(a => a.visible).at(-1);
const openMenu = async menu => { if (menu === quick.menu) await laptop(); menu.open(); await until(() => menu.isOpen); await sleep(250); };
const toggles = () => Object.values(quick).flatMap(indicator => indicator?.quickSettingsItems ?? []).filter(a => a.visible);
const toggle = title => toggles().find(a => a.title?.includes(title));
const openToggle = async title => { await openMenu(quick.menu); const t = toggle(title); if (!t?.menu) throw new Error(`no menu: ${title}, there are ${toggles().map(a => a.title ?? a.constructor.name)}`); await openMenu(t.menu); };
// What a laptop shows that a computer without a screen does not have: brightness, keyboard light, apps without a window.
const laptop = async () => {
    if (GLib.getenv('GSB_PLAIN')) return;
    const [light] = quick._brightness.quickSettingsItems, [keys] = quick._backlight.quickSettingsItems, [apps] = quick._backgroundApps.quickSettingsItems;
    light._manager.disconnectObject(light);
    light.visible = true;
    light.slider.value = .7;
    keys._proxy = {Brightness: 50, Steps: 3};
    keys._sync();
    apps._proxy = {BackgroundApps: [['org.gnome.Calendar', 'Checking for new events'], ['transmission-gtk', 'Downloading 1 file'], ['org.gnome.Nautilus', 'Copying files'], ['org.gnome.TextEditor', 'Saving']]
        .filter(([id]) => Shell.AppSystem.get_default().lookup_app(`${id}.desktop`)).slice(0, 2).map(([id, message]) =>
        ({app_id: new GLib.Variant('s', id), message: new GLib.Variant('s', message)}))};
    apps._sync();
    await until(() => quick._volumeOutput?._output?.visible, 2000).catch(() => {});
};
const showGrid = async () => {
    Main.overview.showApps();
    await until(() => !Main.overview.animationInProgress);
    await sleep(500);
    // Icons slide to a new place even when animations are off.
    await until(() => !Main.overview._overview.controls.appDisplay._grid.get_children().some(icon => icon.get_transition('allocation')));
};
// Near the right edge, away from a dock at the bottom: nothing is under the pointer there. `by` makes it a real movement.
const rest = (by = 0) => { const m = Main.layoutManager.primaryMonitor; return input.move(m.x + m.width - 20 - by, m.y + Math.round(m.height * 5 / 6) - 2 * by); };
const windows = () => global.get_window_actors().map(a => a.meta_window).filter(w => w.window_type === Meta.WindowType.NORMAL);
const notify = async (title, body, {app = null, icon = 'dialog-information-symbolic', actions = [], urgent = false, picture = null, name = null} = {}) => {
    const {Source, Notification, Urgency} = await load('ui/messageTray');
    const source = new Source({title: name ?? app?.get_name() ?? 'System', ...app ? {icon: app.get_icon()} : {iconName: icon}});
    Main.messageTray.add(source);
    const n = new Notification({source, title, body, ...picture ? {gicon: picture} : {}, isTransient: false});
    if (urgent) n.urgency = Urgency.CRITICAL;
    actions.forEach(a => n.addAction(a, () => {}));
    source.addNotification(n);
    return n;
};
// Popups that go away by themselves stay until they are closed.
const popUp = async popup => {
    globalThis.popup = popup;
    popup._resetNoModsTimeout = () => {};
    popup.show(false, '', 0);
    popup._showImmediately();
    await sleep(300);
};
const osd = async (icon, label, level, max) => {
    Main.osdWindowManager.showAll(new Gio.ThemedIcon({name: icon}), label, level, max);
    await sleep(300);
    for (const w of Main.osdWindowManager._osdWindows)
        GLib.source_remove(w._hideTimeoutId), w._hideTimeoutId = 0;
};
const banner = async (...of) => { await notify(...of); await sleep(500); Main.messageTray._updateNotificationTimeout(0); };
const app = id => Shell.AppSystem.get_default().lookup_app(`${id}.desktop`);
'''

# name → (title, group, how to open it, the actor to look at). `await` and the helpers above are available.
# Without an actor the whole screen is the surface.
MODAL = 'top()'
SURFACES = {
    # Desktop ---------------------------------------------------------------------------------------------------------
    'desktop': ('Desktop', 'Desktop and overview', '', None),
    'overview': ('Overview', 'Desktop and overview', "Main.overview.show(); await until(() => Main.overview._shown && !Main.overview.animationInProgress); const preview = () => find(a => a.constructor.name.includes('WindowPreview')); await until(preview); preview().showOverlay(false); await sleep(200)", None),
    'app-grid': ('App grid', 'Desktop and overview', "await showGrid()", None),
    'app-folder': ('App folder', 'Desktop and overview', '''await showGrid();
        const folder = Main.overview._overview.controls._appDisplay._folderIcons[0]; folder.open(); await sleep(500)''', None),
    'search': ('Search results', 'Desktop and overview', '''Main.overview.show(); await until(() => !Main.overview.animationInProgress);
        Main.overview.searchEntry.set_text('ca'); await sleep(1500)''', None),
    'search-empty': ('Search without results', 'Desktop and overview', '''Main.overview.show(); await until(() => !Main.overview.animationInProgress);
        Main.overview.searchEntry.set_text('xyzzy'); await sleep(1500);
        const r = Main.overview._overview.controls._searchController._searchResults; r._startingSearch = false; r._providers.forEach(p => (p.searchInProgress = false)); r._updateSearchProgress(); await sleep(200)''', None),
    'app-menu': ('App menu in the dock', 'Desktop and overview', '''const files = () => find(a => a._dot && a.mapped && a.app?.get_name() === 'Files'); await until(files); files().popupMenu(); await sleep(400)''', None),
    'dock-label': ('Dock label', 'Desktop and overview', '''const item = find(a => a.showLabel && a._labelText && a.mapped);
        if (item) item.showLabel(); else { const icon = find(a => a._dot && a.mapped); icon.hover = false; icon.hover = true; }  // a dock of yours shows it under the pointer
        await sleep(400)''', None),
    'desktop-menu': ('Desktop menu', 'Desktop and overview', '''const bg = Main.layoutManager._bgManagers[0].backgroundActor;
        Main.layoutManager.setDummyCursorGeometry(960, 420, 0, 0); bg._backgroundMenu.open(); await sleep(300)''', None),
    'window-menu': ('Window menu', 'Desktop and overview', '''const w = windows()[0], r = w.get_frame_rect(); Main.wm._windowMenuManager.showWindowMenuForWindow(w, Meta.WindowMenuType.WM, {x: r.x + 20, y: r.y + 20, width: 0, height: 0}); await sleep(300)''', None),
    'app-switcher': ('App switcher', 'Desktop and overview', "const {AppSwitcherPopup} = await load('ui/altTab'); await popUp(new AppSwitcherPopup())", 'popup._switcherList'),
    'window-switcher': ('Window switcher', 'Desktop and overview', "const {WindowSwitcherPopup} = await load('ui/altTab'); await popUp(new WindowSwitcherPopup())", 'popup._switcherList'),
    'panel-switcher': ('Keyboard areas switcher', 'Desktop and overview', "(await load('ui/switcherPopup')).SwitcherPopup.prototype._resetNoModsTimeout = () => {}; Main.ctrlAltTabManager.popup(false, 'switch-panels', 0); globalThis.popup = Main.uiGroup.get_children().findLast(a => a._switcherList); popup._showImmediately(); await sleep(300)", 'popup._switcherList'),
    'workspace-switcher': ('Workspace indicator', 'Desktop and overview', "const {WorkspaceSwitcherPopup} = await load('ui/workspaceSwitcherPopup'); globalThis.popup = new WorkspaceSwitcherPopup(); popup._onTimeout = () => {}; popup.display(1); await sleep(300)", None),
    'tile-preview': ('Tile preview', 'Desktop and overview', '''const w = windows()[0]; w.unmaximize?.(); global.window_manager.emit('show-tile-preview', w, new (await import('gi://Mtk')).default.Rectangle({x: 66, y: 32, width: 927, height: 1048}), 0); await sleep(300)''', None),
    # Panel menus -----------------------------------------------------------------------------------------------------
    'quick-settings': ('Quick settings', 'Panel menus', 'await openMenu(quick.menu)', 'quick.menu.box'),
    'quick-wired': ('Wired connections', 'Panel menus', "await openToggle('Wired')", 'quick.menu.box'),
    'quick-wifi': ('Wi-Fi networks', 'Panel menus', "await openToggle('Wi-Fi')", 'quick.menu.box'),
    'quick-vpn': ('VPN', 'Panel menus', "await openToggle('VPN')", 'quick.menu.box'),
    'quick-bluetooth': ('Bluetooth devices', 'Panel menus', "await openToggle('Bluetooth')", 'quick.menu.box'),
    'quick-power-mode': ('Power mode', 'Panel menus', "await openToggle('Power Mode')", 'quick.menu.box'),
    'quick-keyboard-light': ('Keyboard backlight', 'Panel menus', "await openToggle('Keyboard')", 'quick.menu.box'),
    'quick-background-apps': ('Background apps', 'Panel menus', "await openToggle('Background App')", 'quick.menu.box'),
    'quick-output': ('Sound output', 'Panel menus', "await openMenu(quick.menu); await openMenu(quick._volumeOutput._output.menu)", 'quick.menu.box'),
    'quick-input': ('Sound input', 'Panel menus', "await openMenu(quick.menu); quick._volumeInput._input.visible = true; await openMenu(quick._volumeInput._input.menu)", 'quick.menu.box'),
    'quick-power': ('Power menu', 'Panel menus', "await openMenu(quick.menu); await openMenu(quick._system._systemItem.menu)", 'quick.menu.box'),
    'date-menu': ('Calendar and notifications, empty', 'Panel menus', 'await openMenu(dates.menu)', 'dates.menu.box'),
    'date-menu-full': ('Calendar and notifications', 'Panel menus', '''await notify('Meeting in 10 minutes', 'Weekly review, Room 2', {app: app('org.gnome.Calendar') ?? app('org.gnome.Nautilus')});
        await notify('Download finished', 'Report.pdf', {app: app('org.gnome.Nautilus'), actions: ['Open', 'Show in Folder']});
        await notify('Photos copied', '24 pictures', {app: app('org.gnome.Nautilus')}); await sleep(300); Main.messageTray._bannerBin.hide(); await openMenu(dates.menu)''', 'dates.menu.box'),
    'date-menu-group': ('Notification group, open', 'Panel menus', '''for (const [a, b] of [['Download finished', 'Report.pdf'], ['Photos copied', '24 pictures'], ['Backup complete', 'Today, 09:30']]) await notify(a, b, {name: 'Files', icon: 'system-file-manager-symbolic'});
        await sleep(300); await openMenu(dates.menu); const group = find(a => a.constructor.name.includes('NotificationMessageGroup')); group?.expand?.(); await sleep(400)''', 'dates.menu.box'),
    'input-menu': ('Keyboard layouts', 'Panel menus', 'await openMenu(Main.panel.statusArea.keyboard.menu)', 'Main.panel.statusArea.keyboard.menu.box'),
    'accessibility-menu': ('Accessibility menu', 'Panel menus', "settings('org.gnome.desktop.a11y', 'always-show-universal-access-status', GLib.Variant.new_boolean(true)); await sleep(200); await openMenu(Main.panel.statusArea.a11y.menu)", 'Main.panel.statusArea.a11y.menu.box'),
    # Notifications and on-screen displays ------------------------------------------------------------------------------
    'banner': ('Notification', 'Notifications and OSD', "await banner('Download finished', 'Report.pdf is in Downloads', {app: app('org.gnome.Nautilus')})", 'Main.messageTray._bannerBin'),
    'banner-actions': ('Notification with buttons', 'Notifications and OSD', "await banner('Grace Hopper', 'Are you coming to the concert tonight?', {app: app('org.gnome.Nautilus'), actions: ['Reply', 'Mark as Read']}); Main.messageTray._expandBanner?.(false); await sleep(400)", 'Main.messageTray._bannerBin'),
    'banner-critical': ('Urgent notification', 'Notifications and OSD', "await banner('Battery almost empty', 'Plug in the charger now', {name: 'Power', icon: 'battery-caution-symbolic', urgent: true})", 'Main.messageTray._bannerBin'),
    'osd-volume': ('Volume display', 'Notifications and OSD', "await osd('audio-volume-high-symbolic', null, 0.6, 1)", 'Main.osdWindowManager._osdWindows[0]'),
    'osd-device': ('Volume display with the device', 'Notifications and OSD', "await osd('audio-headphones-symbolic', 'Headphones', 0.4, 1.5)", 'Main.osdWindowManager._osdWindows[0]'),
    'osd-text': ('Display with text only', 'Notifications and OSD', "await osd('input-touchpad-symbolic', 'Touchpad Off', null, null)", 'Main.osdWindowManager._osdWindows[0]'),
    'monitor-label': ('Monitor number', 'Notifications and OSD', "const manager = global.backend.get_monitor_manager(); Main.osdMonitorLabeler.show('org.gnome.Shell', {[manager.get_monitors()[0].get_connector()]: GLib.Variant.new_int32(1)}); await sleep(300)", None),
    'switch-monitor': ('Display switcher', 'Notifications and OSD', "const {SwitchMonitorPopup} = await load('ui/switchMonitor'); const popup = new SwitchMonitorPopup(); popup.show = Object.getPrototypeOf(SwitchMonitorPopup.prototype).show; await popUp(popup)", 'popup._switcherList'),
    # Dialogs ---------------------------------------------------------------------------------------------------------
    'run': ('Run a command', 'Dialogs', 'Main.openRunDialog(); await sleep(300)', MODAL),
    'run-error': ('Run a command, not found', 'Dialogs', "Main.openRunDialog(); await sleep(300); Main.runDialog._entryText.set_text('nothing-here'); Main.runDialog._run('nothing-here', false); await sleep(400)", MODAL),
    'log-out': ('Log out', 'Dialogs', 'await Main.endSessionDialog.OpenAsync([0, 0, 60, []], call); await sleep(300)', MODAL),
    'power-off': ('Power off', 'Dialogs', 'await Main.endSessionDialog.OpenAsync([1, 0, 60, []], call); await sleep(300)', MODAL),
    'restart': ('Restart', 'Dialogs', 'await Main.endSessionDialog.OpenAsync([2, 0, 60, []], call); await sleep(300)', MODAL),
    'power-off-busy': ('Power off with busy apps', 'Dialogs', '''await Main.endSessionDialog.OpenAsync([1, 0, 60, []], call); const d = Main.endSessionDialog, {ListSectionItem} = await load('ui/dialog');
        for (const [name, why, icon] of [['Text Editor', 'There are unsaved documents', 'org.gnome.TextEditor'], ['Files', 'Copying 24 pictures', 'org.gnome.Nautilus']])
            d._applicationSection.list.add_child(new ListSectionItem({icon_actor: new St.Icon({icon_name: icon}), title: name, description: why}));
        d._applications.push({}); d._sync(); await sleep(300)''', MODAL),
    'authentication': ('Administrator password', 'Dialogs', "const agent = await component('polkitAgent'); agent._onInitiate(null, 'org.freedesktop.policykit.exec', 'Authentication is required to install software', '', 'cookie', [GLib.get_user_name()]); const d = agent._currentDialog; d._ensureOpen?.(); d._passwordEntry.show(); d._passwordEntry.hint_text = 'Password'; d.open(); await sleep(400)", MODAL),
    'keyring': ('Unlock the keyring', 'Dialogs', "const p = (await component('keyring')).emit('new-prompt'); p.message = 'Authentication Required'; p.description = 'The login keyring did not get unlocked when you logged into your computer.'; p.password_async(null, () => {}); await sleep(400)", MODAL),
    'wifi-password': ('Wi-Fi password', 'Dialogs', '''const NM = (await import('gi://NM')).default, c = NM.SimpleConnection.new(), bytes = new GLib.Bytes(new TextEncoder().encode('Home'));
        c.add_setting(new NM.SettingConnection({id: 'Home', type: '802-11-wireless', uuid: GLib.uuid_string_random()})); c.add_setting(new NM.SettingWireless({ssid: bytes})); c.add_setting(new NM.SettingWirelessSecurity({key_mgmt: 'wpa-psk'}));
        (await component('networkAgent'))._handleRequest('1', c, '802-11-wireless-security', [], NM.SecretAgentGetSecretsFlags.USER_REQUESTED); await sleep(400)''', MODAL),
    'mount-password': ('Unlock a drive', 'Dialogs', "Main.shellMountOpDBusService.AskPasswordAsync([String(Date.now()), 'Enter a passphrase to unlock the volume\\nThe passphrase is needed to access encrypted data on Backup.', 'drive-harddisk', '', '', Gio.AskPasswordFlags.NEED_PASSWORD | Gio.AskPasswordFlags.SAVING_SUPPORTED], call); await sleep(400)", MODAL),
    'mount-busy': ('Drive in use', 'Dialogs', "Main.shellMountOpDBusService.ShowProcessesAsync([String(Date.now()), 'Volume is busy\\nOne or more applications are keeping the volume busy.', 'drive-harddisk', [], ['Unmount Anyway', 'Cancel']], call); await sleep(400)", MODAL),
    'mount-question': ('Question about a drive', 'Dialogs', "Main.shellMountOpDBusService.AskQuestionAsync([String(Date.now()), 'The device is not trusted\\nConnect to it anyway?', 'drive-harddisk', ['Connect', 'Cancel']], call); await sleep(400)", MODAL),
    'permission': ('App permission', 'Dialogs', "Main.shellAccessDialogDBusService._senderChecker.checkInvocation = async () => {}; await Main.shellAccessDialogDBusService.AccessDialogAsync(['/h' + Date.now(), '', '', 'Allow Camera to use the camera?', 'Camera wants to take pictures and record video.', 'You can change this at any time in Settings.', {}], call); await sleep(400)", MODAL),
    'location': ('Location permission', 'Dialogs', "const {GeolocationDialog} = await load('ui/status/location'); new GeolocationDialog('Weather', 'To show the forecast for where you are.', 8).open(); await sleep(400)", MODAL),
    'audio-device': ('Which device was plugged in', 'Dialogs', "Main.shellAudioSelectionDBusService.OpenAsync([['headphones', 'headset', 'microphone']], call); await sleep(400)", MODAL),
    'sticky-keys': ('Sticky keys', 'Dialogs', 'Main.kbdA11yDialog._showKbdA11yDialog(null, Meta.KeyboardA11yFlags.STICKY_KEYS_ENABLED, Meta.KeyboardA11yFlags.STICKY_KEYS_ENABLED); await sleep(400)', MODAL),
    'inhibit-shortcuts': ('App wants the shortcuts', 'Dialogs', "const {InhibitShortcutsDialog} = await load('ui/inhibitShortcutsDialog'); globalThis.popup = new InhibitShortcutsDialog(windows()[0]); popup._dialog.open(); await sleep(400)", MODAL),
    'not-responding': ('App not responding', 'Dialogs', "const {CloseDialog} = await load('ui/closeDialog'); globalThis.popup = new CloseDialog(windows()[0]); popup.vfunc_show(); await sleep(500)", 'popup._dialog'),
    'install-extension': ('Install an extension', 'Dialogs', '''const Soup = (await import('gi://Soup')).default; Soup.Session.prototype.send_and_read_async = async m => { for (const k of ['status_code', 'statusCode']) Object.defineProperty(m, k, {value: 200}); return new GLib.Bytes(new TextEncoder().encode('{"name": "Clipboard History", "uuid": "a@b"}')); };
        (await load('ui/extensionDownloader')).installExtension('a@b', call).catch(e => logError(e)); await sleep(600)''', MODAL),
    # Screenshots, typing, tools ----------------------------------------------------------------------------------------
    'screenshot': ('Screenshot, area', 'Screenshot and keyboard', 'await Main.screenshotUI.open(); await sleep(500)', None),
    'screenshot-screen': ('Screenshot, screen', 'Screenshot and keyboard', 'await Main.screenshotUI.open(); Main.screenshotUI._screenButton.checked = true; await sleep(500)', None),
    'screenshot-window': ('Screenshot, window', 'Screenshot and keyboard', 'await Main.screenshotUI.open(); Main.screenshotUI._windowButton.checked = true; await sleep(500)', None),
    'screenshot-record': ('Record the screen', 'Screenshot and keyboard', 'await Main.screenshotUI.open(); Main.screenshotUI._castButton.checked = true; await sleep(500)', None),
    'keyboard': ('On-screen keyboard', 'Screenshot and keyboard', "settings('org.gnome.desktop.a11y.applications', 'screen-keyboard-enabled', GLib.Variant.new_boolean(true)); await until(() => Main.keyboard._keyboard); Main.keyboard.open(0); await until(() => Main.keyboard.visible); await sleep(900)", 'Main.layoutManager.keyboardBox'),
    'keyboard-symbols': ('On-screen keyboard, symbols', 'Screenshot and keyboard', "settings('org.gnome.desktop.a11y.applications', 'screen-keyboard-enabled', GLib.Variant.new_boolean(true)); await until(() => Main.keyboard._keyboard); Main.keyboard.open(0); await until(() => Main.keyboard.visible); Main.keyboard._keyboard._setActiveLevel('shift'); await sleep(900)", 'Main.layoutManager.keyboardBox'),
    'keyboard-emoji': ('On-screen keyboard, emoji', 'Screenshot and keyboard', "settings('org.gnome.desktop.a11y.applications', 'screen-keyboard-enabled', GLib.Variant.new_boolean(true)); await until(() => Main.keyboard._keyboard); Main.keyboard.open(0); await until(() => Main.keyboard.visible); Main.keyboard._keyboard._toggleEmoji(); await sleep(900)", 'Main.layoutManager.keyboardBox'),
    'candidates': ('Input method suggestions', 'Screenshot and keyboard', '''const {CandidatePopup} = await load('ui/ibusCandidatePopup'); globalThis.popup = new CandidatePopup(); Main.layoutManager.uiGroup.add_child(popup.actor ?? popup);
        popup._preeditText.text = 'nihao'; popup._preeditText.show(); popup._candidateArea.setCandidates(['1', '2', '3', '4', '5'], ['你好', '你', '拟好', '泥', '尼'], 0, true); popup._candidateArea.updateButtons(true, 0, 3); popup._candidateArea.show();
        popup._setDummyCursorGeometry(900, 500, 0, 0); popup.open(0); await sleep(300)''', 'popup.bin ?? popup'),
    'inspector': ('Looking Glass', 'Screenshot and keyboard', 'Main.createLookingGlass().open(); await sleep(700)', None),
    # Lock ------------------------------------------------------------------------------------------------------------
    'lock': ('Lock screen', 'Lock and login', '', None),
    'lock-notifications': ('Lock screen with notifications', 'Lock and login', '', None),
    'unlock': ('Password to unlock', 'Lock and login', '', None),
    'unlock-wrong': ('Wrong password', 'Lock and login', '', None),
    'login': ('Log in', 'Lock and login', 'await login()', None),
    'login-password': ('Log in, password', 'Lock and login', 'await loginPassword()', None),
    'login-session': ('Log in, choice of the desktop', 'Lock and login', '''const button = (await loginPassword())._sessionMenuButton; button.clearItems(); button.addItem({name: 'GNOME', id: 'gnome'}); button.addItem({name: 'Ubuntu', id: 'ubuntu'});
        await sleep(200); button._menu.open(0); await sleep(500)''', None),
}
NEEDS_WINDOW = {'overview', 'window-menu', 'app-switcher', 'window-switcher', 'tile-preview', 'inhibit-shortcuts', 'not-responding', 'screenshot-window'}
# The login screen is another program with another user (GDM). This is the same dialog inside the test Shell, without the service that checks passwords.
LOGIN = '''
async function login() {
    const {LoginDialog} = await load('gdm/loginDialog'), shield = Main.screenShield;
    LoginDialog.prototype._ensureGreeterProxy = () => {};
    Main.sessionMode.pushMode('gdm');
    shield._dialog?.destroy();
    shield._dialog = null;
    shield._lockDialogGroup.translation_y = 0;
    shield.showDialog();
    shield._dialog._disableUserList = undefined;
    shield._dialog._updateDisableUserList();
    await sleep(1500);
    for (const item of shield._dialog._userList._items.values())
        item.remove_style_pseudo_class('logged-in');  // nobody is, when the computer starts
    return shield._dialog;
}
async function loginPassword() {
    const dialog = await login(), prompt = dialog._authPrompt;
    dialog._userSelectionBox.hide();
    prompt.setUser(dialog._userManager.list_users()[0]);
    prompt.show();
    prompt.setQuestion('Password');
    prompt.updateSensitivity({sensitive: true});
    dialog._sessionMenuButton.updateSensitivity(true);
    await sleep(500);
    return dialog;
}
'''
LOCK = {'lock': '', 'lock-notifications': '', 'unlock': "Main.screenShield._dialog._showPrompt(); await sleep(900); const p = Main.screenShield._dialog._authPrompt; p.setMessage(null, 0); p.setQuestion('Password'); p.updateSensitivity({sensitive: true}); await sleep(400)",
        'unlock-wrong': "Main.screenShield._dialog._showPrompt(); await sleep(900); const p = Main.screenShield._dialog._authPrompt; p.setMessage('Sorry, that didn’t work. Please try again.', p.constructor.MessageType?.ERROR ?? 1); await sleep(300)"}


class Surfaces:
    def __init__(self, desktop):
        self.desktop, self.empty = desktop, None
        self.reset()  # closes the overview, which is open after login, and notes what an empty desktop shows

    def js(self, code, timeout=30):
        return self.desktop.js(PRELUDE + code, timeout)

    def window(self, title='Document', app='org.gnome.TextEditor'):
        """A plain window, so that the surfaces about windows have one."""
        before = self.js('return windows().length')
        self.desktop.run('gjs', '-m', f'{INSIDE}/window.js', app, title)
        self.js(f'await until(() => windows().length > {before}, 45000); await sleep(500)', timeout=60)

    def open(self, name):
        title, group, code, actor = SURFACES[name]
        if name in NEEDS_WINDOW and not self.js('return windows().length'):
            self.window()
        if name in LOCK:
            if name == 'lock-notifications':
                self.js("await notify('Grace Hopper', 'Are you coming tonight?', {app: app('org.gnome.Nautilus')}); await notify('Backup complete', 'Today, 09:30', {name: 'Backups', icon: 'drive-harddisk-symbolic'}); await sleep(200)")
            self.js('''const s = Main.screenShield; s.lock(false); await until(() => Main.sessionMode.isLocked); await sleep(500);
                await rest(10); await until(() => !s._shortLightbox.visible && !s._longLightbox.visible, 1500).catch(() => s._onUserBecameActive()); await sleep(900)''')
            self.js(LOCK[name] or 'return 0')
        elif code:
            self.js((LOGIN if name.startswith('login') else '') + code)
        return actor or 'global.stage'

    def reset(self):
        """Closes whatever is open, for the next one."""
        self.js('''if (Main.sessionMode.isGreeter) { const s = Main.screenShield; s._dialog._sessionMenuButton._menu.close(0); s._dialog.close(); s._dialog.destroy(); s._dialog = null; s._isGreeter = false; s._lockDialogGroup.translation_y = -global.screen_height; Main.sessionMode.popMode('gdm'); }
            Main.screenShield?.deactivate(false); globalThis.popup?.destroy?.(); globalThis.popup?._dialog?.close?.(); delete globalThis.popup;
            for (const i of Object.values(Main.panel.statusArea)) i?.menu?.close?.();
            for (let i = 0; i < 5 && top(); i++) { top().close?.(); await sleep(150); }
            Main.lookingGlass?.close(); Main.osdMonitorLabeler.hide('org.gnome.Shell'); if (Main.screenshotUI.visible) Main.screenshotUI.close(true);
            find(a => a.constructor.name.includes('AppFolderDialog') && a.visible)?.popdown(); Main.overview.searchEntry.set_text(''); Main.overview.hide(); Main.keyboard.close();
            for (const s of Main.messageTray.getSources()) s.destroy(); Main.messageTray._bannerBin.show();
            windows().forEach(w => w.delete(0));
            for (const [schema, key] of [['org.gnome.desktop.a11y', 'always-show-universal-access-status'], ['org.gnome.desktop.a11y.applications', 'screen-keyboard-enabled']]) new Gio.Settings({schema_id: schema}).reset(key);
            for (const a of Main.uiGroup.get_children().filter(a => a.visible && a.constructor.name.includes('BoxPointer'))) a._delegate?.close?.(0) ?? a.hide();
            global.window_manager.emit('hide-tile-preview'); Main.uiGroup.get_children().filter(a => a.has_style_class_name?.('dash-label')).forEach(a => a.hide());
            Main.osdWindowManager._osdWindows.forEach(w => w.visible && w._hide()); Main.uiGroup.get_children().filter(a => a.constructor.name.includes('Switcher')).forEach(a => a.destroy());
            await rest(); await until(() => !Main.osdWindowManager._osdWindows.some(w => w.visible) && !Main.overview.visible && !Main.sessionMode.isLocked && !windows().length); await sleep(300)''')
        left = self.js('return [...Main.uiGroup.get_children(), ...Main.layoutManager.modalDialogGroup.get_children()].filter(a => a.visible && a.opacity && a.name !== "dashtodockContainer" && (a.width || a.height || a.get_n_children())).map(a => `${a.constructor.name} ${a.style_class ?? a.name ?? ""}`)')
        if self.empty is None:
            self.empty = set(left)
        elif stays := set(left) - self.empty:
            raise RuntimeError(f'still open: {", ".join(stays)}')

    def scheme(self, dark):
        self.js(f'''settings('org.gnome.desktop.interface', 'color-scheme', GLib.Variant.new_string('{"prefer-dark" if dark else "default"}')); await sleep(400)''')

    def box(self, actor):
        """[x, y, width, height] on screen, or None for a surface that takes the whole screen."""
        return self.js(f'const a = {actor}; return a === global.stage ? null : (e => [e.origin.x, e.origin.y, e.size.width, e.size.height])(a.get_transformed_extents())')
