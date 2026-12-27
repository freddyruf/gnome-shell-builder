"""Opens every Shell surface in light and dark and saves what is on screen. Usage: shell.py out-folder [surface…]"""
import base64
import functools
import gzip
import io
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image
from ubuntu import CACHE, ubuntu

from surfaces import SURFACES, Surfaces

APPS = "favorite-apps=['firefox_firefox.desktop', 'thunderbird_thunderbird.desktop', 'org.gnome.Nautilus.desktop', 'org.gnome.Rhythmbox3.desktop', 'libreoffice-writer.desktop', 'snap-store_snap-store.desktop', 'org.gnome.Yelp.desktop']"
SOURCES = ['[org/gnome/desktop/input-sources]', "sources=[('xkb', 'gb'), ('xkb', 'it')]"]
THEMES = [root / 'share/icons' / theme for theme in ('Yaru', 'hicolor', 'Adwaita') for root in (Path('/usr'), CACHE / 'root/usr')] + [Path('/usr/share/pixmaps')]
SHELL = '/usr/share/gnome-shell/theme/Yaru/gnome-shell-icons.gresource'


@functools.cache
def shell_icons():
    names = subprocess.run(['gresource', 'list', SHELL], capture_output=True, text=True, check=True).stdout.split()
    return {Path(n).stem: n for n in names if '/icons/' in n}


SNAPS = {'thunderbird': CACHE / 'snaps/thunderbird/meta/gui/thunderbird.png', 'firmware-updater': Path('/snap/firmware-updater/current/meta/gui/icon.png'), 'desktop-security-center': Path('/snap/desktop-security-center/current/meta/gui/desktop-security-center.png')}
# names that no installed theme draws: the nearest one takes their place
STAND_INS = {'config-language': 'preferences-desktop-locale', 'network-wireless': 'network-wireless-symbolic', 'audio-input-microphone': 'audio-input-microphone-symbolic'}


@functools.cache
def icon_source(name):
    """['svg', text] or ['png', base64], or None."""
    if name in SNAPS:
        out = io.BytesIO()
        Image.open(SNAPS[name]).convert('RGBA').resize((256, 256), Image.LANCZOS).save(out, 'PNG')
        return ['png', base64.b64encode(out.getvalue()).decode()]
    name = STAND_INS.get(name, name)
    if name in shell_icons():
        return ['svg', subprocess.run(['gresource', 'extract', SHELL, shell_icons()[name]], capture_output=True, text=True, check=True).stdout]
    for theme in THEMES:
        found = [p for p in theme.glob(f'*/*/{name}.*') if p.suffix in ('.svg', '.png')] if theme.name != 'pixmaps' else list(theme.glob(f'{name}.*'))
        drawings = [p for p in found if p.suffix == '.svg']
        if drawings:
            return ['svg', max(drawings, key=lambda p: p.stat().st_size).read_text()] if name.endswith('symbolic') or len(drawings) == len(found) else picture(found)
        if found:
            return picture(found)
    return icon_source(name.rsplit('-', 1)[0]) if name.count('-') > 2 else None


@functools.cache
def themed():
    """The names of all the icons a theme can draw."""
    return {p.stem for theme in THEMES if theme.name != 'pixmaps' for p in theme.glob('*/*/*.*')}


def picture(files):
    size = {p: int((re.search(r'(\d+)x\d+', str(p)) or [0, 48])[1]) * (2 if '@2x' in str(p) else 1) for p in files if p.suffix == '.png'}
    best = min(size, key=lambda p: (size[p] < 128, abs(size[p] - 128)))
    return ['png', base64.b64encode(best.read_bytes()).decode()]


def icons(node):
    if node.get('icon'):
        yield node['icon']
    for kid in node.get('kids', []):
        yield from icons(kid)


def stock(base):
    return ubuntu(base, dconf=[APPS, *SOURCES])


if __name__ == '__main__':
    out, names = Path(sys.argv[1]), sys.argv[2:] or list(SURFACES)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='gsb-', ignore_cleanup_errors=True) as base, stock(base) as d:
        s = Surfaces(d)
        s.window()  # a clean picture of the test window, for the screens where something covers it
        for scheme in ('light', 'dark'):
            s.scheme(scheme == 'dark')
            x, y, w, h = s.js('const r = windows()[0].get_frame_rect(); return [r.x, r.y, r.width, r.height]')
            Image.open(d.shot(out / f'window-{scheme}.png')).crop((x, y, x + w, y + h)).save(out / f'window-{scheme}.png')
        s.reset()
        for name in names:
            title, group, _, _ = SURFACES[name]
            begin, seen = time.monotonic(), len(d.errors())
            try:
                saved = {}
                for scheme in ('light', 'dark'):
                    s.scheme(scheme == 'dark')
                    actor = s.open(name)
                    saved[scheme], saved[f'{scheme}-part'] = s.js('return describe(global.stage)'), s.box(actor)
                    d.shot(out / f'{name}{"-dark" if scheme == "dark" else ""}.png')
                    s.reset()
                saved['icons'] = {n: i for n in sorted(set(icons(saved['light']))) if (i := icon_source(n))}
                with gzip.open(out / f'{name}.json.gz', 'wt') as f:
                    json.dump({'name': title, 'id': name, 'group': group, 'toolkit': 'shell', **saved}, f)
                note = f"{len(json.dumps(saved)) // 1024} KB, {len(saved['icons'])} icons"
            except Exception as e:  # noqa: BLE001  one surface that fails must not stop the others
                note = 'FAILED ' + re.sub(r'\s+', ' ', str(e))[:300]
                try:
                    s.reset()
                except Exception as again:  # noqa: BLE001
                    note += f' and {again}'[:200]
            print(f'{name}: {note}, {time.monotonic() - begin:.1f} s', *d.errors()[seen:][:2], sep='\n    ', flush=True)
