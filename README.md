<div align="center">

<img src="images/logo.svg" width="96" alt="GNOME Shell Builder logo: nine squares, the middle one red and slightly tilted">

# GNOME Shell Builder

**Draw or describe your desktop. Get back one you can install.**

![Ubuntu 26.04](https://img.shields.io/badge/Ubuntu-26.04-e95420) ![GNOME Shell 50](https://img.shields.io/badge/GNOME_Shell-50-4a86cf) ![Licence GPL-3.0-or-later](https://img.shields.io/badge/licence-GPL--3.0--or--later-1d1d1b)

[Figma template](https://www.figma.com/design/VMaZqrMGUSRbVwFIKhNO9Y) · [Code template](template) · [Skill for AI agents](skills/gnome-shell-builder/SKILL.md) · [An example](https://github.com/freddyruf/The-Frentani-GNOME)

</div>

![The Frentani GNOME: orange desktop, wooden top bar, a control centre with small levers and a dock with drawn icons](images/frentani-desktop.jpg)

<p align="center">
  <img src="images/frentani-control-centre.jpg" width="30%" alt="Its control centre: tiles with levers">
  <img src="images/frentani-audio.jpg" width="30%" alt="Its sound panel: outputs and inputs joined by cables">
  <img src="images/frentani-menu.jpg" width="30%" alt="Its desktop menu and icons">
</p>

<p align="center"><sub>How far a redesign can go: <a href="https://github.com/freddyruf/The-Frentani-GNOME">The Frentani GNOME</a>, the desktop this project comes from. It was built by hand, before these tools.</sub></p>

Changing the look of GNOME usually means reading the Shell's source, guessing which of its style rules draws the thing in front of you, and logging out to see if you were right. Here you show an AI coding agent the desktop you want (pictures, a PDF, an SVG, a description, or the Figma drawing of the whole desktop that comes with this project) together with a project that already builds, tests and packages a session.

## Three parts

| | What it is | What you do with it |
|---|---|---|
| **1. Figma template** (optional) | Ubuntu 26.04 redrawn: the Shell, every page of Settings and 33 apps | Duplicate it and change what you want |
| **2. Code template** | A project that builds a second desktop session, identical to Ubuntu until you edit it | Copy the folder; it holds your desktop |
| **3. Skill** | Instructions and scripts for an AI coding agent | Give it your design and the project: it builds the design and makes the `.deb` |

The three use the same names. The colour `shell/menu` in Figma is `shell/menu` in `design/tokens.json` and `var(--shell-menu)` in the style sheets, so a change in the drawing leads to one place in the code.

## Quick start

You need Ubuntu 26.04 with GNOME Shell 50 and an AI coding agent that can run commands and look at pictures.

Your design can be anything: screenshots or mockups (jpg, png, pdf, svg), a sketch, or a few sentences. The agent reproduces a finished design as closely as GNOME allows, and proposes what a sketch leaves open. **With your own files or words, skip steps 1 and 3.**

**1. Duplicate the drawing** (Figma road). Open the [Figma template](https://www.figma.com/design/VMaZqrMGUSRbVwFIKhNO9Y), then *Duplicate to your drafts* from the menu next to the file name. Change the variables in `Foundations` first: one edit there recolours every screen.

**2. Copy the project.**

```bash
git clone https://github.com/freddyruf/gnome-shell-builder
cp -r gnome-shell-builder/template my-desktop
sudo apt install git python3-pil python3-pytest bubblewrap mutter-dev-bin libgio-2.0-dev-bin dconf-cli
```

`python3 tools/preview.py`, run inside `my-desktop`, opens the desktop in a window.

**3. Connect Figma to your agent.** Figma has a connector for agents (an "MCP server") at `https://mcp.figma.com/mcp`: add it to your agent and sign in. [Figma's guide](https://developers.figma.com/docs/figma-mcp-server/) says which agents it accepts and how to add it to each.

**4. Give your agent the skill.** It is a folder, [`skills/gnome-shell-builder`](skills/gnome-shell-builder), with a text file of instructions, `SKILL.md`, that most agents can use. Put it where your agent looks for skills, or simply ask, with the agent opened in `my-desktop`:

> Read ../gnome-shell-builder/skills/gnome-shell-builder/SKILL.md and follow it. Build the desktop in ~/my-mockups/*.pdf and make the package.

or `… the desktop I drew in https://www.figma.com/design/…`.

<details>
<summary>With Claude Code</summary>

In a terminal:

```bash
claude mcp add --scope user --transport http figma https://mcp.figma.com/mcp
```

Then in Claude Code, opened in `my-desktop`:

```text
/plugin marketplace add freddyruf/gnome-shell-builder
/plugin install gnome-shell-builder@frentani
/mcp
```

Sign in to Figma from `/mcp`, then ask:

> Build the desktop I drew in https://www.figma.com/design/… and make the package.

</details>

The package adds an entry to the login screen. Ubuntu's own session stays where it was, and [`install.md`](template/docs/install.md) explains how to go back or remove yours.

## The drawing

![A board with eighteen screens of the Figma template: desktop, calendar, app grid, login, Files, Settings, Calendar, Clocks, Disks, on-screen keyboard and others](images/template.png)

| | |
|---|---|
| Screens | 462, plus 64 dark versions |
| Shell | 74 surfaces: desktop, overview, app grid, quick settings and their menus, calendar, notifications, volume display, dialogs, screenshots, on-screen keyboard, lock and login |
| Settings | 132 screens on 25 pages |
| Apps | 256 screens of 33 apps, among them Files, Text Editor, Terminal, Resources, Disks, Calendar and Software Updater |
| Components | 110, with 535 variants: a button edited once changes everywhere |
| Icons | 421 |
| Colours | 169 variables, light and dark |

The screens were read from the running programs, widget by widget, and then compared with their screenshots. 468 pictures were compared, some of them of the same screen in the dark style. In 449 of them at most 2 % of the area looks different (the median is 0.4 %). Both pictures are slightly blurred before the comparison, because Figma and Ubuntu never put a letter on exactly the same pixels.

![The Files window: Figma on the left, Ubuntu in the middle, the pixels that differ in red on the right](images/comparison.png)

<p align="center"><sub>Figma, Ubuntu, and what differs in red.</sub></p>

[`figma/`](figma) has the tools that made it and the list of what is missing or approximate.

## The project

```text
my-desktop/
├── project.toml          name, id, what is in the top bar
├── design/tokens.json    colours, with the names used in Figma
├── shell/css, js         the look and the behaviour of the Shell
├── gtk/                  the look of the apps
├── icons, fonts, assets
├── session/              wallpaper, dock, fonts and other settings
├── tests/
└── tools/                build, preview, screenshots, comparison, package
```

The tests run the real GNOME Shell where nobody sees it: no window, an empty home folder, invented Wi-Fi, battery and speakers. They move the mouse, open 74 surfaces in light and dark and take a picture of each, while you keep working in your own session.

```bash
python3 tools/shoot.py quick-settings    # two pictures in shots/
python3 tools/adapt.py                   # other screens, large text, right to left, other settings
python3 -m pytest                        # everything, 15 to 20 minutes
python3 tools/package.py                 # the .deb, without administrator rights
```

If an Ubuntu update breaks one of your changes to the Shell's code, the session starts with Ubuntu's look and says why in a notification.

## The skill

It is written to spend few tokens: from the Figma template it reads only what differs from the original, instead of looking at 462 screens, installs tested code with one command instead of having the agent read and retype it, and checks many pictures as one. It writes the list of changes in `design/CHANGES.md`, picks the simplest place for each one, builds, and compares the photographs with the drawing. A part drawn from scratch, such as a new control centre or dock, is built on top of the Shell's own controls, so that Wi-Fi, sound and passwords go on working. What GNOME cannot do is reported as not possible.

The drawing is one screen of 1920 × 1080, and the desktop is for any computer. The skill turns measures into rules ("at the bottom, as wide as the screen") and tries the result in ten cases: small, wide, tall, 4K and double screens, large text, Arabic and Hebrew direction, high contrast, other choices in Settings, a computer without battery and Wi-Fi.

It does not install the package, and it leaves your running session alone.

## Status

This is version 0.1.

- Three independent trials with Claude Sonnet, one for each way to start, all three up to a package:
  - a Figma file with nine changes: all built, except a change inside Files that GNOME does not allow;
  - an SVG, a JPG, a PDF and a PNG of a desktop with another bar, dock, control centre, calendar and volume display: built, with 1 to 4 % of the pixels different from the drawings, partly because the drawings had other apps and dates;
  - ten sentences, "like an old paper notebook": built. The agent chose what the sentences did not say, so expect to correct it.
- Each trial took about an hour and read a few hundred thousand tokens. Most of the hour is the test desktop opening every screen.
- Smaller models do less well: Claude Haiku, with an earlier version, got the colours right and missed other changes.
- Agents other than Claude have not been tried. Nothing in the skill is specific to Claude. If you use another one, [tell me how it went](https://github.com/freddyruf/gnome-shell-builder/issues).
- The contents of the package and the scripts that start the session are checked by the tests. **A real installation followed by a real login has not been tried.** Keep Ubuntu's session: it is the way back.
- Only Ubuntu 26.04 with GNOME Shell 50 is supported.
- Figma limits how often an agent can read a file, and on free accounts the limit was 20 calls a month in December 2026. Check [the current numbers](https://developers.figma.com/docs/figma-mcp-server/rate-limits-access/) before you start.
- The layout inside an app belongs to the app. You can change its colours, corners, spacing and icons, not where its buttons are.

## An example

[The Frentani GNOME](https://github.com/freddyruf/The-Frentani-GNOME), in the pictures above, came first: a desktop with its own panels, dock and apps, drawn in Figma and then built. The test tools and most of the traps listed in the skill come from that work.

## Contributing

Corrections to the drawing, support for a new GNOME version and reports of a build that went wrong are all useful: see [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

[GPL-3.0-or-later](LICENSE), because the style sheets come from Ubuntu's Yaru theme. Icons, wallpaper and fonts in the drawing have their own licences, listed in [CREDITS.md](CREDITS.md).

This is an independent project. It is not affiliated with or endorsed by Canonical, the GNOME Foundation, Mozilla, Figma or Anthropic.
