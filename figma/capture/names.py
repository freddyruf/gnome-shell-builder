"""What the crawler's screens are called in the Figma file, by app. None leaves a screen out: the same window twice, or one with nothing new."""
SHORTCUTS = {'Menu Keyboard Shortcuts': 'Main menu'}

NAMES = {
    'archives': {'Open': 'File chooser', 'Menu New Archive': 'Main menu'},
    'backups': SHORTCUTS | {'Create Your First Backup': 'New backup', 'Restore From a Previous Backup': 'Restore'},
    'calculator': {'Menu x': 'Constants menu', 'Menu fx': 'Functions menu', 'Menu Basic': 'Mode menu', 'Advanced': 'Advanced mode'},
    'calendar': {'Menu December 2026': 'Month picker', 'Menu Synchronize Calendars': 'Main menu', 'Toggle Sidebar': 'Sidebar', 'Search Events': 'Search', 'Previous Month': None, 'Next Month': 'Month with events',
                 'Week': 'Week view', 'Synchronize Calendars': None, 'Date & Time Settings': None, 'Add Event': 'New event', 'All Day': None, 'Weather': 'Weather menu'},
    'characters': SHORTCUTS,
    'clocks': SHORTCUTS | {'Cancel': 'Timer running'},
    'disk-usage': {'Menu Scan Folder': 'Main menu', 'Home Folder': 'Scan result'},
    'connections': {'list-add': 'New connection', 'list-remove': 'Delete connection', 'emblem-system': 'Edit connection', 'Menu': 'Connection types', 'Create': 'New connection · Ethernet', 'Menu Device link negotiation. If Manual is chosen, Speed and': 'Link negotiation menu',
                    'Default': None, 'Menu The MAC address entered here will be used as hardware a': 'Cloned address menu', 'Menu This option locks this connection to the network device': 'Device menu',
                    **{tab: f'Edit connection · {tab}' for tab in ('General', '802.1X Security', 'DCB', 'Proxy', 'IPv4 Settings', 'IPv6 Settings')}},
    'disks': {'Menu Application Menu': 'Main menu', 'Menu Drive Options': 'Drive menu', 'Additional partition options': 'Partition menu', 'Delete selected partition': 'Delete partition', 'New Disk Image': 'New disk image',
              'Attach Disk Image .iso, .img': 'Attach disk image'},
    'document-viewer': {'Menu Print': 'Document menu', 'Menu Open': 'Main menu', 'Zoom In': None, 'Zoom Out': None, 'Edit Document': 'Annotations', 'Toggle Sidebar': 'Without sidebar', 'Present as Slideshow': 'Presentation'},
    'files': {'Menu New Folder': 'Folder menu', 'Menu Icon Size': 'Sort menu', 'Home': 'Location bar', 'Pictures': 'Search', 'Search Current Folder': None, 'view-list': 'List view', 'Zoom In': None},
    'help': {'Menu Add Bookmark': 'Bookmarks'},
    'image-viewer': {'Menu 300': 'Zoom menu', 'Previous Image': None, 'Toggle Zoom': None, 'Toggle Fullscreen': 'Full screen', 'Edit Image': 'Edit'},
    'input-methods': {'Menu': 'Property panel menu', 'Menu 2': 'Orientation menu', '...': 'Shortcut', '... 2': 'Press a key', 'Hyper': None, 'Delete': None},
    'languages': {'Menu If you need to type in languages, which require more co': 'Input method menu', 'Apply System-Wide': None, 'Regional Formats': 'Regional formats'},
    'logs': {'Menu Logs': None, 'Search all the logs of the current category': None, 'Ignore': 'Search'},
    'music': {'Menu open-menu': 'Main menu', 'Menu': 'Add menu', 'Menu Playlist': 'Playlist menu', 'Menu Edit': 'Edit menu', 'media-skip-backward': 'Library', 'media-playback-start': 'Playing', 'media-skip-forward': None, 'audio-volume-muted': 'Volume',
              **dict.fromkeys(('Track', 'Title', 'Genre', 'Artist', 'Album', 'Time', 'Check for New Devices')), 'View': 'View menu', 'Tools': 'Tools menu', 'Load from File': 'Load playlist', 'New Automatic Playlist': 'New automatic playlist', 'Add to Playlist': 'Add to playlist menu'},
    'passwords': {'Menu Add a new key or item': 'Add menu', 'Menu open-menu': 'Main menu', 'Menu view-more': 'Filter menu', 'OpenSSH keys': 'Narrow window'},
    'photos': {'Main window': 'Welcome', 'Library': 'Import complete', 'OK': 'Main window'},
    'profiler': SHORTCUTS | {'Unwind Stacks in User Space': None, 'Record to Memory': 'Recording'},
    'remote-desktop': {'Menu Select the protocol to use with the quick connect bar.': 'Protocol menu', 'Menu Remmina main menu': 'Main menu', 'Show search bar': None, 'Toggle view': None,
                       'New connection profile': 'New connection', 'Menu': 'Protocol list', 'Menu Use  as subgroup delimiter': None, 'Menu Performance optimisations based on the network connecti': None, 'Cancel': None,
                       **{tab: f'Connection · {tab}' for tab in ('Advanced', 'Behavior', 'SSH Tunnel', 'Notes')}},
    'resources': {'Menu Preferences': 'Main menu', '1TB Drive': 'Drive'},
    'scanner': {'Menu Single Page': 'Scan menu', 'Menu Email': 'Main menu'},
    'terminal': {'Menu 100': 'Main menu', 'New Terminal': 'Tabs', 'Show Open Tabs': 'Tab overview'},
    'text-editor': {'Menu Open': 'Open menu', 'Menu 100': 'Main menu'},
    'torrents': {'Menu': 'Status menu', 'Menu 2': 'Tracker menu', 'Menu Limit Download Speed': 'Options menu', 'Menu Total Ratio': 'Statistics menu'},
    'updater': {'Install or remove': 'Details of updates'},
    'usb-creator': {'Other...': 'Choose an image', 'Recent': None},
    'videos': {'Menu audio-volume-low': 'Volume', 'Menu Language': 'Main menu'},
}

NAMES |= {
    'settings-about': {'Menu Keyboard Shortcuts': 'Main menu', 'Region & Language': None, 'Date & Time': None, 'Users': None, 'Secure Shell': None, 'Software Updates': None, 'Copy': None, '50.3': 'Toast'},
    'settings-system': {'Copy': 'Secure Shell copied'},
    'settings-applications': {'Advanced Network Configuration': None, 'App Center': None, 'Backups': None, 'Calculator': 'An app'},
    'settings-notifications': {'Backups': None, 'Clocks': None, 'File Roller': None, 'Rhythmbox': None, 'Files': 'An app'},
    'settings-keyboard': {'Other': 'Input source language', 'More': 'Input source more', 'Navigation': None, 'Screenshots': None, 'Sound and Media': None, 'Typing': None, 'Windows': None, 'Launchers': 'Shortcuts · Launchers',
                          'View and Customize Shortcuts': 'Shortcuts', 'Custom Shortcuts': 'Shortcuts · Custom', 'Reset All': 'Reset all shortcuts', 'A user-defined custom Layout': None},
    'settings-mouse': {'Menu Turning mouse acceleration off can allow faster and mor': 'Mouse acceleration', 'Test Settings': 'Test · Clicking', 'Scrolling': 'Test · Scrolling'},
    'settings-network': {
        'Add Ethernet Connection': 'New profile', 'Network Options': 'Wired options', 'Remove Connection Profile': 'Remove connection', 'Menu The MAC address entered here will be used as hardware a': 'Cloned address menu',
        **{tab: f'New profile · {tab}' for tab in ('Identity', 'IPv4', 'IPv6', 'Security')}, **{f'{tab} 2': f'Wired options · {tab}' for tab in ('Identity', 'IPv4', 'IPv6', 'Security')},
        **dict.fromkeys(('WireGuard', 'Menu', 'Details', 'Identity 3', 'IPv4 3', 'IPv6 3', 'Security 3'))},
    'settings-online-accounts': {'Sign In': None, 'Copy Link': 'Waiting for the browser', 'Copy Link 2': None, 'Dismiss': None, 'Dismiss 2': None, 'Use Organization Account': 'Microsoft 365 organization', 'Encryption': 'Encryption menu',
                                 'Enterprise Authentication': 'Kerberos'},
    'settings-bluetooth': {'Sound Settings': None},
    'settings-power': {'Power Button Behavior': 'Power button menu'},
    'settings-search': {'Menu Move Up': 'Result menu'},
    'settings-sharing': {'Menu Media sharing allows streaming pictures, music and vide': 'What is media sharing', 'Remove Folder': None, 'Remove Folder 2': None, 'Media Sharing 2': 'Media Sharing without folders'},
    'settings-sound': {'Test': 'Test speakers', 'Output Device': 'Output device menu'},
    'settings-ubuntu': {'Show on': 'Show on menu', 'Position on Screen': 'Position menu'},
    'settings-display': {'Orientation': 'Orientation menu', 'Scale': 'Scale menu'},
    'settings-wellbeing': {'Menu Disabling screen time recording stops screen time data': 'Disable menu', 'Disable Screen Time': 'Screen time disabled'},
    'settings-wifi': {'Menu': 'Security menu', 'Menu 2': 'Connection menu', 'Turn On Wi-Fi Hotspot': 'Hotspot', 'Connect to Hidden Network': 'Hidden network', 'Forget Network': 'No saved networks', 'Menu 3': None, 'Menu 4': 'MAC address menu', 'Menu 5': 'Security types menu',
                      'Menu The MAC address entered here will be used as hardware a': 'Cloned address menu', **{tab: f'Network Options · {tab}' for tab in ('Identity', 'IPv4', 'IPv6', 'Security')}},
    'settings-wwan': {'Mobile Data': 'Access points', '2G, 3G, 4G': None, '3G, 4G Preferred': None, '3G, 4G': None, '2G, 3G Preferred': None, '2G, 3G': None, '4G Only': None, '3G Only': None, '2G Only': None, 'Set': None,
                      'Lock SIM with PIN': 'SIM unlocked', 'Next': 'Enter the PIN'},
}
KEYBOARD_LAYOUTS = ('Abkhazian', 'Akan', 'Albanian', 'Amharic', 'Arabic')  # the list of the languages: every one opens the same page


def name(folder, captured):
    """The name of a captured screen, or None when it adds nothing."""
    if folder == 'settings-keyboard' and captured.startswith(KEYBOARD_LAYOUTS):
        return None
    return NAMES.get(folder, {}).get(captured, captured)
