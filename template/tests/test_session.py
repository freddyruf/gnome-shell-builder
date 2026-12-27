"""Whatever goes wrong, the user gets a desktop: the login never depends on our files being right."""
import os

import pytest

import build
import session


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    for variable, folder in (('HOME', ''), ('XDG_CONFIG_HOME', '.config'), ('XDG_CACHE_HOME', '.cache'), ('XDG_STATE_HOME', '.state'), ('XDG_RUNTIME_DIR', 'run')):
        (tmp_path / folder).mkdir(exist_ok=True)
        monkeypatch.setenv(variable, str(tmp_path / folder))
    monkeypatch.setattr(session, 'SYSTEM', tmp_path / 'system')
    monkeypatch.delenv('DBUS_SESSION_BUS_ADDRESS', raising=False)
    return tmp_path


def chosen():
    return dict(line.split('=', 1) for line in session.choose().splitlines())


def test_the_installed_build_is_used(home):
    made = session.make(session.SYSTEM)
    assert chosen()['DESIGN_BUILD'] == str(made)


def test_without_an_installed_build_one_is_made_at_login(home):
    assert chosen()['DESIGN_BUILD'].startswith(str(home / '.cache'))


def test_an_incompatible_shell_opens_ubuntu(home, monkeypatch):
    def refuse(_):
        raise build.Changed('main.js changed')
    monkeypatch.setattr(build, 'build', refuse)
    assert chosen()['DESIGN_BUILD'] == "''"
    assert 'main.js changed' in (session.runtime() / 'why').read_text()


def test_two_failed_starts_open_ubuntu_and_one_good_start_resets(monkeypatch):
    session.make(session.SYSTEM)
    assert [chosen()['DESIGN_BUILD'] != "''" for _ in range(3)] == [True, True, False]
    monkeypatch.setenv('DESIGN_BUILD', 'x')
    session.started()
    assert chosen()['DESIGN_BUILD'] != "''"


def test_the_users_own_gtk_css_survives(home):
    css = home / '.config/gtk-4.0/gtk.css'
    css.parent.mkdir()
    css.write_text('label { color: red; }\n')
    chosen()
    assert css.read_text().count('@import') == 1 and css.read_text().endswith('label { color: red; }\n')
    chosen()
    assert css.read_text().count('@import') == 1
    session.stopped()
    assert css.read_text() == 'label { color: red; }\n'


def test_the_session_has_its_own_settings(home):
    assert chosen()['DCONF_PROFILE'] == session.ID
    assert (home / '.config/dconf' / session.ID).exists()
    assert not os.path.exists(home / 'run' / session.ID / 'settings')
