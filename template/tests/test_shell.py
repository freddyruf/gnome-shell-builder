"""Every surface opens in both schemes without an error, and leaves a picture in shots/ to look at."""
import pytest

import build
from shoot import shoot, texts
from surfaces import SURFACES


@pytest.mark.parametrize('name', SURFACES)
def test_surface(surfaces, name):
    (build.ROOT / 'shots').mkdir(exist_ok=True)
    _, errors = shoot(surfaces, name, build.ROOT / 'shots')
    assert not errors


# A surface can open without an error and be empty. How many texts can be read in the picture, at least: change a line only if the design wants it so.
@pytest.mark.parametrize('name, least', {'desktop': 1, 'quick-settings': 5, 'date-menu': 30, 'banner': 2, 'power-off': 3, 'lock': 1, 'app-grid': 5, 'search': 2}.items())
def test_people_find_what_they_need(surfaces, tmp_path, name, least):
    surfaces.open(name)
    readable, _ = texts(surfaces.desktop, surfaces.desktop.shot(tmp_path / 'now.png'))
    surfaces.reset()
    assert len(readable) >= least, readable


def test_a_text_nobody_can_read_is_reported(surfaces, tmp_path):
    label = "globalThis.pale = new St.Label({text: 'Ghost', style: 'font-size: 40px; color: %s; background-color: #222222'}); Main.layoutManager.uiGroup.add_child(pale); pale.set_position(900, 500); await sleep(200)"
    for colour, reported in (('#262626', True), ('#ffffff', False)):
        surfaces.desktop.js(label % colour)
        _, errors = shoot(surfaces, 'desktop', tmp_path, schemes=('light',), look=lambda: surfaces.desktop.js('pale.destroy(); delete globalThis.pale; return 0'))
        assert ('cannot be read (light): Ghost' in errors) == reported
