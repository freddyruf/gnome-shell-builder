# From one drawing to every computer

The drawing shows one screen, 1920 × 1080, with one person's settings, apps and hardware. The package is installed on others: a small laptop, a 4K screen, two screens, large text, no battery. So a measure in the drawing is an example of a rule, and your work is to find the rule.

- [From a measure to a rule](#from-a-measure-to-a-rule) · [What belongs to the person](#what-belongs-to-the-person) · [Several screens](#several-screens)
- [When the drawing shows another size](#when-the-drawing-shows-another-size) · [Nothing of this computer](#nothing-of-this-computer) · [Check it](#check-it)

## From a measure to a rule

| In the drawing | Rule | In the code |
|---|---|---|
| Touches an edge, or is a few pixels from it: `at 0 1014`, 66 high | distance from the nearest edge | `monitor.y + monitor.height - box.height`, a margin in CSS |
| In the middle: `at 710 …`, 500 wide | centred, whatever the width | `x_align: Clutter.ActorAlign.CENTER`, `x_expand: true` |
| As wide as the screen | fills | `monitor.width`, `x_expand: true` |
| A third or a quarter of the screen, on purpose | a share, with a limit so that the content still fits | `Math.min(monitor.width / 4, room)` |
| Height of something with text in it: 40 px, text 11 pt | grows with the text | `em` in CSS: 40 / 14.67 = `2.73em` |
| Icon, padding, border, radius | the same everywhere | `px` in CSS: the Shell scales them |
| A size in JavaScript | the same, times the scale | `× St.ThemeContext.get_for_stage(global.stage).scale_factor` |
| 6 columns, 3 rows | at most this many | as many as fit, then `Math.min` |
| A row of ten apps, a list of four networks | any number, also none and forty | scroll, wrap or smaller icons; hide the title of an empty group |
| A short word on a button | the longest translation, in German about twice as long | `min-width`, never `width`; let it end with … |
| Left and right | start and end: Arabic and Hebrew mirror them | `:ltr` and `:rtl` in CSS, `get_text_direction()` in JavaScript |

Auto layout in Figma already says part of this: `width fill` fills, `hug` follows the content. A frame without auto layout says nothing, so read the distances to the edges.

If two rules explain the same drawing and give different results on another screen (a dock 1200 wide: a fixed width, or as wide as its icons?), choose the one Ubuntu uses for that part and write it in the list. Ask only when it changes what people see most.

Do not write one layout for each resolution. Screens come in more sizes than you can list, and one rule with a limit is shorter. A second layout is right when the first cannot work, such as a side dock on a screen on its side; choose it by the shape, `monitor.width < monitor.height`, and not by a resolution.

## What belongs to the person

These are chosen in Settings. The design may propose a default in `session/defaults.gschema.override`; the code must follow whatever is there, and change when it changes.

| Setting | What it asks of your code |
|---|---|
| Light or dark style | tokens, which have both values. No fixed colours in CSS or JavaScript |
| Accent colour | while `shell/accent` and `accent/*` have Ubuntu's values, the colour chosen in Settings applies: use `var(--shell-accent)` for what is selected. An accent drawn in another colour replaces everybody's choice. Say so. Apps take their accent from Settings: when the drawing changes it in the apps too, offer the nearest of the nine names as `accent-color` default |
| Text size | `em` for heights; no fixed height around a text |
| High contrast | stays Ubuntu's. The build adds the parts that only your design has, with their sizes, in black and white. A part of Ubuntu that you moved or resized may need its new size there too: write it in `shell/high-contrast.css`, without colours. Look at the picture |
| Reduce motion | `actor.ease()` respects it, your own timers do not |
| Dock: side, size of the icons, hiding | rules for `.top`, `.right`, `.bottom` and `.left`; positions from the real size of the dock |
| Clock: weekday, seconds, 12 or 24 hours; battery percentage | the bar has room for the longest text |
| Language, direction of writing | texts of your own through `_()` when the Shell already has the word; nothing that depends on the length of a word |
| Favourite apps, number of workspaces | read them from the Shell, never a list of your own |

Read a setting with `new Gio.Settings({schema_id: '…'})` and connect to `changed::key`. Never set one: the person would find their choice undone at every login.

## Several screens

- Places are relative to a monitor: `monitor.x` and `monitor.y` are not zero on the second screen, and the first one is not always at the left.
- `Main.layoutManager.connect('monitors-changed', place)`: screens are plugged in, turned and scaled while the session is open. The Shell also rebuilds some parts then, such as the volume display.
- `layoutManager.primaryMonitor` is null for a moment when the last screen is unplugged.
- Bar and dock are on the main screen only, unless the person asks for a dock on all of them in Settings.

## When the drawing shows another size

The person can draw a screen again for another size: duplicate the frame, change its width and height, and call it after the size, `Desktop · 1366 × 768` or `Desktop · 1080 × 1920`. The script reports it as `new`. Then you have two examples of the same rule: write the rule that gives both, and compare each with a picture of its size (`tools/adapt.py` makes 1366 × 768 and 1080 × 1920). Suggest this when they ask why something looks different on their laptop.

## Nothing of this computer

The package goes to other people. Leave out what is true only here:

- the apps in the dock and in the grid of the drawing or of your pictures: they are samples;
- names of screens, network cards, disks, users; paths under `/home`;
- a fixed resolution, refresh rate, scale, or "the battery is there";
- a font, an icon theme or a program that happens to be installed here: put it in the project, or add it to `Depends` in `packaging/`.

`tests/test_package.py` stops on paths of this computer. The rest is yours to notice.

## Check it

```bash
python3 tools/adapt.py                      # ten cases, ten minutes or more
python3 tools/adapt.py small large-text     # while you work on one part
```

It opens the ten main surfaces on a small, a wide, a tall, a scaled and a double screen, with large text, mirrored, in high contrast, with other preferences and without battery and radio. It lists buttons and texts off the screen and texts that are cut, and leaves pictures in `shots/adapt/<case>/`. Ubuntu itself passes, so what it lists comes from your changes.

It does not see everything. Look at the pictures for parts that overlap, for a layout that leaves half a wide screen empty, and for colours that disappear in high contrast. Surfaces you changed that are not among the ten need a look too: add their name to `LOOK` in `tools/adapt.py`.
