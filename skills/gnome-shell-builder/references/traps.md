# Traps

What cost time before, so that it does not cost you any.

- [The Shell's CSS](#the-shells-css)
- [Nothing happens](#nothing-happens)
- [The Shell does not start](#the-shell-does-not-start)
- [JavaScript](#javascript)
- [Pictures that lie](#pictures-that-lie)
- [What must keep working](#what-must-keep-working)

## The Shell's CSS

St, the toolkit of the Shell, reads a small part of CSS. What it does not know it skips without a word.

| Not there | Instead |
|---|---|
| Variables, `calc()`, `light-dark()` | The build resolves `var(--shell-…)` and `light-dark(a, b)` before the Shell reads the file. `calc()` does not exist: write the result |
| `display`, `position`, `flex`, `gap`, `grid` | Layout is JavaScript. `spacing` works on boxes, `spacing-rows` and `spacing-columns` on grids |
| `width: 100%`, `auto` | `width`, `min-width`, `max-width` in px or em. To fill, set `x_expand` in JavaScript |
| `opacity`, `transform`, `filter`, `backdrop-filter` | Alpha in the colour; `opacity`, `scale_x`, `translation_y` on the actor; blur with `Shell.BlurEffect` |
| `::before`, `::after`, `:nth-child`, `:not()` | A real child; a style class; the opposite rule |
| `text-transform`, `line-height` | Change the text; `spacing` or padding |
| Several backgrounds or several shadows | One of each: nest two actors |
| `transition` for any property | `transition-duration` fades between states; everything else is `actor.ease({…})` |

`outline`, `letter-spacing`, `text-shadow`, `font-feature-settings` and `border-image` work as in a browser. What St adds: `st-mix(a, b, 20%)`, `st-lighten()`, `st-darken()`, `st-transparentize()`, `-st-accent-color`, `icon-size`, `icon-shadow`, `-st-icon-style: symbolic`, `-st-natural-width`, `-st-hfade-offset` (a scrolled list that fades), `-arrow-rise`, `-barlevel-*`, `-slider-*`.

`em` follows the font size of the element, which follows the user's text size. `px` follows the scale of the screen. Heights that contain text belong in `em`, or large text is cut. On Ubuntu the size of a monitor in JavaScript already takes the scale into account: a 4K screen at 200 % is 1920 × 1080 there.

A selector with two classes beats one with one class, also inside a list: after Ubuntu's `.message-view .message, .message { … }` your `.message { … }` loses in the message view. Repeat the whole list.

A border on one side of a rounded box comes out wrong. Use an inner shadow: `box-shadow: inset 5px 0 0 0 var(--shell-accent)`.

Borders are drawn inside the size and `border-radius` cuts the background but not the children: a child in the corner needs a radius of its own, or `clip_to_allocation`.

### A design that is light everywhere

In Ubuntu the bar, the overview, the tooltips, the volume display and the lock screen are dark in both styles, and their sheets say so in three ways. Look for all three, or white text stays on white paper:

1. tokens: `shell/on-dark`, `shell/dark-*`, `shell/panel*`, `shell/osd`, `shell/overview`, `shell/search-card`, `shell/tooltip`, `shell/window-button*`, `shell/keyboard-*`;
2. colours without a name: `grep -nE '#[0-9a-f]{3,8}|rgba?\(' shell/css/*.css`;
3. formulas made for a dark ground, such as `st-lighten(var(--shell-osd), 7%)`: on a light one use `st-darken`.

The lock screen always reads the dark sheet: give the dark values of these tokens the light colours too. `shoot.py` reports the texts that cannot be read.

## Nothing happens

In this order:

1. A later sheet wins. `17-ubuntu.css` comes last and repeats many rules. `grep -n` the class in all the sheets.
2. A more precise selector wins: `#panel .panel-button.clock-display .clock` beats `.clock`. Copy the selector that is already there.
3. The property does not exist in St: see above.
4. JavaScript sets it: `icon_size`, `style`, `set_size()` in the code beat the CSS.
5. The part is drawn by someone else: see [what is not in the Shell](shell-map.md#what-is-not-in-the-shell).
6. You are looking at an old picture. `shoot.py` builds each time; a `Desktop` that is open keeps the build it started with.

Ask the desktop what it really uses:

```python
print(desktop.js("const n = find('.quick-toggle').get_theme_node(); return [n.get_border_radius(St.Corner.TOPLEFT), n.get_background_color().to_string(), n.get_padding(St.Side.LEFT)]"))
```

## The Shell does not start

`Desktop` prints the end of its log. A wrong import path, a name that is not exported or a syntax error in any file under `shell/js` stops the whole Shell, because `main.js` imports it. In the real session the person gets Ubuntu's desktop after two failed starts, but do not count on that: a package that does not start must not leave your hands.

Imports are relative to `ui/design/`: `'../main.js'` for `ui/main.js`, `'../../misc/util.js'` for `misc/util.js`, `'./part.js'` for your own files. Library versions must not be repeated: `gi://St`, not `gi://St?version=…`.

`Not built: … has 0 times` means that a patch in `shell/patches.py` does not match the installed Shell. Read the current code with `build.stock(…)` and write the patch again; do not delete it to make the build pass.

## JavaScript

- `enable()` runs once, after `overview.init()` and before the first frame. The panel exists, its extensions do not: Ubuntu's dock and the tray icons arrive later. For those wait for `Main.layoutManager` `startup-complete`.
- An error inside `enable()` stops the rest of it. Put independent changes in separate files and call them one by one.
- A handler that returns `true` stops the ones after it, and `() => (a.visible = b)` returns what it assigns. On signals of the Shell, such as `updated` of `Main.sessionMode`, write braces: `() => { a.visible = b; }`.
- Some files of `ui/` import each other, and the Shell stops at the start with `Source before initialization`. Do not import `ui/messageList.js` for its classes: recognise a message by what it has. For the dock's parts import `'../dash.js'` first.
- Disconnect or use `connectObject(…, this)` for signals of objects that outlive yours: menus are rebuilt many times, and handlers that stay slow the Shell down over days.
- `destroy()` on a part of the Shell breaks the code that updates it. Hide it, and hide it again on `notify::visible`.
- Never run slow or blocking code: the Shell draws the whole screen in the same thread. Files and processes only with the `_async` functions.
- Text that comes from outside (window titles, notifications, network names) goes in `text`, never in markup.
- Animations: `actor.ease({opacity: 0, duration: 200, mode: Clutter.AnimationMode.EASE_OUT_QUAD})`. It respects "reduce motion"; timers of your own do not.
- Every clickable part is an `St.Button` with `can_focus: true` and an `accessible_name`. An `St.Bin` with a click handler does not exist for the keyboard and for screen readers.

## Pictures that lie

- The test desktop shows a laptop: battery, Wi-Fi, two apps in the background. A computer without them shows fewer parts, so do not count on a fixed height.
- Names, networks and notifications are invented and always the same. The clock is the real one, and the dock, the app grid and the search show the apps of this computer: differences there are not yours.
- The picture is 1920 × 1080 at 100 %, with the default settings. `tools/adapt.py` shows the other screens and settings: see [`adapt.md`](adapt.md).
- A black picture of the lock screen means that it was taken during the fade: wait, then take it again.

## What must keep working

A drawing shows how things look, not what people rely on. Whatever the change, check that these are still there:

- a way to power off, log out and lock with the mouse;
- the network and sound menus;
- focus that you can see when moving with Tab and arrows;
- text that is readable in light, dark and high contrast (high contrast stays Ubuntu's);
- what the person chooses in Settings: accent, text size, side of the dock, clock, language;
- notifications and dialogs that ask for a password, above everything else;
- windows that do not end up under the dock or the bar.
