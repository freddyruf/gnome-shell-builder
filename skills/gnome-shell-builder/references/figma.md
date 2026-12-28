# Reading the drawing

- [The file](#the-file) · [What the script answers](#what-the-script-answers) · [When the file remembers nothing](#when-the-file-remembers-nothing)
- [Screens and surfaces](#screens-and-surfaces) · [Pictures and icons](#pictures-and-icons)

## The file

| Pages | What is there |
|---|---|
| Foundations | The variables (colours in light and dark, radii), text styles, shadows |
| Icons | `icon/<name>`, with the name the system uses: `icon/audio-volume-high-symbolic` |
| Components · Shell / Apps / Classic apps | Component sets. Variants are kinds and states. The description says what the part is and its CSS selector |
| Shell · Desktop and overview … Shell · Lock and login | The Shell: one frame of 1920 × 1080 for each surface |
| One page for each panel of Settings and for each app | Main window, menus, dialogs. Classic apps are the ones still made with GTK 3 |

`fileKey` is the part of the link after `/design/`. `node-id=12-34` in a link is the layer `12:34`.

## What the script answers

`{what: 'tokens'}` gives `changed`, already in the form of `design/tokens.json`:

```json
{"changed": {"shell/menu": ["#1d1d1bff", "#1d1d1bff"], "radius/15": 6}, "new": {"shell/wood": ["#a4553aff", "#a4553aff"]}, "removed": []}
```

- Names with a slash and two values are tokens: copy them. A new name also becomes a CSS variable. The build wants lowercase `#rrggbbaa`, which is what the script writes.
- `radius/15` has one value. Style sheets hold radii as numbers: replace them in the parts that use that radius, which are the components bound to it.
- `text style: …` and `shadow: …` map to `font-size`, `font-weight` and `box-shadow` of the parts that use them. A new font family for all of them is one line, `font-name`, plus the files in `fonts/`.

`{what: 'pages'}` reads for about 40 seconds, then stops and says where: `"not read yet": "ask again with from: 'Files'"`. Repeat with `{what: 'pages', from: 'Files'}` until the line is gone.

`{what: 'changes'}` gives for each component the layers that differ: `"radius": "999 → 12"`, `"padding": "12 → 8 16"`, `{"new": {…}}` for a layer that was not there, `"removed"`, `"changed place"` for one that passed in front of another. For a screen it lists the changed layers as they look now, and `"layers before and now": "41 → 43"`: the old values are in the component, or in the stock picture (`shoot.py --stock`). How the words translate:

| In the answer | In St's CSS |
|---|---|
| `padding 12 16`, `gap 8` | `padding: 12px 16px`, `spacing: 8px` |
| `radius 999` | `border-radius: 999px` |
| `background shell/menu` | `background-color: var(--shell-menu)` |
| `border 1 shell/menu-border` | `border: 1px solid var(--shell-menu-border)`. Figma draws it inside, and so does the Shell |
| `effect drop-shadow 0 2 8 1 #0000004d` | `box-shadow: 0 2px 8px 1px rgba(0, 0, 0, 0.3)` |
| `width fill` | `x_expand: true` in JavaScript, not CSS |
| `font Ubuntu Sans Bold 15` | `font-weight: bold; font-size: 11pt` (points = pixels × 0.75, rounded) |
| `at 0 1048` on a screen | a place on a screen of 1920 × 1080: turn it into a distance from an edge or the centre, see [`adapt.md`](adapt.md) |
| `shape 1x9k2f` on page Icons | the icon was redrawn: export it |
| `background picture 9f31c02a` | another picture: export it. On the component `Wallpaper` it is the wallpaper |

| `background derived/e4e4e4-d34615` | a colour that Ubuntu computes from others, named after its light and dark value: it has no token, the state of the part gives it. When it is new in the drawing, write the two colours as `light-dark(#e4e4e4, #d34615)` |

A component with many variants reports the same change many times. Read it as one: the rule goes on the class, and the states only get what is different in them.

When the accent changed, some screens may still show parts in the old one, such as the divider of a split button: they are such mixtures, and Figma does not mix them again. Follow the new accent.

If the answer is cut, ask for one component at a time with `{what: 'node', id: '…'}`.

## When the file remembers nothing

The original values travel with the file when it is duplicated (File → Duplicate). They do not when someone pastes frames in an empty file. Then:

1. `{what: 'tokens'}` still gives all the values: compare them with `design/ubuntu.json`.
2. Take the stock picture (`python3 tools/shoot.py --stock quick-settings`, in `shots/stock/`) and compare it with the drawing: the red areas are the changes.
3. Read the changed layers with `{what: 'node'}`.

## Screens and surfaces

`python3 tools/shoot.py --list` prints each surface with its title and page, and the title is the name of the frame in Figma. The drawing of a menu includes the whole screen, so it can be compared as it is.

People often change one screen as an example and leave the others: the dock is at the bottom in `Desktop` and still on the left in `Quick settings`. The edited screen shows what is wanted, everywhere. Say so in `design/CHANGES.md`, and expect the untouched drawings to differ there when you compare. Ask only when two edited screens disagree.

The three login screens belong to the drawing too. The build puts their look in a file that stays off until the person turns it on (`docs/install.md`, "Login screen"), so tell them.

A frame called after a size, such as `Desktop · 1366 × 768`, is the same surface on another screen: see [`adapt.md`](adapt.md#when-the-drawing-shows-another-size).

Frames are light or dark by the mode of their variables. To see the other style of a screen without touching the file, compare with the tokens: positions do not change between the two.

## Pictures and icons

- **Icons.** Export the component of page Icons as SVG (`download_assets`), take out the first `<rect>` when it has the colour of the page (Figma adds the canvas behind the icon, and the Shell would show a full square), save it with the system's name in `icons/symbolic/` (one colour) or `icons/apps/`, `icons/places/`, `icons/mimetypes/`, `icons/devices/`. A symbolic icon must be made of filled shapes in one colour: the Shell recolours fills and drops strokes. In Figma, `Outline stroke` does that; if you cannot ask, convert the stroke yourself.
- **App logos** of other makers stay as they are, unless the person drew them on purpose.
- **Textures and photos.** Export at 2×, as PNG or JPEG, in `assets/`. Ask where a photo comes from when the package will be shared: the package carries it to other people.
- **Wallpaper.** The two pictures of the component `Wallpaper`, in `assets/`, then the lines that are ready in `session/defaults.gschema.override`.
- **Fonts.** Figma does not give the files. Ask for them, or take a free one from its author after asking; keep the licence next to them in `fonts/`.
