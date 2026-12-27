"""The project fits the Shell that is installed, and says so clearly when it does not."""
import re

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


def test_every_colour_has_a_light_and_a_dark_value():
    for name, value in theme.tokens().items():
        assert len(value) == 2 and all(re.fullmatch(r'#[0-9a-f]{6}([0-9a-f]{2})?', v) for v in value), name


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


def test_names_are_filled_everywhere():
    for folder in ('session', 'packaging'):
        for file in (build.ROOT / folder).iterdir():
            assert not re.findall(r'@[A-Z]+@', build.fill(file.read_text(), BUILD='/x', SIZE=1, GNOME=50, NEXT=51)), file.name
