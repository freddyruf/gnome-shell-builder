"""What the skill's scripts do without a desktop: recipes go into a project without losing its own code."""
import shutil
import subprocess
import sys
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


def test_all_recipes_twice(project):
    toml = project / 'project.toml'
    toml.write_text(toml.read_text().replace('animation = 1.0', 'animation = 0.5'))
    for title in apply.RECIPES:
        apply.apply(title, project)
    once = files(project)
    for title in apply.RECIPES:
        apply.apply(title, project)
    assert files(project) == once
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
