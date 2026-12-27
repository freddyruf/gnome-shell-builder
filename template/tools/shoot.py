"""Takes a picture of every surface of your desktop, light and dark, without opening a window.

    python3 tools/shoot.py                       everything, in shots/
    python3 tools/shoot.py quick-settings lock   only these (the names are in tools/surfaces.py; --list prints them)
    python3 tools/shoot.py --stock desktop       the same surface on Ubuntu as it ships, to compare
    python3 tools/shoot.py --part power-off      only the menu or dialog, without the rest of the screen"""
import argparse
import sys
import tempfile
from pathlib import Path

from PIL import Image

import build
import theme
from desktop import Desktop
from surfaces import SURFACES, Surfaces

# Written by Ubuntu's own Shell too, with nothing of ours involved.
STOCK_NOISE = ('Argument file2 may not be null',)


def shoot(surfaces, name, out, part=False, schemes=('light', 'dark'), look=None):
    """Opens one surface, saves <name>-light.png and <name>-dark.png, closes it. Returns the errors the Shell wrote meanwhile.
    `look` is called while the surface is open."""
    seen, files = len(surfaces.desktop.errors()), []
    for scheme in schemes:
        surfaces.scheme(scheme == 'dark')
        actor = surfaces.open(name)
        file = surfaces.desktop.shot(Path(out) / f'{name}-{scheme}.png')
        if part and (box := surfaces.box(actor)):
            with Image.open(file) as whole:
                whole.crop([round(v) for v in (box[0], box[1], box[0] + box[2], box[1] + box[3])]).save(file)
        files.append(file)
        if look:
            look()
        surfaces.reset()
    return files, [e for e in surfaces.desktop.errors()[seen:] if not any(n in e for n in STOCK_NOISE)]


if __name__ == '__main__':
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument('names', nargs='*')
    options.add_argument('--out', help='folder, normally shots/, and shots/stock/ for Ubuntu as it ships')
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
        with Desktop(design=design) as desktop:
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
