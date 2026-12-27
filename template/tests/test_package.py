import re
import subprocess
from pathlib import Path

import package


def test_the_package_is_complete_and_private(tmp_path):
    deb = package.package(tmp_path)
    root = tmp_path / 'root'
    subprocess.run(['dpkg-deb', '-R', deb, root], check=True)
    name = package.ID
    for file in (f'usr/share/wayland-sessions/{name}.desktop', f'usr/libexec/{name}/start-shell', f'usr/share/{name}/tools/session.py', f'usr/share/{name}/login.gresource', f'usr/share/doc/{name}/copyright'):
        assert (root / file).is_file(), file
    for file in [*(root / 'DEBIAN').glob('p*'), *(root / f'usr/libexec/{name}').iterdir()]:
        subprocess.run(['sh', '-n', file], check=True)
        assert file.stat().st_mode & 0o111, f'{file.name} cannot be run'
    assert {f.name for f in (root / f'usr/share/{name}/design').iterdir()} == {'tokens.json', 'ubuntu.json'}, 'drawings and notes are not for the package'
    here = [f'{p}/'.encode() for p in (package.ROOT.parent, Path.home())]
    for file in root.rglob('*'):
        if file.is_file():
            data = file.read_bytes()
            assert not any(h in data for h in here), f'{file} names a folder of this computer'
            if b'\0' not in data:
                assert not re.search(rb'@(ID|NAME|VERSION|DESKTOP)@', data) or 'usr/share' in str(file), file
