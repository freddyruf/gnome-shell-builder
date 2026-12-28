"""Many pictures in one, small enough to look at once: python3 tools/sheet.py shots/*-light.png [-o shots/sheet.jpg]

More than twenty become several sheets: in a longer one the texts would be too small to judge."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw


def sheet(files, out, columns=4, width=1600):
    cell = width // columns
    small = []
    for file in files:
        image = Image.open(file).convert('RGB')
        image.thumbnail((cell, cell), Image.Resampling.LANCZOS)
        small.append((Path(file).stem, image))
    rows = [small[i:i + columns] for i in range(0, len(small), columns)]
    total = Image.new('RGB', (width, sum(max(i.height for _, i in row) + 16 for row in rows)), '#888')
    draw, y = ImageDraw.Draw(total), 0
    for row in rows:
        for column, (name, image) in enumerate(row):
            draw.text((column * cell + 4, y + 2), name, fill='black')
            total.paste(image, (column * cell, y + 16))
        y += max(image.height for _, image in row) + 16
    total.save(out, quality=85)
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='+')
    parser.add_argument('-o', '--out', default='shots/sheet.jpg')
    a = parser.parse_args()
    for i in range(0, len(a.files), 20):
        out = Path(a.out)
        print(sheet(a.files[i:i + 20], out.with_stem(f'{out.stem}-{i // 20 + 1}') if len(a.files) > 20 else out))
