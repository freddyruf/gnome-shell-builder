"""A contact sheet of pictures, to check many windows at a glance. Usage: sheet.py out.png picture…"""
import math
import sys
from pathlib import Path

import cairo

W, CELL_W, CELL_H = 2000, 330, 270


def sheet(out, files, columns=6):
    rows = math.ceil(len(files) / columns)
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, W, max(1, rows * CELL_H))
    c = cairo.Context(surface)
    c.set_source_rgb(.62, .64, .67)
    c.paint()
    for i, file in enumerate(files):
        x, y = i % columns * CELL_W + 6, i // columns * CELL_H + 18
        picture = cairo.ImageSurface.create_from_png(str(file))
        k = min((CELL_W - 12) / picture.get_width(), (CELL_H - 26) / picture.get_height(), 1)
        c.save()
        c.translate(x, y)
        c.scale(k, k)
        c.set_source_surface(picture)
        c.paint()
        c.restore()
        c.set_source_rgb(0, 0, 0)
        c.set_font_size(12)
        c.move_to(x, y - 5)
        c.show_text(Path(file).stem[:44])
    surface.write_to_png(str(out))


if __name__ == '__main__':
    sheet(sys.argv[1], sys.argv[2:])
