"""The recipes of the skill are code that runs: each one is copied into the template, built, and looked at inside the Shell:
on the drawn screen, on a small laptop, and on a screen on its side with large text."""
import importlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'skills/gnome-shell-builder/scripts'))
import apply  # noqa: E402
STAGE = 'const at = actor => { const [x, y] = actor.get_transformed_position(), [w, h] = actor.get_transformed_size(); return {x, y, w, h}; };'
# Recipe → surfaces to open, and what must be true on the desktop.
CHECKS = {
    'Settings': (['desktop', 'app-grid'], "at(find('dashtodockBox')).w > at(find('dashtodockBox')).h && find('dashtodockBox') !== null"),
    'Panel order': (['date-menu', 'quick-settings', 'banner'], 'at(Main.panel.statusArea.dateMenu).x < 400'),
    'Panel shape': (['desktop', 'quick-settings', 'date-menu', 'app-grid', 'lock'], 'Main.layoutManager.panelBox.y + Main.layoutManager.panelBox.height === 1080 && Main.panel.height === 40 && Main.screenShield._dialog._stack.get_parent().height === Main.layoutManager.panelBox.y'),
    'Panel button': (['lock', 'desktop'], "at(Main.panel.statusArea.note).x > 1000"),
    'Own dock': (['lock', 'desktop', 'overview', 'app-grid', 'dock-label'], "at(find('#dock')).y === 1008 && !Main.overview.dash.visible && !find('dashtodockBox')"),
    'Quick settings': (['quick-settings', 'quick-power'], '(q => q.menu._grid.layout_manager.nColumns === 3 && !q._nightLight.quickSettingsItems[0].visible && q.menu._grid.get_children().indexOf(q._darkMode.quickSettingsItems[0]) < q.menu._grid.get_children().indexOf(q._bluetooth.quickSettingsItems[0]))(Main.panel.statusArea.quickSettings)'),
    'OSD': (['lock', 'osd-volume', 'banner'], 'Main.messageTray.bannerAlignment === Clutter.ActorAlign.END'),
    'App grid': (['app-grid', 'overview'], 'Main.overview._overview.controls.appDisplay._grid.layoutManager.columnsPerPage === 6'),
    'Created later': (['lock', 'unlock'], 'Main.screenShield._dialog._stack.translation_x === -480'),
    'Pictures': (['desktop'], "Main.panel.get_theme_node().get_background_image() !== null"),
    'Control centre': (['lock', 'quick-settings', 'quick-wifi', 'quick-output', 'quick-background-apps', 'quick-power'], "!Main.panel.statusArea.quickSettings.menu._grid.visible && find('.cc-page').visible"),
    'Dock from nothing': (['lock', 'desktop', 'overview', 'app-grid', 'app-menu', 'dock-label'], "find('.dock-second') !== null && !find('dashtodockBox') && !Main.overview.dash.visible"),
    'Volume display': (['osd-volume', 'osd-device', 'osd-text'], '!Main.osdWindowManager._osdWindows[0].marks.visible'),
    'Calendar in one column': (['date-menu', 'date-menu-full', 'date-menu-group'], "at(find('.calendar')).y < at(find('.message-list')).y && at(find('.message-list')).y < at(find('.datemenu-displays-section')).y"),
    'Fixed composition': (['lock', 'desktop'], "Main.panel.statusArea.radio.menu.box.get_first_child().width === 520"),
    'Patch': (['app-grid'], "(await load('ui/overviewControls')).SMALL_WORKSPACE_RATIO === 0.10"),
}


@pytest.mark.parametrize('title', [pytest.param(r, id=r.replace(' ', '-').lower()) for r in apply.RECIPES])
def test_recipe(title, tmp_path, monkeypatch):
    project = tmp_path / 'project'
    shutil.copytree(REPO / 'template', project, ignore=shutil.ignore_patterns('build', 'dist', 'shots', '__pycache__', '.pytest_cache'))
    if title == 'Pictures':
        (project / 'assets/wood.png').write_bytes((REPO / 'tests/wood.png').read_bytes())
    for name in apply.apply(title, project):
        if name.startswith('tests/'):  # a recipe with a test of its own
            subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', f'--basetemp={tmp_path}/own', name], cwd=project, check=True)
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
