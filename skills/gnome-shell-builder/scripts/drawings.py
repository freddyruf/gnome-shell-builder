#!/usr/bin/env python3
"""Turns whatever was drawn into PNG files that can be looked at and compared:
    drawings.py FILE… -o design/drawings [--width 1920]      jpg, png, webp, svg, pdf (one picture for each page)
    drawings.py FILE --colour X Y                            the colour at a point, in the pixels of the file"""
import argparse
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from PIL import Image, ImageOps


def convert(file, folder, width=None, name=None):
    """Returns the PNG files made from one file."""
    file, folder = Path(file), Path(folder)
    name = name or file.stem
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f'{name}.png'
    if file.suffix.lower() == '.pdf':
        scale = ['-scale-to-x', str(width), '-scale-to-y', '-1'] if width else ['-r', '96']
        for old in folder.iterdir():  # pages of an earlier, longer version
            if re.fullmatch(re.escape(name) + r'-\d+\.png', old.name):
                old.unlink()
        with tempfile.TemporaryDirectory() as made:
            subprocess.run(['pdftoppm', '-png', *scale, file.resolve(), Path(made) / 'page'], check=True)
            return [Path(shutil.copyfile(page, folder / f'{name}{page.stem[4:]}.png')) for page in sorted(Path(made).iterdir())]
    if file.suffix.lower() == '.svg':
        import gi
        gi.require_version('GdkPixbuf', '2.0')
        from gi.repository import GdkPixbuf
        image = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(file), width, -1, True) if width else GdkPixbuf.Pixbuf.new_from_file(str(file))
        image.savev(str(out), 'png', [], [])
    else:
        image = ImageOps.exif_transpose(Image.open(file)).convert('RGBA')  # phones save the photo lying down and a note that says how to turn it
        if width:
            image = image.resize((width, round(image.height * width / image.width)), Image.Resampling.LANCZOS)
        image.save(out)
    return [out]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('files', nargs='+', type=Path)
    parser.add_argument('-o', '--out', default='design/drawings')
    parser.add_argument('--width', type=int, help='the width of the screen that the picture shows')
    parser.add_argument('--colour', nargs=2, type=int, metavar=('X', 'Y'))
    a = parser.parse_args()
    names = Counter(file.stem for file in a.files)
    for file in a.files:
        if a.colour:
            with tempfile.TemporaryDirectory() as folder:
                print('#%02x%02x%02x' % Image.open(convert(file, folder)[0]).convert('RGB').getpixel(tuple(a.colour)))
        else:  # panel.png and panel.jpg are two pictures
            print(*convert(file, a.out, a.width, file.name.replace('.', '-') if names[file.stem] > 1 else None), sep='\n')
