"""The components of the Shell: how to recognise them in a captured screen and what is editable. The states come from capture/gallery_shell.py."""
from library import Component
from tree import above


def shell(name, match, variant=None, **more):
    return Component(name, match, variant, page='Shell', toolkit='shell', **more)


def state(node, *known):
    """`known` names, first the ones that win."""
    flags = {'Disabled': 'insensitive', 'Pressed': 'active', 'Open': 'active', 'Selected': 'selected', 'On': 'checked', 'Hover': 'hover', 'Focus': 'focus'}
    return next((name for name in known if flags[name] in node.state), 'Normal')


def kind(*types):
    return lambda n: n.type in types


def cls(name, *without):
    return lambda n: name in n.cls and not set(without) & set(n.cls)


def on(node):
    return str('checked' in node.state)


def open_menu(root):
    names = {'ActivitiesButton': 'Overview', 'DateMenuButton': 'Calendar', 'QuickSettings': 'Quick settings', 'InputSourceIndicator': 'Keyboard'}
    return next((names[n.type] for n in root if n.type in names and {'active', 'checked'} & set(n.state)), 'None')


def top_bar(node):
    if node.type != 'Panel' or node.find('.panel-button') and any(n.type == 'ATIndicator' for n in node):
        return False
    return True


def running(node):
    dots = next((n for n in node if n.type == 'IndicatorDrawingArea'), None)
    return str(min(2, len(dots.fills))) if dots else '0'


def item_kind(node):
    ornament, icons = node.find('image.popup-menu-ornament'), [n for n in node if n.icon]
    if icons and 'popup-menu-icon' in icons[0].cls:
        return 'Icon'
    if ornament and ornament.icon:
        return 'Checked' if 'dot' not in ornament.icon['name'] else 'Chosen'
    return 'Plain'


def plain_item(node):
    """One label, with an ornament or an icon before it."""
    if 'popup-menu-item' not in node.cls or {'popup-separator-menu-item', 'background-app-item'} & set(node.cls) or node.type == 'PopupSwitchMenuItem':
        return False
    shown = [n for n in node if n.text and n.text['v'].strip() or n.icon]
    icons = [n for n in shown if n.icon]
    return len([n for n in shown if n.text]) == 1 and not (shown[0].text and icons) and (len(icons) <= 1 or len(icons) == 2 and 'popup-menu-ornament' in icons[1].cls)


ITEM = ('Disabled', 'Pressed', 'Hover', 'Focus')
SHELL = [
    # Whole pieces first: inside another component only the smaller ones are looked for.
    shell('Top Bar', top_bar, lambda n: {'Open': 'Lock screen' if n.find('.unlock-screen') or 'unlock-screen' in n.cls else open_menu(n)}),
    shell('Panel Clock', kind('DateMenuButton'), lambda n: {'State': state(n, 'Open', 'Hover', 'Focus')}, text={'Clock': 'label.clock'}),
    shell('Panel Button', kind('InputSourceIndicator', 'ATIndicator'), lambda n: {'Content': 'Icon' if n.type == 'ATIndicator' else 'Text', 'State': state(n, 'Open', 'Hover', 'Focus')}, text={'Label': 'label'}, icon={'Icon': 'image'}),
    shell('Panel Status', kind('QuickSettings'), lambda n: {'State': state(n, 'Open', 'Hover', 'Focus')}, slot={'Icons': '.panel-status-indicators-box'}),
    shell('Activities Button', kind('ActivitiesButton'), lambda n: {'State': 'Open' if 'checked' in n.state else state(n, 'Open', 'Hover', 'Focus')}),
    shell('Dock', cls('dashtodockBox'), slot={'Apps': '.dashtodockBoxContainer'}),
    shell('Dock Icon', kind('DockAppIcon', 'DockLocationsPlaceAppIcon', 'DockAppIconBase'), lambda n: {'Windows': running(n), 'State': 'Active' if 'focused' in n.cls else state(n, 'Pressed', 'Hover')}, icon={'App': 'image'}),
    shell('Dock App Grid', cls('show-apps'), lambda n: {'State': state(n, 'Pressed', 'On', 'Hover')}),
    shell('Dock Label', cls('dash-label'), text={'Label': 'label'}),
    shell('Popup Separator', cls('popup-separator-menu-item')),
    shell('Popup Switch Item', kind('PopupSwitchMenuItem'), lambda n: {'On': on(n.find('.toggle-switch')), 'State': state(n, 'Hover')}, text={'Label': 'label'}),
    shell('Background App', cls('background-app-item'), lambda n: {'State': state(n, 'Hover')}, text={'Name': 'label.title', 'Status': 'label.subtitle'}, icon={'App': 'image.popup-menu-icon'}),
    shell('Popup Menu Item', plain_item, lambda n: {'Kind': item_kind(n), 'State': state(n, *ITEM) if 'popup-inactive-menu-item' not in n.cls else 'Disabled'}, text={'Label': 'label'}, icon={'Icon': 'image.popup-menu-icon'}, show={'Show check': 'image.popup-menu-ornament'}),
    shell('Popup Menu', cls('popup-menu-content', 'quick-settings', 'datemenu-popover', 'login-dialog-auth-menu-button-popup-menu-box'), slot={'Items': '.popup-menu-content'}),
    shell('Shell Switch', cls('toggle-switch'), lambda n: {'On': on(n)}),
    shell('Quick Toggle with Menu', cls('quick-toggle-has-menu'), lambda n: {'On': on(n), 'State': state(n.kids[0].kids[0] if n.kids and n.kids[0].kids else n, 'Hover', 'Focus')},
          text={'Title': 'label.quick-toggle-title', 'Subtitle': 'label.quick-toggle-subtitle'}, icon={'Icon': 'image.quick-toggle-icon'}, show={'Show subtitle': 'label.quick-toggle-subtitle'}),
    shell('Battery Button', cls('power-item'), lambda n: {'State': state(n, 'Pressed', 'Hover')}, text={'Charge': 'label'}, icon={'Icon': 'image'}),
    shell('Quick Toggle', cls('quick-toggle', 'power-item'), lambda n: {'On': on(n), 'State': state(n, 'Pressed', 'Hover', 'Focus')} if n.parent and 'background-apps-quick-toggle' not in n.cls and 'quick-toggle-has-menu' not in n.parent.cls + (n.parent.parent.cls if n.parent.parent else []) else None,
          text={'Title': 'label.quick-toggle-title'}, icon={'Icon': 'image.quick-toggle-icon'}),
    shell('Quick Slider', cls('quick-slider'), lambda n: {'Menu': str(len(n.all('button.icon-button')) > 1)}),
    shell('Quick Menu Header', lambda n: 'header' in n.cls and n.find('label.title') and n.find('image.icon'), lambda n: {'Active': str(bool(n.find('image.icon.active')))}, text={'Title': 'label.title'}, icon={'Icon': 'image.icon'}),
    shell('Quick Menu', lambda n: False),
    shell('Calendar Arrow', cls('pager-button'), lambda n: {'Way': 'Back' if 'calendar-change-month-back' in n.cls else 'Forward', 'State': state(n, 'Pressed', 'Hover', 'Focus')} if any('calendar-change' in c for c in n.cls) else None),
    shell('Calendar Day', cls('calendar-day'), lambda n: {'Kind': 'Today' if 'calendar-today' in n.cls else 'Other month' if 'calendar-other-month' in n.cls else 'Weekday',
          'Events': str('calendar-day-with-events' in n.cls and not {'calendar-today', 'calendar-other-month'} & set(n.cls)), 'State': state(n, 'Pressed', 'Selected', 'Hover', 'Focus')}, text={'Day': 'label'}),
    shell('Calendar Day Name', cls('calendar-day-heading'), text={'Letter': 'label'}),
    shell('Today Button', cls('datemenu-today-button'), lambda n: {'State': state(n, 'Pressed', 'Hover', 'Focus')}, text={'Day': 'label.day-label', 'Date': 'label.date-label'}),
    shell('Events Card', lambda n: 'events-button' in n.cls and len(n.all('label')) == 2, lambda n: {'State': state(n, 'Pressed', 'Hover', 'Focus')}, text={'Title': 'label.events-title', 'Text': 'label.event-placeholder'}),
    shell('World Clocks Card', lambda n: 'world-clocks-button' in n.cls and len(n.all('label')) == 1, lambda n: {'State': state(n, 'Pressed', 'Hover', 'Focus')}, text={'Title': 'label'}),
    shell('Clear Button', cls('message-list-clear-button'), lambda n: {'State': state(n, 'Disabled', 'Pressed', 'Hover', 'Focus')}, text={'Label': 'label'}),
    shell('Message Button', lambda n: n.css == 'button' and any(c.startswith('message-') and c.endswith('-button') for c in n.cls) and n.box[2] < 34 and 'message-list-clear-button' not in n.cls,
          lambda n: {'State': state(n, 'Pressed', 'Hover', 'Focus')}, icon={'Icon': 'image'}),
    shell('Notification Action', cls('notification-button'), lambda n: {'State': state(n, 'Pressed', 'Hover', 'Focus')}, text={'Label': 'label'}),
    shell('Notification', lambda n: 'message' in n.cls and not n.find('.notification-button') and not n.find('.message-expand-button'), lambda n: {'Place': 'Banner' if 'notification-banner' in n.cls else 'List', 'State': state(n, 'Hover')},
          text={'App': 'label.message-source-title', 'Time': 'label.event-time', 'Title': 'label.message-title', 'Text': 'label.message-body'}, icon={'App icon': 'image.message-source-icon'}),
    shell('OSD', cls('osd-window'), lambda n: {'Content': ('Label and level' if n.find('.level') else 'Label') if n.find('label') else 'Level'} if n.find('image') else None, text={'Label': 'label'}, icon={'Icon': 'image'}),
    shell('Monitor Number', cls('osd-monitor-label'), text={'Number': 'label'}),
    shell('Switcher Item', lambda n: 'item-box' in n.cls and len(n.all('label')) == 1 and n.find('image') and not n.find('.thumbnail'), lambda n: {'State': state(n, 'Selected')}, text={'Label': 'label'}, icon={'Icon': 'image'}),
    shell('Switcher', cls('switcher-list'), slot={'Items': '.switcher-list-item-container'}),
    shell('Workspace Indicator', cls('workspace-switcher')),
    shell('Overview Search', cls('search-entry'), lambda n: {'Content': 'Hint' if n.find('label.hint-text') else 'Text', 'State': state(n, 'Focus', 'Hover')}, text={'Text': ['label.hint-text', 'text']}),
    shell('App Folder', kind('FolderIcon'), lambda n: {'State': state(n, 'Pressed', 'Hover', 'Focus')}, text={'Name': 'label'}, icon={f'App {i + 1}': f'image#{i}' for i in range(4)}),
    shell('App Grid Icon', lambda n: n.type in ('AppIcon', 'GridSearchResult') and 'overview-tile' in n.cls + ['overview-tile'] * (n.type == 'GridSearchResult') and n.find('label'), lambda n: {'State': state(n, 'Pressed', 'Selected', 'Hover', 'Focus')}, text={'Name': 'label'}, icon={'App': 'image'}),
    shell('App Folder Dialog', cls('app-folder-dialog'), text={'Name': 'label.folder-name-label'}, slot={'Apps': '.icon-grid'}),
    shell('Search Result', cls('list-search-result'), lambda n: {'State': state(n, 'Pressed', 'Hover', 'Focus')}, text={'Name': '.list-search-result-title label', 'Description': 'label.list-search-result-description'}, icon={'Icon': 'image'}),
    shell('Search Provider', lambda n: 'search-section-content' in n.cls and n.find('.list-search-results'), text={'App': '.list-search-provider-details label'}, icon={'Icon': 'image'}, slot={'Results': '.list-search-results'}),
    shell('Window Caption', cls('window-caption'), text={'Title': 'label'}),
    shell('Window Close', cls('window-close'), lambda n: {'State': state(n, 'Pressed', 'Hover')}),
    shell('Dialog Button', cls('modal-dialog-button'), lambda n: {'Style': 'Default' if 'default' in n.state else 'Plain', 'State': state(n, 'Disabled', 'Pressed', 'Hover', 'Focus')}, text={'Label': 'label'}),
    shell('Dialog Entry', lambda n: n.css == 'entry' and n.type in ('Entry', 'PasswordEntry') and any('modal-dialog' in p.cls for p in above(n)), lambda n: {'Kind': 'Password' if n.type == 'PasswordEntry' else 'Text', 'State': state(n, 'Disabled', 'Focus', 'Hover')}, text={'Text': ['label.hint-text', 'text']}),
    shell('Dialog Check Box', cls('check-box'), lambda n: {'On': on(n), 'State': state(n, 'Hover', 'Focus')}, text={'Label': 'label'}),
    shell('Dialog List Item', cls('dialog-list-item'), text={'Name': 'label.dialog-list-item-title', 'Description': 'label.dialog-list-item-title-description'}, icon={'Icon': 'image'}),
    shell('Dialog', cls('modal-dialog'), slot={'Content': '.modal-dialog-content-box', 'Buttons': '.modal-dialog-button-box'}),
    shell('Screenshot Kind', cls('screenshot-ui-type-button'), lambda n: {'On': on(n), 'State': state(n, 'Disabled', 'Pressed', 'Hover')}, text={'Label': 'label'}, icon={'Icon': 'image'}),
    shell('Screenshot Shutter', cls('screenshot-ui-capture-button'), lambda n: {'Mode': 'Video' if n.find('.screenshot-ui-capture-button-circle') and 'cast' in n.state + n.find('.screenshot-ui-capture-button-circle').state else 'Picture', 'State': state(n, 'Pressed', 'Hover')}),
    shell('Screenshot Switch', cls('screenshot-ui-shot-cast-button'), lambda n: {'Of': 'Picture' if 'photo' in n.find('image').icon['name'] else 'Video', 'On': on(n), 'State': state(n, 'Hover')}),
    shell('Screenshot Pointer', cls('screenshot-ui-show-pointer-button'), lambda n: {'On': on(n), 'State': state(n, 'Hover')}),
    shell('Screenshot Close', cls('screenshot-ui-close-button'), lambda n: {'State': state(n, 'Pressed', 'Hover')}),
    shell('Screenshot Panel', lambda n: False),
    shell('Round Icon Button', lambda n: 'icon-button' in n.cls and n.find('image') and abs(n.box[2] - n.box[3]) < 3 and 'quick-toggle-menu-button' not in n.cls, lambda n: {'Style': 'Flat' if 'flat' in n.cls else 'Filled', 'State': state(n, 'Pressed', 'Hover', 'Focus')}, icon={'Icon': 'image'}),
    shell('Key', cls('keyboard-key'), lambda n: {'Kind': 'Letter' if 'default-key' not in n.cls else 'Function' if n.find('image') else 'Function text', 'State': state(n, 'Pressed', 'Hover', 'Focus')}, text={'Label': 'label'}, icon={'Icon': 'image'}),
    shell('Candidate', cls('candidate-box'), lambda n: {'State': state(n, 'Selected', 'Hover')}, text={'Number': 'label', 'Text': 'label#1'}),
    shell('Lock Clock', cls('unlock-dialog-clock'), text={'Time': 'label.unlock-dialog-clock-time', 'Date': 'label.unlock-dialog-clock-date', 'Hint': 'label.unlock-dialog-clock-hint'}),
    shell('Password Prompt', lambda n: n.css == 'entry' and 'login-dialog-prompt-entry' in n.cls, lambda n: {'State': state(n, 'Disabled', 'Focus')}, text={'Text': ['label.hint-text', 'text']}),
]

