"""Whatever goes wrong, the user gets a desktop: the login never depends on our files being right."""
import os
import re
import subprocess
from pathlib import Path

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
    monkeypatch.setenv('SERVICE_RESULT', 'success')  # what systemd says after a normal logout
    session.stopped()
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


def test_the_look_of_the_apps_does_not_follow_into_ubuntu(home):
    css = home / '.config/gtk-4.0/gtk.css'
    chosen()
    file = Path(re.search(r'url\("file://([^"]+)"', css.read_text())[1])
    assert file.is_relative_to(home / 'run') and file.is_file()  # after a power cut the folder is empty, and the line has no effect
    (session.state() / 'starts').write_text(f'{file.resolve().parent.name} 2')
    assert chosen()['DESIGN_BUILD'] == "''" and not css.exists()


def settings_of(home):
    return subprocess.run(['dconf', 'dump', '/'], env={**os.environ, 'DCONF_PROFILE': str(home / 'profile')}, capture_output=True, text=True, check=True).stdout


def test_settings_that_the_design_decides_later_arrive_too(home, monkeypatch):
    source = home / 'source'
    source.mkdir()
    (source / 'values').write_text("[org/gnome/desktop/interface]\nfont-name='Mine 11'\naccent-color='red'\n\n[org/gnome/desktop/sound]\nevent-sounds=false\n")
    (home / '.config/dconf').mkdir()
    subprocess.run(['dconf', 'compile', home / '.config/dconf/user', source], check=True)
    (home / 'profile').write_text(f'user-db:{session.ID}\n')
    interface = '/org/gnome/desktop/interface/'
    monkeypatch.setattr(session, 'our_keys', lambda: {interface + 'font-name'})
    chosen()
    assert 'Mine 11' not in settings_of(home) and "accent-color='red'" in settings_of(home)
    monkeypatch.setattr(session, 'our_keys', lambda: {interface + 'font-name', interface + 'accent-color'})
    monkeypatch.setattr(session, 'ID', session.ID)
    real, run = session.subprocess.run, home / 'profile'
    monkeypatch.setattr(session.subprocess, 'run', lambda args, env=None, **more: real(args, env={**(env or os.environ), **({'DCONF_PROFILE': str(run)} if (env or {}).get('DCONF_PROFILE') else {})}, **more))
    chosen()
    assert 'accent-color' not in settings_of(home) and 'event-sounds=false' in settings_of(home)


def test_the_session_has_its_own_settings(home):
    assert chosen()['DCONF_PROFILE'] == session.ID
    assert (home / '.config/dconf' / session.ID).exists()
    assert not os.path.exists(home / 'run' / session.ID / 'settings')
