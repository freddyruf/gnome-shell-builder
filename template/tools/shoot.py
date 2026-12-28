"""Takes a picture of every surface of your desktop, light and dark, without opening a window.

    python3 tools/shoot.py                       everything, in shots/
    python3 tools/shoot.py quick-settings lock   only these (the names are in tools/surfaces.py; --list prints them)
    python3 tools/shoot.py --stock desktop       the same surface on Ubuntu as it ships, to compare
    python3 tools/shoot.py --part power-off      only the menu or dialog, without the rest of the screen
    python3 tools/shoot.py --size 1440x900 lock  on a screen as large as the drawing"""
import argparse
import math
import sys
import tempfile
from pathlib import Path

from PIL import Image

import build
import theme
from desktop import Desktop
from surfaces import SURFACES, Surfaces

# Written by Ubuntu's own Shell too, with nothing of ours involved.
STOCK_NOISE = ('Argument file2 may not be null', 'SnapFinderSearchProvider')
STOCK_PALE = {('candidates', '1')}  # Ubuntu's own: a grey number on the accent colour


# The texts on the screen that nothing covers, with their places. A list that scrolls fades out at its ends: what is there does not count.
TEXTS = '''const found = [];
const fades = (actor, y, height) => {
    for (let p = actor.get_parent(); p; p = p.get_parent()) {
        const fade = p instanceof St.ScrollView && p.get_effect('fade');
        if (!fade) continue;
        const {origin, size} = p.get_transformed_extents(), {value, upper, page_size} = p.vadjustment;
        if (value > 0 && y < origin.y + fade.fade_margins.top || value + page_size < upper && y + height > origin.y + size.height - fade.fade_margins.bottom) return true;
    }
    return false;
};
const look = actor => {
    if (!actor.mapped || !actor.opacity || actor === global.window_group) return;
    if (actor instanceof Clutter.Text && actor.text.trim() && actor.width >= 1) {
        const {origin: {x, y}, size: {width, height}} = actor.get_transformed_extents();
        if (global.stage.get_actor_at_pos(Clutter.PickMode.ALL, x + width / 2, y + height / 2) === actor && !fades(actor, y, height)) found.push([actor.text, x, y, width, height]);
    }
    actor.get_children().forEach(look);
};
look(Main.layoutManager.uiGroup); return found'''


def texts(desktop, file):
    """(readable, unreadable) texts of the surface that is open, judged on its picture."""
    answer = [], []
    with Image.open(file) as picture:
        grey = picture.convert('L')
    scale = grey.width / desktop.js('return global.stage.width')  # at 200 % the picture has twice the Shell's pixels
    for text, *place in desktop.js(TEXTS):
        x, y, width, height = (v * scale for v in place)
        box = max(0, int(x)), max(0, int(y)), min(grey.width, math.ceil(x + width)), min(grey.height, math.ceil(y + height))
        if box[0] < box[2] and box[1] < box[3]:
            dark, light = grey.crop(box).getextrema()
            answer[light - dark < 40].append(text)
    return answer


def shoot(surfaces, name, out, part=False, schemes=('light', 'dark'), look=None):
    """Opens one surface, saves <name>-light.png and <name>-dark.png, closes it. Returns the errors the Shell wrote meanwhile.
    `look` is called while the surface is open."""
    seen, files, pale = len(surfaces.desktop.errors()), [], []
    for scheme in schemes:
        surfaces.scheme(scheme == 'dark')
        actor = surfaces.open(name)
        for _ in range(2):  # something may still move between the picture and the reading: what cannot be read stays so in a second picture
            file = surfaces.desktop.shot(Path(out) / f'{name}-{scheme}.png')
            if not (bad := [text for text in texts(surfaces.desktop, file)[1] if (name, text) not in STOCK_PALE]):
                break
            surfaces.desktop.js('await sleep(500)')
        pale += [f'cannot be read ({scheme}): {text}' for text in bad]
        if part and (box := surfaces.box(actor)):
            with Image.open(file) as whole:
                whole.crop([round(v) for v in (box[0], box[1], box[0] + box[2], box[1] + box[3])]).save(file)
        files.append(file)
        if look:
            look()
        surfaces.reset()
    return files, pale + [e for e in surfaces.desktop.errors()[seen:] if not any(n in e for n in STOCK_NOISE)]


if __name__ == '__main__':
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument('names', nargs='*')
    options.add_argument('--out', help='folder, normally shots/, and shots/stock/ for Ubuntu as it ships')
    options.add_argument('--size', default='1920x1080')
    for flag in ('stock', 'part', 'list'):
        options.add_argument(f'--{flag}', action='store_true')
    given = options.parse_args()
    if given.list:
        print(*(f'{name:22}{title} · {group}' for name, (title, group, _, _) in SURFACES.items()), sep='\n')
        sys.exit()
    if unknown := set(given.names) - set(SURFACES):
        sys.exit(f'Unknown: {", ".join(unknown)}. See --list')
    out = Path(given.out or build.ROOT / 'shots' / ('stock' if given.stock else ''))
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='gsb-') as folder:
        try:
            design = None if given.stock else build.build(Path(folder) / 'design')
        except build.Changed as problem:
            sys.exit(f'Not built: {problem}')
        print(*([] if given.stock else theme.without_effect()), sep='\n', file=sys.stderr, flush=True)
        with Desktop(design=design, size=given.size) as desktop:
            surfaces, failed = Surfaces(desktop), 0
            for name in given.names or SURFACES:
                try:
                    files, errors = shoot(surfaces, name, out, given.part)
                    print(*files, *errors, sep='\n', flush=True)
                    failed += bool(errors)
                except Exception as problem:  # noqa: BLE001  the others are still worth seeing
                    print(f'{name}: {problem}', file=sys.stderr, flush=True)
                    failed += 1
    sys.exit(bool(failed))
