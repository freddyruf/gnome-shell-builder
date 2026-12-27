"""Compares a page of the template with the real screenshots, screen by screen.
Usage: check.py page.png screens-folder/app.json out-folder
`page.png` is get_screenshot of the whole page at its natural size, `app.json` what screens.py wrote next to the job. Saves one picture for each screen: Figma on the left, Ubuntu on the right, what differs in red."""
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter, ImageFont

GAP = 120
FONT = '/usr/share/fonts/truetype/ubuntu/UbuntuSans[wdth,wght].ttf'


def marks(a, b):
    """What looks different. Both are blurred first: letters never fall on the very same pixels."""
    a, b = (p.convert('RGB').filter(ImageFilter.BoxBlur(2)) for p in (a, b))
    return ImageChops.difference(a, b).convert('L').point(lambda v: 255 if v > 24 else 0)


def share(mask):
    return mask.histogram()[255] * 100 / (mask.width * mask.height)


def places(screens):
    """The same arithmetic as G.screens in foundations.js."""
    font = ImageFont.truetype(FONT, 16)
    font.set_variation_by_axes([100, 500])
    x, y, tall, part = 0, 149, 0, 0
    for screen in screens:
        (w, h), how = screen['size'], screen['how']
        if screen['part'] != part:
            part, x, y, tall = screen['part'], 0, y + tall + GAP, 0
        for name in [screen['name']] + [screen['name'] + ' · Dark'] * bool(screen['dark']):
            caption = min(700, font.getlength(name + ('   ' + how if how and how != 'step' and how != name else '')))
            if x and x + w > screen['row']:
                x, y, tall = 0, y + tall + GAP, 0
            yield name, screen, [x, y + 36, w, h]
            x += max(w, caption) + GAP
            tall = max(tall, h + 36)


def real(name, screen):
    file = Path(screen['shot'])
    if name.endswith(' · Dark'):
        file = file.with_name(file.stem + '-dark.png')
        if not file.exists():
            return None
    shot = Image.open(file).convert('RGBA')
    back = Image.new('RGB', shot.size, '#f5f5f5')
    back.paste(shot, (0, 0), shot)
    (x, y), (w, h) = screen['origin'], screen['size']
    return back.crop([round(v) for v in (x, y, x + w, y + h)])


def nearest(page, small, x, y, reach_x, reach_y):
    """Shadows and long captions move a screen a little: the place where it matches best."""
    for step, rx, ry in ((4, reach_x, reach_y), (1, 4, 4)):
        w, h = (min(b, s) for b, s in zip((1920, 1080) if step == 4 else (400, 300), small.size))  # everything first, then only the corner
        model = small.crop((0, 0, w, h))
        size, best = (w // step // step, h // step // step) if step == 4 else (w, h), []
        for dx in range(-rx, rx + 1, step):
            for dy in range(-ry, ry + 1, step):
                pieces = [p.resize(size, Image.Resampling.BOX) for p in (page.crop((x + dx, y + dy, x + dx + w, y + dy + h)), model)]
                off = sum(i * n for i, n in enumerate(ImageChops.difference(*pieces).convert('L').histogram()))
                best.append((off, abs(dx) + abs(dy), x + dx, y + dy))
        x, y = min(best)[2:]
    return x, y


def main(page, screens, out):
    page, out = Image.open(page).convert('RGB'), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    everything, corner, results = list(places(json.loads(Path(screens).read_text()))), None, []
    for name, screen, (x, y, w, h) in everything:
        small = real(name, screen)
        if not small:
            continue
        guess = (round(x), round(y)) if not corner else (round(x + corner[0]), round(y + corner[1]))
        at = nearest(page, small, *guess, *((60, 24) if not corner else (16, 8)))
        corner = corner or (at[0] - x, at[1] - y)
        drawn = page.crop((*at, at[0] + small.width, at[1] + small.height))
        mask = marks(drawn, small)
        results.append((share(mask), name))
        sheet = Image.new('RGB', (small.width * 3 + 40, small.height), '#888888')
        red = Image.composite(Image.new('RGB', small.size, '#ff2060'), Image.blend(small, Image.new('RGB', small.size, 'white'), .7), mask)
        for i, picture in enumerate((drawn, small, red)):
            sheet.paste(picture, (i * (small.width + 20), 0))
        sheet.save(out / f"{name.replace('/', '-')}.png")
    for off, name in sorted(results, reverse=True):
        print(f'{off:5.1f}%  {name}')


if __name__ == '__main__':
    main(*sys.argv[1:])
