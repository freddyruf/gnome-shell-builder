"""The tools that judge the pictures notice what is wrong."""
import fcntl
import os
import subprocess
import sys

import pytest
from PIL import Image

import build
import compare
import sheet


def test_a_part_that_only_the_drawing_has_is_counted(tmp_path):
    drawing = Image.new('RGB', (1440, 1024), 'white')
    drawing.paste('red', (400, 940, 1040, 1010))  # a dock at the bottom
    drawing.save(tmp_path / 'drawing.png')
    Image.new('RGB', (1920, 1080), 'white').save(tmp_path / 'real.png')
    Image.new('RGB', (1440, 1024), 'white').save(tmp_path / 'same-size.png')
    assert compare.compare(tmp_path / 'drawing.png', tmp_path / 'real.png', tmp_path / 'out.png') > .02
    assert compare.compare(tmp_path / 'drawing.png', tmp_path / 'same-size.png') > .02


def test_a_drawing_at_twice_the_size_is_the_same(tmp_path):
    Image.new('RGB', (3840, 2160), 'navy').save(tmp_path / 'drawing.png')
    Image.new('RGB', (1920, 1080), 'navy').save(tmp_path / 'real.png')
    assert compare.compare(tmp_path / 'drawing.png', tmp_path / 'real.png') == 0


def test_a_sheet_shows_every_picture(tmp_path):
    for i in range(3):
        Image.new('RGB', (1920, 1080), 'navy').save(tmp_path / f'{i}.png')
    assert Image.open(sheet.sheet([tmp_path / f'{i}.png' for i in range(3)], tmp_path / 'all.jpg')).width == 1600


def test_two_desktops_of_one_program_do_not_wait_for_each_other(tmp_path):
    env = {**os.environ, 'XDG_RUNTIME_DIR': str(tmp_path), 'PYTHONPATH': str(build.ROOT / 'tools')}
    one, two = 'from desktop import slot\nwith slot(0): print("one")', 'from desktop import slot\nwith slot(0):\n    with slot(0): print("two")'
    assert subprocess.run([sys.executable, '-c', two], env=env, capture_output=True, text=True, timeout=20).stdout == 'two\n'
    with open(tmp_path / 'gnome-shell-builder', 'w') as other:  # another program has its desktop open
        fcntl.flock(other, fcntl.LOCK_EX)
        with pytest.raises(subprocess.TimeoutExpired):
            subprocess.run([sys.executable, '-c', one], env=env, capture_output=True, timeout=3)
