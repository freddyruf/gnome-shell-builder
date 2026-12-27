"""Opens your desktop in a window, with its own home and settings: python3 tools/preview.py [--stock]

Needs the mutter-dev-bin package. Nothing in your session changes, and closing the window ends everything."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import build
import sandbox

DCONF = ['[org/gnome/shell]', "welcome-dialog-last-shown-version='999'"]


def main():
    if subprocess.run(['dpkg', '-s', 'mutter-dev-bin'], capture_output=True, check=False).returncode:
        sys.exit('Install it first: sudo apt install mutter-dev-bin')
    runtime, display = Path(os.environ['XDG_RUNTIME_DIR']), os.environ.get('WAYLAND_DISPLAY', 'wayland-0')
    with tempfile.TemporaryDirectory(prefix='gsb-', ignore_cleanup_errors=True) as folder:
        base = Path(folder)
        sandbox.prepare(base / 'cage', DCONF)
        env, binds, mode = {'WAYLAND_DISPLAY': '/tmp/screen'}, [(runtime / display, '/tmp/screen')], 'ubuntu'
        if '--stock' not in sys.argv:
            out = build.build(base / 'design')
            build.test_schemas(out, '/tmp/design')
            env |= build.variables('/tmp/design')
            binds += [(out, '/tmp/design'), (out / 'fonts', f'{sandbox.HOME}/.local/share/fonts')]
            mode = build.project()['id']
            css = base / 'cage/home/.config/gtk-4.0/gtk.css'
            css.parent.mkdir(parents=True)
            css.write_text('@import url("file:///tmp/design/gtk-4.0.css");\n')
        subprocess.run(sandbox.command(base / 'cage', ['gnome-shell', '--wayland', '--devkit', f'--mode={mode}'], env, binds=binds), check=False)


if __name__ == '__main__':
    main()
