# Shell map

From a component or a page of the Figma file to the files that draw it. Every component in Figma repeats its selector in its description.

**How to use it.** Find the row, open the sheets in the order given, edit where the property is set last. `17-ubuntu.css` holds what Ubuntu adds to GNOME's sheets, and it comes after them: a rule changed in `11` and set again in `17` does not move. `grep -n "quick-toggle" shell/css/*.css` shows all of them.

**Surface** is the name for `tools/shoot.py` and for `Surfaces(desktop).open(…)`. **Code** is a file of the installed Shell under `ui/`: read it with `build.stock('ui/panel.js')`, change it from `shell/js` or `shell/patches.py`.

- [Top bar](#top-bar) · [Dock](#dock) · [Menus](#menus) · [Quick settings](#quick-settings) · [Calendar and notifications](#calendar-and-notifications)
- [Displays and switchers](#displays-and-switchers) · [Overview](#overview) · [Dialogs](#dialogs) · [Screenshot and keyboard](#screenshot-and-keyboard) · [Lock and login](#lock-and-login)
- [Tokens](#tokens) · [What is not in the Shell](#what-is-not-in-the-shell)

## Top bar

Figma: Components · Shell; visible in every page of the Shell.

| Component | Selector | Sheets | Code | Surface |
|---|---|---|---|---|
| Top Bar | `#panel` | 10, 17 | `panel.js` Panel, in `Main.layoutManager.panelBox` | desktop |
| Activities Button | `#panel #panelActivities .workspace-dot` | 10, 17 | `panel.js` ActivitiesButton, WorkspaceDot | desktop |
| Panel Clock | `#panel .clock-display .clock` | 10, 17 | `dateMenu.js` DateMenuButton | desktop |
| Panel Button | `#panel .panel-button` | 10, 17 | `panelMenu.js` Button; `status/keyboard.js`, `status/accessibility.js` | input-menu, accessibility-menu |
| Panel Status | `#panel .panel-status-indicators-box` | 10 | `panel.js` QuickSettings, `_indicators` | desktop |

States: `:hover`, `:focus`, `:active` and `:checked` (menu open). On the overview the bar has `:overview`, on the lock screen the class `.unlock-screen`, on the login screen `.login-screen`. Order: `panel` in `project.toml`.

## Dock

| Component | Selector | Sheets | Code | Surface |
|---|---|---|---|---|
| Dock | `#dash .dash-background` | 12, 16 | extension `ubuntu-dock@ubuntu.com`: `docking.js` | desktop |
| Dock Icon | `#dash .dash-item-container .overview-tile` | 12, 16 | `appIcons.js`; dots in `appIconIndicators.js` | desktop |
| Dock App Grid | `#dash .show-apps` | 12, 16 | icon: `icons/symbolic/view-app-grid-ubuntu-symbolic.svg` | desktop |
| Line between groups | `#dash .dash-separator` | 12, 16: copy the longest selector there | | desktop |
| Dock Label | `.dash-label` | 12, 16 | | dock-label |

`16-dock.css` belongs to the extension and repeats most rules for each side of the screen (`.left`, `.right`, `.top`, `.bottom`) and for `.extended`, `.shrink`, `.fixed`. Find the side the design uses. Position, size, length, drives, trash and transparency are settings, not CSS: see [recipes](recipes.md#settings).

## Menus

Figma: Shell · Panel menus, Shell · Desktop and overview.

| Component | Selector | Sheets | Code | Surface |
|---|---|---|---|---|
| Popup Menu | `.popup-menu-content` | 04, 17 | `popupMenu.js` PopupMenu, `boxpointer.js` | desktop-menu, app-menu |
| Popup Menu Item | `.popup-menu-item` | 04, 17 | PopupMenuItem | desktop-menu |
| Popup Switch Item | `.popup-menu-item .toggle-switch` | 04, 03 | PopupSwitchMenuItem | quick-wifi |
| Popup Separator | `.popup-separator-menu-item` | 04 | PopupSeparatorMenuItem | desktop-menu |
| Shell Switch | `.toggle-switch` | 03 | `popupMenu.js` Switch | quick-wifi |

The distance between a menu and its button is `-arrow-rise` in `.popup-menu-boxpointer`. App menus are `.app-menu`, the menu of the desktop `.background-menu`, of a window `windowMenu.js`.

## Quick settings

Figma: Shell · Panel menus.

| Component | Selector | Sheets | Code | Surface |
|---|---|---|---|---|
| Quick Toggle | `.quick-toggle`. The battery button has this class too: `.quick-settings-system-item .power-item` gives it back its own look | 11, 17 | `quickSettings.js` QuickToggle; one file per item in `status/` | quick-settings |
| Quick Toggle with Menu | `.quick-toggle-has-menu` | 11, 17 | QuickMenuToggle | quick-settings |
| Quick Slider | `.quick-slider` | 11 | QuickSlider; `slider.js`, `.slider` in 03 | quick-settings |
| Round Icon Button | `.icon-button` | 03, 11, 17 | `status/system.js` | quick-settings |
| Battery Button | `.quick-toggle.power-item` | 11 | `status/system.js` PowerToggle | quick-settings |
| Quick Menu | `.quick-toggle-menu` | 11, 17 | QuickToggleMenu | quick-wifi, quick-bluetooth |
| Quick Menu Header | `.quick-toggle-menu .header` | 11, 17 | `setHeader()` | quick-wifi |
| Background App | `.background-app-item` | 11, 17 | `status/backgroundApps.js` | quick-background-apps |

The panel itself is `.quick-settings`, its gaps are `.quick-settings-grid { spacing-rows; spacing-columns }`. Columns, order, what is there: [recipes](recipes.md#quick-settings). The slider is drawn, not laid out: `-barlevel-height`, `-barlevel-active-background-color`, `-slider-handle-radius`.

## Calendar and notifications

Figma: Shell · Panel menus, Shell · Notifications and OSD.

| Component | Selector | Sheets | Code | Surface |
|---|---|---|---|---|
| Today Button | `.datemenu-today-button` | 05, 17 | `dateMenu.js` TodayButton | date-menu |
| Calendar Day, Day Name | `.calendar-day`, `.calendar-day-heading` | 05, 17 | `calendar.js` Calendar | date-menu |
| Calendar Arrow | `.calendar .pager-button` | 05 | `calendar.js` | date-menu |
| Events Card | `.events-button` | 05, 17 | EventsSection | date-menu |
| World Clocks Card | `.world-clocks-button` | 05, 17 | WorldClocksSection; weather: `.weather-button` | date-menu |
| Notification | `.message` | 06, 17 | `messageList.js` Message, NotificationMessage | date-menu-full, banner |
| Message Button | `.message-close-button`, `.message-expand-button` | 06 | MessageHeader | date-menu-full |
| Notification Action | `.notification-button` | 01; the row is `.notification-buttons-bin` in 06 | `messageTray.js` | banner-actions |
| Clear Button | `.message-list-clear-button` | 06 | `calendar.js` CalendarMessageList | date-menu-full |

The banner is a `.message` with `.notification-banner`, `:critical` when urgent. A group of notifications is `.message-notification-group`. A song is `.media-message` with `.message-media-control` buttons. The two halves of the menu are `.message-list` and `.datemenu-calendar-column`.

## Displays and switchers

Figma: Shell · Notifications and OSD, Shell · Desktop and overview.

| Component | Selector | Sheets | Code | Surface |
|---|---|---|---|---|
| OSD | `.osd-window` | 08, 17 | `osdWindow.js` | osd-volume, osd-device, osd-text |
| Monitor Number | `.osd-monitor-label` | 08 | `osdMonitorLabeler.js` | monitor-label |
| Switcher | `.switcher-list` | 09 | `switcherPopup.js` SwitcherList | app-switcher, window-switcher |
| Switcher Item | `.switcher-list .item-box` | 09 | `altTab.js` | app-switcher |
| Workspace Indicator | `.workspace-switcher` | 09 | `workspaceSwitcherPopup.js` | workspace-switcher |

Tile preview is `.tile-preview` in 12.

## Overview

Figma: Shell · Desktop and overview.

| Component | Selector | Sheets | Code | Surface |
|---|---|---|---|---|
| Overview Search | `.search-entry` | 12 | `overviewControls.js`, `searchController.js` | overview |
| App Grid Icon | `.icon-grid .overview-tile` | 12 | `appDisplay.js` AppIcon, `iconGrid.js` | app-grid |
| App Folder | `.app-folder` | 12 | FolderIcon | app-grid |
| App Folder Dialog | `.app-folder-dialog` | 12, 17 | AppFolderDialog | app-folder |
| Search Provider | `.search-section-content` | 12 | `search.js` ListSearchResults | search |
| Search Result | `.list-search-result` | 12 | ListSearchResult | search |
| Window Caption | `.window-caption` | 01 | `windowPreview.js` | overview |
| Window Close | `.window-close` | 12 | `windowPreview.js` | overview |

Background: `#overviewGroup`. Desktops: `.workspace-background` (12) and `workspace.js`; small ones above: `.workspace-thumbnails`. Distances between the parts are numbers in `ControlsManagerLayout` (`overviewControls.js`).

## Dialogs

| Component | Selector | Sheets | Code | Surface |
|---|---|---|---|---|
| Dialog | `.modal-dialog` | 07 | `dialog.js` Dialog, `modalDialog.js` | power-off |
| Dialog Button | `.modal-dialog-button` | 01 | `Dialog.addButton()` | power-off |
| Dialog Entry | `.modal-dialog StEntry` | 07, 01 | `components/*.js` | authentication, wifi-password |
| Dialog Check Box | `.check-box` | 03 | `checkBox.js` | sticky-keys, mount-password |
| Dialog List Item | `.dialog-list-item` | 07, 17 | ListSectionItem | power-off-busy |

Each dialog has a class of its own: `.end-session-dialog`, `.run-dialog`, `.prompt-dialog` (passwords), `.access-dialog` (permissions), `.audio-device-selection-dialog`. Title and text: `.message-dialog-title`, `.message-dialog-description` in 07.

## Screenshot and keyboard

| Component | Selector | Sheets | Code | Surface |
|---|---|---|---|---|
| Screenshot Panel | `.screenshot-ui-panel` | 09 | `screenshot.js` ScreenshotUI | screenshot |
| Screenshot Kind | `.screenshot-ui-type-button` | 09, 17 | IconLabelButton | screenshot |
| Screenshot Shutter | `.screenshot-ui-capture-button` | 09 | the circle is `.screenshot-ui-capture-button-circle` | screenshot, screenshot-record |
| Screenshot Pointer | `.screenshot-ui-show-pointer-button` | 02, 03 | | screenshot |
| Screenshot Switch, Close | `.screenshot-ui-shot-cast-button`, `.screenshot-ui-close-button` | 09, 12 | | screenshot |
| Key | `.keyboard-key` | 13 | `keyboard.js` Key | keyboard |
| Candidate | `.candidate-box` | 06; the panel is `.candidate-popup-content` in 04 | `ibusCandidatePopup.js` | candidates |

## Lock and login

| Component | Selector | Sheets | Code | Surface |
|---|---|---|---|---|
| Lock Clock | `.unlock-dialog-clock` | 15, 17 | `unlockDialog.js` UnlockDialogClock | lock |
| Password Prompt | `.login-dialog-prompt-entry` | 01, 02, 17 | `gdm/authPrompt.js`: change the look only | unlock, unlock-wrong, login-password |
| (screen) Log in | `.login-dialog` | 02, 15 | `gdm/loginDialog.js`: change the look only | login, login-password, login-session |

Notifications on the lock screen: `.unlock-dialog-notifications-container`. The blur of the wallpaper is two numbers in `unlockDialog.js`: `BLUR_BRIGHTNESS`, `BLUR_RADIUS`. The lock screen always uses the dark style sheet. The login screen shares sheets 02 and 15; `tools/login.py` builds its theme and `docs/install.md` tells how to turn it on. Its logo is a setting of the computer (`org.gnome.login-screen logo`), not of the package.

## Tokens

`design/tokens.json` holds `[light, dark]` for each colour. The same name is a Figma variable (`shell/menu`), a CSS variable (`var(--shell-menu)`) and a key of the file.

| Group | What it colours |
|---|---|
| `shell/*` | The Shell |
| `accent/*` | The accent colour in apps. In the Shell it is `shell/accent`, `shell/on-accent`. Left as they are, both follow the colour chosen in Settings |
| `app/*`, `text/*`, `fill/*`, `border/*`, `tint/*` | GTK 4 and GTK 3 apps |

`shell/on-accent` is the text on the accent colour, `shell/on-dark` the white text of the dark surfaces: tooltips, volume display, screenshot tool, on-screen keyboard. A light design changes the second one together with `shell/dark-text`. In Figma both are `shell/on-accent`.

A `dark-` prefix (`shell/dark-entry`) marks parts that stay dark in both styles: overview, lock screen, on-screen displays.

## What is not in the Shell

| You see | Who draws it | What you can change |
|---|---|---|
| Icons on the desktop | extension `ding@rastersoft.com`, a GTK 4 program | tokens, `gtk/gtk-4.0.css` |
| Files, Settings, every app | the app | tokens, GTK CSS, icons: see [apps](apps.md) |
| Window title bars | the app, or GTK for older ones | GTK CSS |
| Open and Save, permission to share the screen | `xdg-desktop-portal-gnome` | tokens, GTK CSS |
| The screen while the computer starts | Plymouth | out of scope |
