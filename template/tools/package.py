"""Makes the .deb, without administrator rights: python3 tools/package.py [folder]          default: dist/"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import build
import login
from build import ROOT, fill, project

ID = project()['id']
HOME = f'usr/share/{ID}'
UNITS = 'usr/lib/systemd/user'
SESSION = {
    'session.desktop': f'usr/share/wayland-sessions/{ID}.desktop',
    'gnome.session': f'usr/share/gnome-session/sessions/{ID}.session',
    'session.conf': f'{UNITS}/gnome-session@{ID}.target.d/{ID}.session.conf',
    'shell.conf': f'{UNITS}/org.gnome.Shell@{ID}.service.d/{ID}.shell.conf',
    'start-session': f'usr/libexec/{ID}/start-session',
    'start-shell': f'usr/libexec/{ID}/start-shell',
    'defaults.gschema.override': f'usr/share/glib-2.0/schemas/99_{ID}.gschema.override',
    'dconf-profile': f'usr/share/dconf/profile/{ID}',
}


def shell_version():
    text = subprocess.run(['gnome-shell', '--version'], capture_output=True, text=True, check=True).stdout
    return int(re.search(r'\d+', text)[0])


def taken():
    """The id becomes a package and folders of the system: it must not be somebody else's."""
    if Path(f'/{HOME}/project.toml').exists():  # an older version of ours
        return False
    known = shutil.which('apt-cache') and subprocess.run(['apt-cache', 'show', ID], capture_output=True, check=False).returncode == 0
    return known or any(Path(folder, ID).exists() for folder in ('/usr/share', '/usr/libexec', '/var/lib'))


def contents(root):
    home = root / HOME
    for part in ('project.toml', 'design/tokens.json', 'design/ubuntu.json', 'shell', 'gtk', 'icons', 'assets', 'session'):
        (shutil.copytree if (ROOT / part).is_dir() else copy)(ROOT / part, home / part)
    for name in ('build.py', 'session.py', 'theme.py'):  # what is needed on the user's computer
        copy(ROOT / 'tools' / name, home / 'tools' / name)
    login.make(home / 'login.gresource')
    for name, place in SESSION.items():
        write(root / place, fill((ROOT / 'session' / name).read_text(), BUILD=f'/var/lib/{ID}/current'))
    for file in build.fonts():
        copy(file, root / 'usr/share/fonts/truetype' / ID / file.name)
    write(root / f'usr/share/doc/{ID}/copyright', fill((ROOT / 'packaging/copyright').read_text()))


def copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def write(target, text):
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)


def package(out):
    if taken():
        raise SystemExit(f'project.toml: "{ID}" is already the name of a program or package of Ubuntu, choose another id')
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        build.build(Path(folder) / 'check')  # stops here when the project does not fit the installed Shell
        root = Path(folder) / 'root'
        contents(root)
        size = sum(f.stat().st_size for f in root.rglob('*') if f.is_file()) // 1024
        for name in ('control', 'triggers', 'postinst', 'prerm', 'postrm'):
            write(root / 'DEBIAN' / name, fill((ROOT / 'packaging' / name).read_text(), SIZE=size, GNOME=shell_version(), NEXT=shell_version() + 1))
        programs = {'postinst', 'prerm', 'postrm', 'start-session', 'start-shell'}
        for item in [root, *root.rglob('*')]:
            item.chmod(0o755 if item.is_dir() or item.name in programs and 'share' not in item.parts else 0o644)
        deb = out / f'{ID}_{project()["version"]}_all.deb'
        subprocess.run(['dpkg-deb', '--root-owner-group', '--build', root, deb], check=True, stdout=subprocess.DEVNULL)
    return deb


if __name__ == '__main__':
    try:
        deb = package(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'dist').resolve()
        print(f"""{deb}

Install:  sudo apt install '{deb}'
          then log out, press the cog at the bottom right, choose {project()['name']}
Go back:  log out, press the cog, choose Ubuntu
Remove:   from the Ubuntu session: sudo apt remove {ID}
More, also for when something goes wrong: docs/install.md, with {ID} in place of my-shell""")
        if ID == 'my-shell' or 'you@example.com' in project()['maintainer']:
            print('project.toml still has the names of the template: id, name, description, maintainer', file=sys.stderr)
    except build.Changed as problem:
        sys.exit(f'Not packaged: {problem}')
