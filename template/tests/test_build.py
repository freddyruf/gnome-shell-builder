"""The project fits the Shell that is installed, and says so clearly when it does not."""
import re
import shutil
import subprocess
import sys

import pytest

import build
import theme


def test_the_style_sheets_are_plain_css(design):
    for scheme in theme.SCHEMES:
        css = (design / f"overlay/theme/{build.project()['id']}/gnome-shell-{scheme}.css").read_text()
        assert css.count('{') == css.count('}') > 100
        assert not re.findall(r'var\(|light-dark\(', css), 'the Shell does not understand these'
        for name in re.findall(r'ui/design/assets/([^"\')]+)', css):
            assert (build.ROOT / 'assets' / name).is_file(), f'{name} is not in assets/'


def test_a_mistake_is_named_with_its_file(tmp_path):
    (tmp_path / 'ui/design').mkdir(parents=True)
    (tmp_path / 'ui/design/index.js').write_text("import St from 'gi://St';\nexport function enable( {\n}\n")
    with pytest.raises(build.Changed, match=r'^shell/js/index\.js:\d: '):
        build.check(tmp_path)


@pytest.mark.parametrize('value', [['#fff', '#000'], ['red', 'blue'], ['#12345z', '#000000'], None])
def test_a_wrong_colour_stops_the_build_with_its_name(monkeypatch, tmp_path, value):
    colours = theme.tokens() | {'shell/menu': value}
    if value is None:
        del colours['shell/menu']
    monkeypatch.setattr(theme, 'tokens', lambda name='tokens', stock=theme.tokens('ubuntu'): colours if name == 'tokens' else stock)
    with pytest.raises(build.Changed, match='design/tokens.json: shell/menu'):
        build.build(tmp_path / 'build')


def test_an_import_that_leads_nowhere_is_found(tmp_path):
    (tmp_path / 'ui/design').mkdir(parents=True)
    for name, good in (('../main.js', True), ('../../misc/util.js', True), ('./mine.js', False), ('../man.js', False)):
        (tmp_path / 'ui/design/index.js').write_text(f"import * as It from '{name}';\nexport function enable() {{}}\n")
        if good:
            build.check(tmp_path)
        else:
            with pytest.raises(build.Changed, match=f'shell/js/index.js: there is no {name}'):
                build.check(tmp_path)


def test_other_folders_are_not_emptied(tmp_path):
    (tmp_path / 'letter.txt').write_text('mine')
    for folder in (tmp_path, build.ROOT, build.ROOT.parent):
        with pytest.raises(SystemExit, match='not a build'):
            build.build(folder)
    assert (tmp_path / 'letter.txt').exists() and (build.ROOT / 'project.toml').exists()


def project_with(monkeypatch, tmp_path, *changes):
    text = (build.ROOT / 'project.toml').read_text()
    for old, new in changes:
        assert old in text
        text = text.replace(old, new)
    (tmp_path / 'project.toml').write_text(text)
    monkeypatch.setattr(build, 'ROOT', tmp_path)
    build.project.cache_clear()


@pytest.fixture
def fresh():
    yield
    build.project.cache_clear()


@pytest.mark.parametrize('change', [('name = "', 'name = "★"#'), ('name = "', 'name = "Ubuntu"#'), ('version = "', 'version = "one"#'), ('description = "', 'description = "a\\nb"#')])
def test_names_that_would_do_harm_are_refused(monkeypatch, tmp_path, fresh, change):
    project_with(monkeypatch, tmp_path, change)
    with pytest.raises(SystemExit, match='project.toml'):
        build.project()


def test_the_bar_and_the_extensions_follow_the_project(monkeypatch, tmp_path, fresh):
    monkeypatch.setattr(build, 'patches', lambda: {'SHELL': {}, 'EXTENSIONS': {}})
    project_with(monkeypatch, tmp_path, ('remove_extensions = []', 'remove_extensions = ["ubuntu-dock@ubuntu.com"]\npanel = {right = ["quickSettings", "dateMenu"]}'))
    build.shell_data(tmp_path / 'share')
    mode = __import__('json').loads(next(tmp_path.glob('share/gnome-shell/modes/*.json')).read_text())
    assert mode['panel'] == {'left': [], 'center': [], 'right': ['quickSettings', 'dateMenu']}
    assert 'ubuntu-dock@ubuntu.com' not in mode['enabledExtensions'] and mode['enabledExtensions']
    project_with(monkeypatch, tmp_path, ('"dateMenu"]}', '"clock"]}'))
    with pytest.raises(build.Changed, match='panel has clock'):
        build.shell_data(tmp_path / 'other')


def test_the_design_reaches_every_accent_colour_of_settings(monkeypatch, tmp_path):
    (tmp_path / 'root/icons/places').mkdir(parents=True)
    (tmp_path / 'root/icons/places/folder.svg').write_text('<svg/>')
    (tmp_path / 'root/gtk').mkdir()
    (tmp_path / 'root/gtk/gtk-3.0.css').write_text('.mine { color: #123456; }')
    shutil.copy(build.ROOT / 'project.toml', tmp_path / 'root')
    monkeypatch.setattr(build, 'ROOT', tmp_path / 'root')
    share = tmp_path / 'share'
    build.icons(share)
    monkeypatch.setattr(theme, 'changed', dict)
    build.gtk3(share)
    for name in ('Yaru', 'Yaru-dark', 'Yaru-blue', 'Yaru-blue-dark'):
        assert (share / f'icons/{name}/48x48/places/folder.svg').is_file(), name
        assert '#123456' in (share / f'themes/{name}/gtk-3.0/gtk.css').read_text(), name


def test_no_colour_of_ubuntu_is_missing():
    assert not set(theme.tokens('ubuntu')) - set(theme.tokens())


def test_your_code_is_called_after_the_shell_is_ready(design):
    main = (design / 'overlay/ui/main.js').read_text()
    assert main.index('overview.init()') < main.index('Design.enable()')


def test_a_changed_shell_stops_the_build():
    with pytest.raises(build.Changed, match='3 times|0 times'):
        build.patched('ui/x.js', 'a = 1;', [('b = 2;', 'b = 3;')])
    assert build.patched('ui/x.js', 'a = 1;', [('b = 2;', 'b = 3;', True), ('a = 1', 'a = 4')]) == 'a = 4;'


def test_a_changed_colour_reaches_every_toolkit(monkeypatch):
    changed = {**theme.tokens('ubuntu'), 'accent/fill': ['#112233ff', '#112233ff'], 'shell/panel': ['#445566ff', '#445566ff']}
    monkeypatch.setattr(theme, 'tokens', lambda name='tokens': changed if name == 'tokens' else __import__('json').loads((theme.ROOT / 'design/ubuntu.json').read_text()))
    assert '#445566' in theme.shell_css('light')
    assert '--accent-bg-color: var(--accent-fill)' in theme.gtk4_css('')
    stock = theme.css_colour(theme.tokens('ubuntu')['accent/fill'][0])
    assert theme.gtk3_css(f'a {{ background-color: {stock}; color: {stock}; }}', '', 0).startswith(f'a {{ background-color: #112233; color: {stock}; }}')


def test_an_edit_without_effect_is_reported(monkeypatch, tmp_path):
    assert theme.without_effect() == []
    shutil.copytree(theme.ROOT / 'shell/css', tmp_path / 'shell/css')
    file = tmp_path / 'shell/css/11-quick-settings.css'
    file.write_text(re.sub(r'(\.quick-toggle, \.quick-toggle-has-menu \{[^}]*?border-radius: )\w+', r'\g<1>5px', file.read_text()))
    monkeypatch.setattr(theme, 'ROOT', tmp_path)
    assert theme.without_effect() == ['No effect: 11-quick-settings.css .quick-toggle { border-radius: 5px } is set again in 17-ubuntu.css']
    file.write_text('.mine { colour: red; margin-left: 2px; width: calc(1px + 2px); }')
    assert [line.split(' { ')[1] for line in theme.without_effect()] == ['colour: red } the Shell knows no such property', 'width: calc(1px + 2px) } the Shell knows no calc()']


def colours_of(selector, monkeypatch, name):
    stock = theme.tokens('ubuntu')
    changed = {**stock, name: ['#123456ff', '#123456ff']}
    with monkeypatch.context() as patch:
        patch.setattr(theme, 'tokens', lambda name='tokens': changed if name == 'tokens' else stock)
        return [value for selectors, prop, value, _ in theme.declarations(theme.shell_css('light')) if prop == 'color' and selector in selectors.split(', ')]


def test_the_two_whites_have_two_names(monkeypatch):
    """A light design turns the dark surfaces light: their text must change without touching the text on the accent colour."""
    for selector, on_accent in (('.quick-toggle:checked', True), ('.osd-window', False), ('.dash-label', False), ('.screenshot-ui-panel', False), ('.keyboard-key', False)):
        assert ('#123456' in colours_of(selector, monkeypatch, 'shell/on-accent')) == on_accent, selector
        assert ('#123456' in colours_of(selector, monkeypatch, 'shell/on-dark')) != on_accent, selector


def test_new_parts_have_their_sizes_in_high_contrast(monkeypatch, tmp_path):
    before = theme.high_contrast()
    assert before.startswith(theme.extract('Yaru/gnome-shell-high-contrast.css'))
    shutil.copytree(theme.ROOT / 'shell/css', tmp_path / 'shell/css')
    shutil.copytree(theme.ROOT / 'design', tmp_path / 'design')
    (tmp_path / 'shell/css/18-mine.css').write_text('''.mine-tile { height: 3em; color: #334455; background-color: var(--shell-menu); box-shadow: 0 1px 2px #000000; border: 1px solid #ff0000; }
.mine-tile:checked, .quick-toggle { background-color: var(--shell-accent); color: #0000ff; } .mine-tile .clear { background-color: rgba(1, 2, 3, 0); } .quick-toggle { height: 9em; }''')
    monkeypatch.setattr(theme, 'ROOT', tmp_path)
    assert theme.high_contrast().removeprefix(before).split('\n')[:-1] == [
        '.mine-tile { height: 3em; }', '.mine-tile { color: white; }', '.mine-tile { background-color: black; }', '.mine-tile { border: 1px solid white; }',
        '.mine-tile:checked { background-color: white; }', '.mine-tile:checked { color: black; }', '.mine-tile .clear { background-color: rgba(1, 2, 3, 0); }']


def test_a_colour_is_set_without_touching_the_others(tmp_path):
    shutil.copytree(theme.ROOT / 'design', tmp_path / 'design')
    shutil.copytree(theme.ROOT / 'tools', tmp_path / 'tools')
    before = (tmp_path / 'design/ubuntu.json').read_text().splitlines()
    (tmp_path / 'design/tokens.json').write_text('\n'.join(before))

    def run(*words):
        return subprocess.run([sys.executable, '-B', str(tmp_path / 'tools/theme.py'), 'set', *words], capture_output=True, text=True)
    assert run('shell/menu=#FFEEDD/#112233', 'shell/accent=#445566').returncode == 0
    after = (tmp_path / 'design/tokens.json').read_text().splitlines()
    assert [b.strip() for a, b in zip(before, after, strict=True) if a != b] == ['"shell/menu": ["#ffeeddff", "#112233ff"],', '"shell/accent": ["#445566ff", "#445566ff"],']
    assert 'is not in' in run('shell/mneu=#ffffff').stderr and 'is not #rrggbb' in run('shell/menu=red').stderr
    assert (tmp_path / 'design/tokens.json').read_text().splitlines() == after


def test_names_are_filled_everywhere():
    for folder in ('session', 'packaging'):
        for file in (build.ROOT / folder).iterdir():
            assert not re.findall(r'@[A-Z]+@', build.fill(file.read_text(), BUILD='/x', SIZE=1, GNOME=50, NEXT=51)), file.name
