"""The recipes of the skill are code that runs: each one is copied into the template, built, and looked at inside the Shell:
on the drawn screen, on a small laptop, and on a screen on its side with large text."""
import importlib
import re
import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
RECIPES = REPO / 'skills/gnome-shell-builder/references/recipes.md'
STAGE = 'const at = actor => { const [x, y] = actor.get_transformed_position(), [w, h] = actor.get_transformed_size(); return {x, y, w, h}; };'
# Recipe → surfaces to open, and what must be true on the desktop.
CHECKS = {
    'Settings': (['desktop', 'app-grid'], "at(find('dashtodockBox')).w > at(find('dashtodockBox')).h && find('dashtodockBox') !== null"),
    'Panel order': (['date-menu', 'quick-settings', 'banner'], 'at(Main.panel.statusArea.dateMenu).x < 400'),
    'Panel shape': (['desktop', 'quick-settings', 'date-menu', 'app-grid', 'lock'], 'Main.layoutManager.panelBox.y + Main.layoutManager.panelBox.height === 1080 && Main.panel.height === 40'),
    'Panel button': (['desktop'], "at(Main.panel.statusArea.note).x > 1000"),
    'Own dock': (['desktop', 'overview', 'app-grid'], "at(find('#dock')).y === 1008 && !Main.overview.dash.visible && !find('dashtodockBox')"),
    'Quick settings': (['quick-settings', 'quick-power'], 'Main.panel.statusArea.quickSettings.menu._grid.layout_manager.nColumns === 3'),
    'OSD': (['osd-volume', 'banner'], 'Main.messageTray.bannerAlignment === Clutter.ActorAlign.END'),
    'App grid': (['app-grid', 'overview'], 'Main.overview._overview.controls.appDisplay._grid.layoutManager.columnsPerPage === 6'),
    'Created later': (['lock', 'unlock'], 'true'),
    'Pictures': (['desktop'], "Main.panel.get_theme_node().get_background_image() !== null"),
    'Patch': (['app-grid'], "(await load('ui/overviewControls')).SMALL_WORKSPACE_RATIO === 0.10"),
}


def recipes():
    text = RECIPES.read_text()
    for part in re.split(r'^## ', text, flags=re.M)[1:]:
        yield part.split('\n')[0], re.findall(r'^```\w+\n(?:// |# |/\* )([\w./-]+)(?: \*/)?\n(.*?)^```$', part, flags=re.M | re.S)


@pytest.mark.parametrize('title, blocks', [pytest.param(*r, id=r[0].replace(' ', '-').lower()) for r in recipes()])
def test_recipe(title, blocks, tmp_path, monkeypatch):
    project = tmp_path / 'project'
    shutil.copytree(REPO / 'template', project, ignore=shutil.ignore_patterns('build', 'dist', 'shots', '__pycache__', '.pytest_cache'))
    if title == 'Pictures':
        (project / 'assets/wood.png').write_bytes((REPO / 'tests/wood.png').read_bytes())
    for name, code in blocks:
        file = project / name
        if file.suffix == '.css':
            code = file.read_text() + code
        elif file.suffix == '.toml':
            code = file.read_text().split('[shell]')[0] + code
        file.write_text(code)
    monkeypatch.syspath_prepend(str(project / 'tools'))
    ours = ('build', 'theme', 'desktop', 'sandbox', 'surfaces', 'shoot', 'adapt')
    for module in ours:
        sys.modules.pop(module, None)
    build, desktop, surfaces, shoot, adapt = (importlib.import_module(m) for m in ('build', 'desktop', 'surfaces', 'shoot', 'adapt'))
    opened, true = CHECKS[title]
    shots = REPO / 'tests/shots'
    shots.mkdir(exist_ok=True)
    design = build.build(tmp_path / 'build')
    with desktop.Desktop(design=design) as running:
        for name in opened:
            files, errors = shoot.shoot(surfaces.Surfaces(running), name, tmp_path, schemes=('light',))
            shutil.move(files[0], shots / f'{title} {name}.png')
            assert not errors
        if opened[-1] not in ('lock', 'unlock'):
            surfaces.Surfaces(running).open(opened[-1])
        assert running.js(f'{STAGE} return {true};'), true
    for case, how in {'small': adapt.CASES['small'][1], 'tall, large text': {**adapt.CASES['tall'][1], **adapt.CASES['large-text'][1]}}.items():
        with desktop.Desktop(design=design, **how) as running:
            for name in opened:
                wrong = []
                files, errors = shoot.shoot(surfaces.Surfaces(running), name, tmp_path, schemes=('light',), look=lambda: wrong.extend(adapt.misfits(running)))
                shutil.move(files[0], shots / f'{title} {name} {case}.png')
                assert not errors + wrong, case
    for module in ours:
        sys.modules.pop(module, None)
