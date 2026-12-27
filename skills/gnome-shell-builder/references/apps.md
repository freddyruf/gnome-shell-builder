# Apps

The template restyles apps, it does not rebuild them. Buttons, rows and header bars change look everywhere at once; what an app shows, and where, belongs to the app.

## What reaches the apps

| From the drawing | GTK 4 and libadwaita (Files, Settings, Text Editor…) | GTK 3 (Disks, Rhythmbox, Shotwell…) |
|---|---|---|
| Colours of `design/tokens.json` | yes, as variables | yes, the build rewrites Ubuntu's theme |
| Font | `font-name` in `session/defaults.gschema.override` | same |
| Accent colour | `accent-color`, one of nine names; or the `accent/*` tokens for any colour | same |
| Corners, padding, borders, shadows | `gtk/gtk-4.0.css` | `gtk/gtk-3.0.css` |
| Icons | `icons/` | same |
| Window buttons on the left | `button-layout` | same |
| Order or place of parts, text, new pages | no | no |

Snap apps (App Center, Thunderbird) and Flatpaks run closed off: they follow the light or dark style and the accent colour, not the CSS files. Firefox has its own theme. Say this in the report when the drawing changes one of them.

## GTK 4

```css
/* gtk/gtk-4.0.css */
:root {
  --window-radius: 6px;
}
headerbar { min-height: 38px; }
button { border-radius: 4px; }
button.suggested-action { background-color: var(--accent-fill); }
row.activatable:hover { background-color: var(--fill-03-row-hover); }
```

- Tokens are variables with `-` for `/`: `app/window` is `var(--app-window)`. The dark values switch by themselves.
- Selectors are in the descriptions of `Components · Apps`. Names without a dot are GTK's elements: `button`, `entry`, `row`, `popover > contents`, `headerbar`, `switch > slider`.
- This file is loaded with the priority of the user, after the app's own. A broad rule such as `button { … }` also reaches buttons that must stay small or round: add `:not(.circular):not(.flat)` where needed, and look at more than one app.
- Unknown properties and errors are written to the output of the app and otherwise ignored.

## GTK 3

`gtk/gtk-3.0.css` is appended to Ubuntu's theme. GTK 3 has no variables: write a token as `#app-window#` and the build puts the right value in the light and in the dark file. Classic apps are few, so check Disks and Rhythmbox and move on.

## Look at an app in the test desktop

```python
import sys; sys.path.insert(0, 'tools')
import build
from desktop import Desktop

with Desktop(design=build.build('/tmp/my-build'), inspect=True) as desktop:
    app = desktop.app('nautilus', '--new-window')
    app.wait()                               # until its window is there
    app.picture('/tmp/files.png')            # the window alone
    desktop.shot('/tmp/desktop.png')         # the whole screen
```

`inspect=True` compiles a small helper and needs `gcc`. Without it, `desktop.run('nautilus')`, a short wait and `desktop.shot()` are enough for a look.

Use `gnome-text-editor`, `nautilus`, `gnome-control-center`, `gnome-disks`: together they contain nearly every component.
