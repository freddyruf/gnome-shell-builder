"""Every app of a full Ubuntu 26.04 install. `steps` are states worth drawing that a click does not reach; `skip` are things not to press."""
H = '/home/user'
MODERN, CLASSIC = 'gtk4', 'gtk3'
ROW = 'next(w for w in walk(front()[1]) if isinstance(w, Gtk.TreeView)).set_cursor(Gtk.TreePath("{}"), None, False)'

APPS = {
    # Core apps
    'files': {'name': 'Files', 'run': ['nautilus', '--new-window', H], 'steps': {
        'List view': "press('view-list')", 'Pictures folder': f"act('slot.open-location', '\"file://{H}/Pictures\"')"}, 'skip': ['Files']},
    'text-editor': {'name': 'Text Editor', 'run': ['gnome-text-editor', f'{H}/Documents/Notes.txt']},
    'calculator': {'name': 'Calculator', 'run': ['gnome-calculator'], 'skip': list('0123456789+−×÷=%().C') + ['mod', '↑n', '↓n']},
    'calendar': {'name': 'Calendar', 'run': ['gnome-calendar'], 'settle': 1.5},
    'clocks': {'name': 'Clocks', 'run': ['gnome-clocks']},
    'characters': {'name': 'Characters', 'run': ['/usr/bin/gnome-characters'], 'settle': 1.5, 'limit': 14},
    'fonts': {'name': 'Fonts', 'run': ['gnome-font-viewer'], 'settle': 1.5, 'limit': 12},
    'logs': {'name': 'Logs', 'run': ['gnome-logs'], 'settle': 1.5},
    'image-viewer': {'name': 'Image Viewer', 'run': ['loupe', f'{H}/Pictures/Bluebells.jpg'], 'settle': 1.5},
    'document-viewer': {'name': 'Document Viewer', 'run': [f'{H}/bin/papers', f'{H}/Documents/Report.pdf'], 'settle': 1.5},
    'videos': {'name': 'Video Player', 'run': ['showtime', '--new-window', f'{H}/Videos/Walk.webm'], 'settle': 2},
    'camera': {'name': 'Camera', 'run': ['snapshot'], 'settle': 1.5},
    'scanner': {'name': 'Document Scanner', 'run': ['simple-scan'], 'settle': 1.5},
    'terminal': {'name': 'Terminal', 'run': ['ptyxis', '--standalone'], 'settle': 1.5},
    'resources': {'name': 'Resources', 'run': ['resources'], 'settle': 2.5},
    'disks': {'name': 'Disks', 'run': ['gnome-disks'], 'toolkit': CLASSIC, 'settle': 1.5, 'setup': ROW.format(0), 'steps': {
        'USB drive': ROW.format(1), 'No device selected': 'next(w for w in walk(front()[1]) if isinstance(w, Gtk.TreeView)).get_selection().unselect_all()', 'Back': ROW.format(0)}},
    'disk-usage': {'name': 'Disk Usage Analyzer', 'run': ['baobab'], 'settle': 1.5},
    'passwords': {'name': 'Passwords and Keys', 'run': ['seahorse'], 'toolkit': CLASSIC, 'settle': 1.5},
    'help': {'name': 'Help', 'run': ['yelp'], 'settle': 2, 'depth': 1},
    'profiler': {'name': 'Sysprof', 'run': ['sysprof'], 'settle': 1.5},
    'keyboard-map': {'name': 'Keyboard Layout Viewer', 'run': ['tecla'], 'settle': 1.5, 'depth': 1},
    'backups': {'name': 'Backups', 'run': ['deja-dup'], 'settle': 1.5},
    'archives': {'name': 'Archive Manager', 'run': ['file-roller', f'{H}/Downloads/photos.zip'], 'settle': 1.5},
    'music': {'name': 'Rhythmbox', 'run': ['rhythmbox', '--no-registration'], 'toolkit': CLASSIC, 'settle': 3},
    'photos': {'name': 'Shotwell', 'run': ['shotwell'], 'toolkit': CLASSIC, 'settle': 3, 'steps': {
        'Library': "press('OK'); GLib.timeout_add(900, lambda: START.__setitem__(slice(None), windows()))"}},
    'torrents': {'name': 'Transmission', 'run': [f'{H}/bin/transmission-gtk'], 'settle': 1.5},
    'remote-desktop': {'name': 'Remmina', 'run': ['remmina'], 'toolkit': CLASSIC, 'settle': 2},
    'usb-creator': {'name': 'Startup Disk Creator', 'run': ['usb-creator-gtk'], 'toolkit': CLASSIC, 'settle': 1.5},
    'updater': {'name': 'Software Updater', 'run': ['update-manager', '--no-update'], 'toolkit': CLASSIC, 'settle': 4, 'patience': 45},
    'languages': {'name': 'Language Support', 'run': ['/usr/bin/gnome-language-selector'], 'toolkit': CLASSIC, 'settle': 2},
    'connections': {'name': 'Advanced Network Configuration', 'run': ['nm-connection-editor'], 'toolkit': CLASSIC, 'settle': 1.5, 'depth': 3},
    'input-methods': {'name': 'IBus Preferences', 'run': ['ibus-setup'], 'toolkit': CLASSIC, 'settle': 1.5},
    'zenity': {'name': 'Zenity', 'run': ['zenity', '--question', '--title', 'Question', '--text', 'Do you want to continue?'], 'depth': 0},
}
PANELS = {'wifi': 'Wi-Fi', 'network': 'Network', 'wwan': 'Mobile Network', 'bluetooth': 'Bluetooth', 'display': 'Displays', 'sound': 'Sound', 'power': 'Power', 'multitasking': 'Multitasking',
          'background': 'Appearance', 'ubuntu': 'Ubuntu Desktop', 'applications': 'Apps', 'notifications': 'Notifications', 'search': 'Search', 'online-accounts': 'Online Accounts', 'sharing': 'Sharing',
          'wellbeing': 'Wellbeing', 'mouse': 'Mouse & Touchpad', 'keyboard': 'Keyboard', 'color': 'Color Management', 'printers': 'Printers', 'wacom': 'Drawing Tablet',
          'universal-access': 'Accessibility', 'privacy': 'Privacy & Security', 'system': 'System', 'about': 'About'}
APPS |= {f'settings-{panel}': {'name': 'Settings', 'panel': title, 'run': ['gnome-control-center', panel], 'settle': 1.5, 'size': (980, 760), 'pages': True, 'depth': 3,
                               'limit': 6 if panel in ('applications', 'notifications') else 34,  # every app has the same page
                               'skip': [*PANELS.values(), 'Settings', 'Main Menu', 'Search', *(['Keyboard Shortcuts'] if panel != 'about' else [])]}
         for panel, title in PANELS.items()}
