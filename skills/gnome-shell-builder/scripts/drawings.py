#!/usr/bin/env python3
"""Turns whatever was drawn into PNG files that can be looked at and compared:
    drawings.py FILE… -o design/drawings [--width 1920]      jpg, png, webp, svg, pdf (one picture for each page)
    drawings.py FILE --colour X Y                            the colour at a point of a picture"""
import argparse
import subprocess
from pathlib import Path

from PIL import Image


def convert(file, folder, width=None):
    """Returns the PNG files made from one file."""
    file, folder = Path(file), Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f'{file.stem}.png'
    if file.suffix.lower() == '.pdf':
        scale = ['-scale-to-x', str(width), '-scale-to-y', '-1'] if width else ['-r', '96']
        subprocess.run(['pdftoppm', '-png', *scale, file.resolve(), folder / file.stem], check=True)
        return sorted(folder.glob(f'{file.stem}-*.png'))
    if file.suffix.lower() == '.svg':
        import gi
        gi.require_version('GdkPixbuf', '2.0')
        from gi.repository import GdkPixbuf
        image = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(file), width, -1, True) if width else GdkPixbuf.Pixbuf.new_from_file(str(file))
        image.savev(str(out), 'png', [], [])
    else:
        image = Image.open(file).convert('RGBA')
        if width:
            image = image.resize((width, round(image.height * width / image.width)), Image.Resampling.LANCZOS)
        image.save(out)
    return [out]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('files', nargs='+')
    parser.add_argument('-o', '--out', default='design/drawings')
    parser.add_argument('--width', type=int, help='the width of the screen that the picture shows')
    parser.add_argument('--colour', nargs=2, type=int, metavar=('X', 'Y'))
    a = parser.parse_args()
    for file in a.files:
        if a.colour:
            print('#%02x%02x%02x' % Image.open(file).convert('RGB').getpixel(tuple(a.colour)))
        else:
            print(*convert(file, a.out, a.width), sep='\n')
