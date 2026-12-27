"""Makes the theme of the login screen: Ubuntu's, with this project's dark style sheet in place of its own.

    python3 tools/login.py file.gresource

The package contains it but does not turn it on, because it is shared by every user of the computer. docs/install.md says how.
Only the look changes: the code that checks the password stays Ubuntu's."""
import subprocess
import sys
import tempfile
from pathlib import Path

import theme

PREFIX = '/org/gnome/shell/theme'


def make(out):
    names = subprocess.run(['gresource', 'list', theme.YARU], check=True, capture_output=True, text=True).stdout.split()
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder)
        for name in names:
            file = base / name.removeprefix(f'{PREFIX}/')
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(subprocess.run(['gresource', 'extract', theme.YARU, name], check=True, capture_output=True).stdout)
        (base / 'gdm.css').write_text(theme.shell_css('dark'))
        assets = sorted(f for f in (theme.ROOT / 'assets').rglob('*') if f.is_file())
        for file in assets:  # the style sheet may use them
            place = base / 'design' / file.relative_to(theme.ROOT / 'assets')
            place.parent.mkdir(parents=True, exist_ok=True)
            place.write_bytes(file.read_bytes())
        sheet = (base / 'gdm.css').read_text().replace('resource:///org/gnome/shell/ui/design/assets/', f'resource://{PREFIX}/design/')
        (base / 'gdm.css').write_text(sheet)
        inside = ''.join(f'<file>{f.relative_to(base)}</file>' for f in sorted(base.rglob('*')) if f.is_file())
        (base / 'theme.xml').write_text(f'<gresources><gresource prefix="{PREFIX}">{inside}</gresource></gresources>')
        subprocess.run(['glib-compile-resources', f'--sourcedir={base}', f'--target={out}', base / 'theme.xml'], check=True)
    return out


if __name__ == '__main__':
    print(make(Path(sys.argv[1]).resolve()))
