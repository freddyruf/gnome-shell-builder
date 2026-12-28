"""Chooses what the session starts with, and builds it again when Ubuntu changes the Shell.

    build      at installation and when apt updates the Shell (administrator)
    choose     before gnome-session: prints the variables for start-session
    started    the Shell is running
    stopped    the Shell has closed"""
import hashlib
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

import build
from build import ROOT, project

ID = project()['id']
SYSTEM = Path(os.environ.get('DESIGN_SYSTEM', f'/var/lib/{ID}'))
IMPORT = re.compile(rf'@import url\("[^"]*"\); /\* {re.escape(ID)} \*/\n?')
TRIES = 2
SETTLED = 20  # seconds after which a start counts as good


def folder(variable, fallback):
    place = Path(os.environ.get(variable) or Path.home() / fallback) / ID
    place.mkdir(parents=True, exist_ok=True)
    return place


def cache():
    return folder('XDG_CACHE_HOME', '.cache')


def state():
    return folder('XDG_STATE_HOME', '.local/state')


def runtime():
    return folder('XDG_RUNTIME_DIR', '.cache/run')


def read(file):
    try:
        return Path(file).read_text()
    except OSError:
        return ''


# Builds ---------------------------------------------------------------------------------------------------------------

def fingerprint():
    """Changes with the installed Shell, the extensions we patch, the GTK 3 theme and our own files."""
    total = hashlib.sha256()
    for root in [build.library(), build.MODE, *(build.EXTENSIONS / e for e in build.patches()['EXTENSIONS']), build.YARU3 / 'Yaru/gtk-3.0', build.YARU3 / 'Yaru-dark/gtk-3.0',
                 *(ROOT / part for part in ('project.toml', 'design', 'shell', 'gtk', 'icons', 'assets', 'session', 'tools'))]:
        for file in sorted(root.rglob('*')) if root.is_dir() else [root]:
            if file.is_file() and '__pycache__' not in file.parts:
                total.update(str(file).encode() + file.read_bytes())
    return total.hexdigest()


def make(root):
    """Builds into its own folder and only then points `current` to it: a running session keeps its files."""
    mark = fingerprint()
    out = root / 'builds' / mark[:16]
    if read(out / 'fingerprint') != mark:
        build.build(out)
        (out / 'fingerprint').write_text(mark)  # last: a build that was interrupted does not count
    link = root / 'current.new'
    link.unlink(missing_ok=True)
    link.symlink_to(out)
    link.replace(root / 'current')
    used = open_environments()
    for old in (root / 'builds').iterdir():
        if old != out and old.name.encode() not in used:
            shutil.rmtree(old, ignore_errors=True)
    return out


def open_environments():
    """A session that is open still reads its own build."""
    found = b''
    for file in Path('/proc').glob('[0-9]*/environ'):
        try:
            found += file.read_bytes()
        except OSError:
            pass
    return found


# Login ----------------------------------------------------------------------------------------------------------------

def choose():
    """The build made by the administrator if it still fits the installed Shell, a private one if not, none if it does not work."""
    chosen, why = None, ''
    try:
        chosen = (SYSTEM / 'current').resolve() if read(SYSTEM / 'current/fingerprint') == fingerprint() else make(cache())
    except (Exception, SystemExit) as problem:  # noqa: BLE001  whatever goes wrong, the user must get in
        print(f'{ID}: {problem!r}', file=sys.stderr)
        why = f'An Ubuntu update changed the desktop and this version of {project()["name"]} does not fit it yet.\n{problem}'[:400]
    if chosen:
        name, _, times = read(state() / 'starts').partition(' ')
        times = int(times) if name == chosen.name and times.isdigit() else 0
        if times >= TRIES:
            chosen, why = None, f'{project()["name"]} closed by itself twice in a row.'
        else:
            (state() / 'starts').write_text(f'{chosen.name} {times + 1}')
    (runtime() / 'why').write_text(why)
    values = {'DESIGN_BUILD': chosen or '', 'DESIGN_DATA': chosen / 'share' if chosen else ''}
    for job in (own_settings, lambda: theme_on(chosen) if chosen else theme_off()):
        try:
            if job() == 'profile':
                values['DCONF_PROFILE'] = ID
        except (OSError, ValueError, subprocess.SubprocessError) as problem:
            print(f'{ID}: {problem!r}', file=sys.stderr)  # settings and theme are not worth a failed login
    return '\n'.join(f'{name}={shlex.quote(str(value))}' for name, value in values.items())


def started():
    if os.fork() == 0:  # systemd counts the Shell as started when we finish: the rest can wait
        try:
            if os.environ.get('DESIGN_BUILD'):
                time.sleep(SETTLED)  # a Shell that breaks right after the start takes this process with it, and the start does not count
                settled()
            else:
                notify(f"{read(runtime() / 'why')}\nFor now you see Ubuntu's look. Apps and files work as always.")
        finally:
            os._exit(0)


def settled():
    (state() / 'starts').unlink(missing_ok=True)


def notify(text):
    from gi.repository import Gio, GLib
    Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
        'org.freedesktop.Notifications', '/org/freedesktop/Notifications', 'org.freedesktop.Notifications', 'Notify',
        GLib.Variant('(susssasa{sv}i)', (project()['name'], 0, 'dialog-warning-symbolic', f'{project()["name"]} is not active', text, [], {'urgency': GLib.Variant('y', 2)}, 0)),
        None, Gio.DBusCallFlags.NONE, 30000, None)


def stopped():
    theme_off()
    if os.environ.get('SERVICE_RESULT') == 'success':  # from systemd: a normal logout
        settled()


# Settings -------------------------------------------------------------------------------------------------------------

def our_keys():
    """dconf paths of the settings that session/defaults.gschema.override decides."""
    from gi.repository import Gio
    source, path, keys = Gio.SettingsSchemaSource.get_default(), None, set()
    for line in read(ROOT / 'session/defaults.gschema.override').splitlines():
        if found := re.match(r'\[([^:\]]+)', line):
            schema = source.lookup(found[1], True)
            path = schema and schema.get_path()
        elif path and (found := re.match(r'([a-z0-9-]+)\s*=', line)):
            keys.add(path + found[1])
    return keys


def own_settings():
    """The first time, the session starts from a copy of the user's Ubuntu settings without the ones the design decides.
    From then on the two sessions are independent; a new version of the design takes only the settings it did not decide before."""
    store = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'dconf' / ID
    keys, decided = our_keys(), state() / 'decided'
    env = {k: v for k, v in os.environ.items() if k != 'DCONF_PROFILE'}
    if store.exists():
        before = set(read(decided).split()) if decided.exists() else keys
        env['DCONF_PROFILE'], keys = ID, keys - before
        if not keys:
            decided.write_text('\n'.join(sorted(before)))
            return 'profile'
    else:
        before = set()
    group, lines = '/', []
    for line in subprocess.run(['dconf', 'dump', '/'], env=env, check=True, capture_output=True, text=True).stdout.splitlines():
        if line.startswith('['):
            group = f"/{line[1:-1].strip('/')}/".replace('//', '/')
        name, equals, _ = line.partition('=')
        if not equals or group + name not in keys:
            lines.append(line)
    source = runtime() / 'settings'
    source.mkdir(exist_ok=True)
    (source / 'values').write_text('\n'.join(lines) + '\n')
    store.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['dconf', 'compile', store, source], check=True)
    shutil.rmtree(source)
    decided.write_text('\n'.join(sorted(before | keys)))
    return 'profile'


# GTK 4 apps read only ~/.config/gtk-4.0/gtk.css: one marked line goes in at login and out at logout.
# It goes through the runtime folder, which is empty after a restart: after a power cut the line leads nowhere, and Ubuntu looks like Ubuntu.

def user_css():
    return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'gtk-4.0/gtk.css'


def theme_on(chosen):
    file = user_css()
    file.parent.mkdir(parents=True, exist_ok=True)
    link = runtime() / 'build'
    link.unlink(missing_ok=True)
    link.symlink_to(chosen)
    file.write_text(f'@import url("{(link / "gtk-4.0.css").as_uri()}"); /* {ID} */\n' + IMPORT.sub('', read(file)))


def theme_off():
    (runtime() / 'build').unlink(missing_ok=True)
    text = read(user_css())
    rest = IMPORT.sub('', text)
    if rest != text:
        if rest:
            user_css().write_text(rest)
        else:
            user_css().unlink()


if __name__ == '__main__':
    match sys.argv[1:]:
        case ['build']:
            os.umask(0o022)
            print(make(SYSTEM))
        case ['choose']:
            print(choose())
        case ['started']:
            started()
        case ['stopped']:
            stopped()
        case _:
            sys.exit(__doc__)
