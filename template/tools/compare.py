"""How close is the real thing to the drawing: python3 tools/compare.py drawing.png real.png [out.png]

Prints how many pixels differ clearly and where, and saves drawing, real and difference side by side."""
import sys
from pathlib import Path

from PIL import Image, ImageChops


def enlarged(image, size, empty):
    sheet = Image.new('RGB', size, empty)
    sheet.paste(image)
    return sheet


def compare(drawing, real, out=None):
    a, b = (Image.open(f).convert('RGB') for f in (drawing, real))
    if a.size != b.size:
        print(f'sizes differ: {a.width}x{a.height} drawn, {b.width}x{b.height} real', end='')
        if abs(a.width * b.height / a.height / b.width - 1) < .01:
            print(f', drawing shown at {b.width / a.width:.2f}×')
            a = a.resize(b.size, Image.Resampling.LANCZOS)
        else:  # nothing is cut away: what only one of the two has counts as different
            print(f'. For a whole screen take the picture again with shoot.py --size {a.width}x{a.height}')
            size = max(a.width, b.width), max(a.height, b.height)
            a, b = enlarged(a, size, 'black'), enlarged(b, size, 'white')
    marks = ImageChops.difference(a, b).convert('L').point(lambda v: 255 if v > 24 else 0)
    share = marks.histogram()[255] / (b.width * b.height)
    print(f'{share:.2%} of the pixels differ' + (f', between {marks.getbbox()[:2]} and {marks.getbbox()[2:]}' if share else ''))
    if out:
        sheet = Image.new('RGB', (b.width * 3 + 40, b.height), '#888')
        for i, image in enumerate((a, b, Image.composite(Image.new('RGB', b.size, '#ff2060'), Image.blend(b, Image.new('RGB', b.size, 'white'), .7), marks))):
            sheet.paste(image, (i * (b.width + 20), 0))
        sheet.save(out)
        print(out)
    return share


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    compare(*map(Path, sys.argv[1:3]), sys.argv[3] if len(sys.argv) > 3 else None)
