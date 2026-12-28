"""The scripts of the package do their work: they run here on a copy of its files, with stand-ins for the programs of the system."""
import os
import subprocess
from pathlib import Path

import pytest

import build
import package

ID, DESKTOP = package.ID, build.project()['desktop']


@pytest.fixture(scope='module')
def root(tmp_path_factory):
    folder = tmp_path_factory.mktemp('package')
    subprocess.run(['dpkg-deb', '-R', package.package(folder), folder / 'root'], check=True)
    return folder / 'root'


@pytest.fixture
def run(root, tmp_path):
    """Runs one script with the package's folders in place of the system's. Returns what gnome-session or gnome-shell was given."""
    programs, said = tmp_path / 'bin', tmp_path / 'said'
    programs.mkdir()
    for name in ('gnome-session', 'gnome-shell', 'systemctl', 'update-alternatives'):
        (programs / name).write_text(f'#!/bin/sh\necho "{name} $*" >> {said}\nenv > {tmp_path}/{name}.env\n')
        (programs / name).chmod(0o755)
    for name in ('.config', '.cache', '.state', 'run', 'var'):
        (tmp_path / name).mkdir()

    def start(script, *args, **env):
        text = (root / script).read_text().replace(f'/usr/share/{ID}', f'{root}/usr/share/{ID}').replace('/var/lib', f'{tmp_path}/var')
        subprocess.run(['sh', '-c', text, script, *args], check=True, env={
            'PATH': f'{programs}:{os.environ["PATH"]}', 'HOME': str(tmp_path), 'XDG_CONFIG_HOME': f'{tmp_path}/.config', 'XDG_CACHE_HOME': f'{tmp_path}/.cache',
            'XDG_STATE_HOME': f'{tmp_path}/.state', 'XDG_RUNTIME_DIR': f'{tmp_path}/run', 'DESIGN_SYSTEM': f'{tmp_path}/var/{ID}', **env})
        for name in ('gnome-session', 'gnome-shell'):
            if (file := tmp_path / f'{name}.env').exists():
                return said.read_text(), dict(line.split('=', 1) for line in file.read_text().splitlines() if '=' in line)
        return '', {}
    return start


def test_installing_builds_and_removing_leaves_nothing(run, tmp_path):
    run('DEBIAN/postinst', 'configure')
    assert (tmp_path / f'var/{ID}/current/overlay/ui/main.js').is_file()
    run('DEBIAN/prerm', 'remove')
    run('DEBIAN/postrm', 'remove')
    assert not (tmp_path / f'var/{ID}').exists()


def test_the_login_starts_the_session_with_the_design(run, tmp_path):
    run('DEBIAN/postinst', 'configure')
    said, env = run(f'usr/libexec/{ID}/start-session')
    assert f'gnome-session --session={ID}' in said
    assert env['DESIGN_BUILD'] == str((tmp_path / f'var/{ID}/current').resolve())
    assert env['XDG_DATA_DIRS'].startswith(env['DESIGN_BUILD'] + '/share:') and env['DCONF_PROFILE'] == ID


def test_the_shell_opens_with_the_design_or_as_ubuntu(run, tmp_path):
    said, env = run(f'usr/libexec/{ID}/start-shell', DESIGN_BUILD='/build')
    assert f'gnome-shell --mode={ID}' in said and env['G_RESOURCE_OVERLAYS'] == '/org/gnome/shell=/build/overlay'
    said, env = run(f'usr/libexec/{ID}/start-shell')
    assert said.endswith('gnome-shell --mode=ubuntu\n') and 'G_RESOURCE_OVERLAYS' not in env


def test_the_files_that_start_it_point_to_each_other(root):
    read = lambda name: (root / name).read_text()  # noqa: E731
    entry = read(f'usr/share/wayland-sessions/{ID}.desktop')
    programs = [line.split('=', 1)[1] for line in entry.splitlines() if line.startswith(('Exec=', 'TryExec='))]
    assert len(programs) == 2 and all((root / p.lstrip('/')).stat().st_mode & 0o111 for p in programs)
    assert f'DesktopNames={DESKTOP};' in entry
    units = root / 'usr/lib/systemd/user'
    assert f'Requires=org.gnome.Shell@{ID}.service' in read(units / f'gnome-session@{ID}.target.d/{ID}.session.conf')
    shell = read(units / f'org.gnome.Shell@{ID}.service.d/{ID}.shell.conf')
    assert f'ExecStart=\nExecStart=/usr/libexec/{ID}/start-shell\n' in shell
    assert 'session.py started' in shell and 'session.py stopped' in shell and 'unset-environment DESIGN_BUILD DESIGN_DATA DCONF_PROFILE' in shell
    assert read(f'usr/share/dconf/profile/{ID}') == f'user-db:{ID}\n'


def test_the_package_asks_for_what_it_uses(root):
    control = (root / 'DEBIAN/control').read_text()
    for name in ('gnome-shell (>=', 'gnome-shell (<<', 'python3', 'dconf-cli', 'yaru-theme-gtk', 'yaru-theme-icon'):
        assert name in control
    assert 'interest-noawait /usr/lib/gnome-shell' in (root / 'DEBIAN/triggers').read_text()  # apt updates the Shell: built again


def test_a_name_of_ubuntu_is_not_taken(monkeypatch):
    for name in ('dpkg', 'sakura'):
        monkeypatch.setattr(package, 'ID', name)
        monkeypatch.setattr(package, 'HOME', f'usr/share/{name}')
        assert package.taken()


def test_fonts_are_packaged(monkeypatch, tmp_path):
    (tmp_path / 'My Font.ttf').write_bytes(b'font')
    monkeypatch.setattr(build, 'fonts', lambda: [tmp_path / 'My Font.ttf'])
    package.contents(Path(tmp_path / 'root'))
    assert (tmp_path / f'root/usr/share/fonts/truetype/{ID}/My Font.ttf').is_file()
