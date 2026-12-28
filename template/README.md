# Your desktop

This folder becomes a `.deb` that adds a second session to the login screen of Ubuntu 26.04 (GNOME Shell 50). Ubuntu's own session and its files are not changed.

Before you change anything the result looks exactly like Ubuntu. That is deliberate: every difference you see later is one you made.

## Start

```bash
sudo apt install python3-pil python3-pytest bubblewrap mutter-dev-bin libgio-2.0-dev-bin dconf-cli
```

1. Put your name and the name of the desktop in [`project.toml`](project.toml).
2. Look at it: `python3 tools/preview.py` opens the desktop in a window.
3. Take pictures of every surface without opening a window: `python3 tools/shoot.py`.

## Where things are

| You want to change | File |
|---|---|
| A colour | `design/tokens.json`: `[light, dark]` for each name. The names are the variables of the Figma file |
| Size, radius, spacing, font of a part of the Shell | `shell/css/`: Ubuntu's own style sheet, split by area, with the colours written as `var(--shell-…)` |
| Order, position or behaviour | `shell/js/`: your code. `enable()` runs when the Shell is ready |
| Something only the Shell's own code can change | `shell/patches.py`: old text, new text |
| Apps such as Files and Settings | `gtk/gtk-4.0.css` and `gtk/gtk-3.0.css`; their colours already follow the tokens |
| Icons | `icons/`, see [`icons/README.md`](icons/README.md) |
| Pictures used by the CSS or the code | `assets/` |
| What is in the top bar, and in which order | `panel` in `project.toml` |
| Wallpaper, font, dock position and size, other settings | `session/defaults.gschema.override` |
| Font files | `fonts/`, with their licence |
| Login screen | nothing to write: it uses the dark style sheet. The package leaves it off: see [`docs/install.md`](docs/install.md) |

`design/ubuntu.json` holds the original colours. Do not edit it: the build compares the two files to know what you changed.

## Tools

| Command | What it does |
|---|---|
| `python3 tools/build.py` | Builds everything in `build/`. Stops with a clear message when a patch no longer fits the installed Shell |
| `python3 tools/preview.py` | Your desktop in a window, with its own home folder. `--stock` shows Ubuntu |
| `python3 tools/shoot.py [names]` | Pictures of the surfaces, light and dark, in `shots/`. `--list` prints the names, `--part` cuts out the menu or dialog, `--size 1440x900` is another screen, `--stock` shows Ubuntu, in `shots/stock/`. Reports texts that cannot be read |
| `python3 tools/adapt.py [cases]` | The main surfaces on small, wide, tall, scaled and double screens, with large text, mirrored, in high contrast, with other settings and without battery or Wi-Fi. Lists what is off the screen, cut, unreadable, or works while the screen is locked; pictures in `shots/adapt/`. `--list` prints the cases, `--stock` tries Ubuntu |
| `python3 tools/compare.py drawing.png real.png out.png` | Drawing, result and difference side by side |
| `python3 tools/sheet.py shots/*-light.png` | Many pictures in one, to look at them at once |
| `python3 -m pytest` | Checks the build, the session, the package, opens every surface looking for errors, and repeats the main ones in the cases of `adapt.py` |
| `python3 tools/package.py` | Makes the `.deb` in `dist/`, without administrator rights |

## How the tests see the interface

`tools/desktop.py` starts the real GNOME Shell without a screen, inside a sandbox (bubblewrap) with an empty home folder, its own message buses and invented hardware: a battery, Wi-Fi, Bluetooth, sound devices. Your session, your settings, your sound and your files stay out of it, so the tests can run while you work.

```python
import sys
sys.path.insert(0, 'tools')                      # run it from the project's folder

from desktop import Desktop
from surfaces import Surfaces
import build

with Desktop(design=build.build('/tmp/my-build')) as desktop:
    Surfaces(desktop).open('quick-settings')     # any name from tools/surfaces.py
    desktop.shot('/tmp/menu.png')                # a picture
    desktop.click(1800, 16)                      # mouse and keyboard
    desktop.js('return Main.panel.height')       # JavaScript inside the Shell
    print(desktop.tree('.quick-settings'))       # position, text, colours and state of every element
```

Each test Shell takes about 600 MB of memory, so they run one at a time and wait until 2 GB are free (`GSB_MEMORY=1500` lowers that).

## After an Ubuntu update

The package builds the desktop from the Shell installed on each computer, at installation and again whenever apt updates the Shell. If a required patch no longer fits, or the session closes by itself twice in a row, the user gets Ubuntu's Shell and a notification that says why. Installing, going back and removing are described in [`docs/install.md`](docs/install.md), which you can hand to whoever uses your desktop.

## Licence

`shell/css/` comes from [Yaru](https://github.com/ubuntu/yaru), GPL-3.0-or-later, so what you build on it has the same licence. Keep the `LICENSE` file and say where the style sheet comes from.
