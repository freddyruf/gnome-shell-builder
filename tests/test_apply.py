"""What the skill's scripts do without a desktop: recipes go into a project without losing its own code."""
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / 'skills/gnome-shell-builder/scripts'
sys.path.insert(0, str(SCRIPTS))
import apply  # noqa: E402
import drawings  # noqa: E402


@pytest.fixture
def project(tmp_path):
    shutil.copytree(REPO / 'template', tmp_path / 'p', ignore=shutil.ignore_patterns('build', 'dist', 'shots', '__pycache__'))
    return tmp_path / 'p'


def files(project):
    return {p: p.read_bytes() for p in project.rglob('*') if p.is_file() and '__pycache__' not in p.parts}


RECIPES = [title for title in apply.RECIPES if title not in {b for _, b in apply.RIVALS}]


def test_two_recipes_for_the_same_part_are_refused(project):
    for one, other in apply.RIVALS:
        apply.apply(one, project)
        before = files(project)
        with pytest.raises(SystemExit, match='same part'):
            apply.apply(other, project)
        assert files(project) == before


@pytest.mark.parametrize('name, mine', [
    ('shell/patches.py', 'SHELL = {\n    "ui/panel.js": [("a", "b")],\n}\nEXTENSIONS = {}\n'),
    ('shell/patches.py', "SHELL = {}\nEXTENSIONS = {'ubuntu-dock@ubuntu.com': {'docking.js': [('a', 'b')]}}\n"),
    ('shell/js/index.js', 'export function enable() {\n    global.mine = 1;\n}\n'),
    ('shell/js/index.js', "import * as Main from '../main.js';\nexport function enable() {}\n"),
    ('shell/js/index.js', "import {enable as osd} from './osd-part.js';\nimport {mine} from './mine.js';\nexport function enable() { osd(); mine(); }\n")])
def test_code_of_the_person_stays(project, capsys, name, mine):
    (project / name).write_text(mine)
    apply.apply('Quick settings', project)
    assert (project / name).read_text() == mine and 'yours' in capsys.readouterr().out


def test_settings_of_the_person_stay(project, capsys):
    toml = project / 'project.toml'
    toml.write_text(toml.read_text().replace('remove_extensions = []', 'remove_extensions = [\n    "ding@rastersoft.com",  # no icons\n]\npanel = {left = ["dateMenu"]}'))
    apply.apply('Own dock', project)
    apply.apply('Panel order', project)
    shell = tomllib.loads(toml.read_text())['shell']
    assert shell['remove_extensions'] == ['ding@rastersoft.com', 'ubuntu-dock@ubuntu.com'] and shell['panel'] == {'left': ['dateMenu']}
    assert 'panel of yours' in capsys.readouterr().out


def test_all_recipes_twice(project):
    toml = project / 'project.toml'
    toml.write_text(toml.read_text().replace('animation = 1.0', 'animation = 0.5'))
    for title in RECIPES:
        apply.apply(title, project)
    once = files(project)
    for title in RECIPES:
        apply.apply(title, project)
    assert files(project) == once
    code = (project / 'shell/js/index.js').read_text()
    assert all(f"'./{apply.slug(t)}-part.js'" in code for t in RECIPES if 'shell/js/index.js' in apply.RECIPES[t])
    assert 'animation = 0.5' in toml.read_text() and 'ubuntu-dock@ubuntu.com' in toml.read_text()


def test_edited_part_stays(project):
    apply.apply('Dock from nothing', project)
    part = project / 'shell/js/dock-from-nothing-part.js'
    part.write_text('// mine\n')
    apply.apply('Dock from nothing', project)
    assert part.read_text() == '// mine\n'


@pytest.mark.skipif(not shutil.which('terser'), reason='terser is not installed')
def test_the_reader_that_agents_send_is_up_to_date(tmp_path):
    for name in ('read-figma.js', 'build-reader.sh'):
        shutil.copy(SCRIPTS / name, tmp_path)
    subprocess.run(['sh', tmp_path / 'build-reader.sh'], check=True)
    assert (tmp_path / 'read-figma.min.js').read_text() == (SCRIPTS / 'read-figma.min.js').read_text()


@pytest.mark.skipif(not shutil.which('node'), reason='node is not installed')
def test_the_short_reader_answers_as_the_source():
    answers = [subprocess.run(['node', REPO / 'tests/fake_figma.js', SCRIPTS / name], capture_output=True, text=True, check=True).stdout
               for name in ('read-figma.js', 'read-figma.min.js')]
    assert answers[0] == answers[1] and '"tokens":{"changed":{"shell/menu":"#000000ff"}' in answers[0]
    assert answers[0].count('"changed place":"Window > Content, now in front of Window > Sidebar') == 2, 'one page, then several in one call'


def test_no_recipe_stops_the_other_handlers_of_the_lock():
    """sessionMode calls its handlers in turn until one returns true: an arrow without braces returns what it assigns."""
    for file in ('recipes.md', 'rebuild.md'):
        text = (SCRIPTS.parent / 'references' / file).read_text()
        for handler in re.findall(r"sessionMode\.connect(?:Object)?\('updated', (\w+|\(.*)", text):
            if not handler.startswith('('):
                handler = re.search(rf'const {re.escape(handler)} = (.+)', text)[1]
            assert '=> {' in handler, f'{file}: {handler}'


def test_names_and_photos_as_people_have_them(tmp_path):
    lying = Image.new('RGB', (40, 20), 'white')
    lying.paste('black', (0, 0, 10, 20))
    exif = Image.Exif()
    exif[0x0112] = 6  # turned by a quarter, as phones do
    lying.save(tmp_path / 'photo.jpg', exif=exif)
    [photo] = drawings.convert(tmp_path / 'photo.jpg', tmp_path / 'out')
    assert Image.open(photo).size == (20, 40)
    if shutil.which('pdftoppm'):
        pages = [Image.new('RGB', (40, 20), c) for c in ('red', 'green')]
        pages[0].save(tmp_path / 'panel [final].pdf', save_all=True, append_images=pages[1:])
        assert len(drawings.convert(tmp_path / 'panel [final].pdf', tmp_path / 'out')) == 2
        pages[0].save(tmp_path / 'panel [final].pdf')
        assert len(drawings.convert(tmp_path / 'panel [final].pdf', tmp_path / 'out')) == 1
        assert len([p for p in (tmp_path / 'out').iterdir() if p.name.startswith('panel')]) == 1
    for suffix in ('png', 'webp'):
        lying.save(tmp_path / f'twin.{suffix}')
    made = subprocess.run([sys.executable, SCRIPTS / 'drawings.py', tmp_path / 'twin.png', tmp_path / 'twin.webp', '-o', tmp_path / 'out'], capture_output=True, text=True, check=True).stdout.split()
    assert len(set(made)) == 2


@pytest.mark.parametrize('suffix', ['jpg', 'svg', 'pdf'])
def test_drawings_become_pictures(tmp_path, suffix):
    if suffix == 'pdf' and not shutil.which('pdftoppm'):
        pytest.skip('pdftoppm is not installed')
    source = tmp_path / f'screen.{suffix}'
    if suffix == 'svg':
        source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><rect width="40" height="20" fill="#c0352b"/></svg>')
    else:
        Image.new('RGB', (40, 20), '#c0352b').save(source)
    [made] = drawings.convert(source, tmp_path / 'out', width=80)
    picture = Image.open(made).convert('RGB')
    assert picture.width == 80 and picture.getpixel((40, 10))[0] > 180
