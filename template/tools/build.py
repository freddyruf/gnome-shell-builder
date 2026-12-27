"""Builds what the Shell loads in place of its own files, starting from the Shell that is installed on this computer.

    python3 tools/build.py [folder]          default: build/

Nothing outside the folder changes. Inside it:
    overlay/       what G_RESOURCE_OVERLAYS lays over /org/gnome/shell: hooked main.js, patched files, your code, your style sheets
    share/         goes first in XDG_DATA_DIRS: the session mode, icons, the theme of GTK 3 apps, patched extensions
    gtk-4.0.css    the theme of GTK 4 apps
    assets/        your pictures"""
import functools
import json
import re
import runpy
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import theme

ROOT = Path(__file__).resolve().parents[1]
EXTENSIONS = Path('/usr/share/gnome-shell/extensions')
MODE = Path('/usr/share/gnome-shell/modes/ubuntu.json')
YARU3 = Path('/usr/share/themes')
HOOK = '    overview.init();\n'
ICON_SIZES = [f'{n}x{n}{scale}' for n in (16, 24, 32, 48, 256) for scale in ('', '@2x')]


class Changed(Exception):
    """The project does not fit the installed Shell, or has a mistake in it."""


# The Shell would only say this when it does not start.
SYNTAX = """for (const file of ARGV)
    try { Reflect.parse(new TextDecoder().decode(imports.gi.GLib.file_get_contents(file)[1]), {target: 'module'}); }
    catch (e) { print(`${file}:${e.lineNumber}: ${e.message}`); }"""


@functools.cache
def project():
    data = tomllib.loads((ROOT / 'project.toml').read_text())
    if not re.fullmatch(r'[a-z][a-z0-9-]+', data['id']):
        raise SystemExit('project.toml: id takes lowercase letters, digits and dashes, and starts with a letter')
    if data['id'] in ('ubuntu', 'gnome', 'gdm', 'user', 'classic'):
        raise SystemExit(f'project.toml: "{data["id"]}" is already the name of a session')
    return {**data, 'desktop': re.sub(r'\W', '', data['name'])}


def fill(text, **more):
    """Replaces @ID@, @NAME@ and the others with the values of project.toml."""
    values = {**{k.upper(): v for k, v in project().items() if isinstance(v, str)}, 'ANIMATION': project()['shell']['animation'], **more}
    return re.sub(r'@([A-Z]+)@', lambda m: str(values.get(m[1], m[0])), text)


# The Shell ----------------------------------------------------------------------------------------------------------

@functools.cache
def library():
    found = sorted(Path('/usr/lib/gnome-shell').glob('libshell-*.so'))
    if not found:
        raise Changed('GNOME Shell is not installed')
    return found[-1]


def stock(name):
    """A file of the installed Shell, for example 'ui/panel.js'."""
    result = subprocess.run(['gresource', 'extract', library(), f'/org/gnome/shell/{name}'], capture_output=True, text=True, check=False)
    if result.returncode:
        raise Changed(f'the Shell no longer has {name}')
    return result.stdout


def hooked(main_js):
    if main_js.count(HOOK) != 1:
        raise Changed(f'main.js no longer has "{HOOK.strip()}"')
    return "import * as Design from './design/index.js';\n" + main_js.replace(HOOK, f'{HOOK}    Design.enable();\n')


def patched(name, source, changes):
    for old, new, *optional in changes:
        if source.count(old) == 1:
            source = source.replace(old, new)
        elif optional and optional[0]:
            print(f'skipped, {name} changed: {old.strip()[:60]!r}', file=sys.stderr)
        else:
            raise Changed(f'{name} has {source.count(old)} times: {old.strip()[:80]!r}')
    return source


def patches():
    return runpy.run_path(str(ROOT / 'shell/patches.py'))


def check(overlay):
    for name, value in theme.tokens().items():
        if not (isinstance(value, list) and len(value) == 2 and all(re.fullmatch(r'#([0-9a-fA-F]{2}){3,4}', str(v)) for v in value)):
            raise Changed(f'design/tokens.json: {name} is {json.dumps(value)}, not two colours like "#1f5fa8", light and dark')
    result = subprocess.run(['gjs', '-c', SYNTAX, *sorted(overlay.rglob('*.js'))], capture_output=True, text=True, check=True)
    if mistakes := result.stdout.replace(f'{overlay}/ui/design/', 'shell/js/').replace(f'{overlay}/', 'after shell/patches.py, ').strip():
        raise Changed(mistakes)


def shell_files(overlay):
    remove = project()['shell']['remove_extensions']
    changes = {name: list(those) for name, those in patches()['SHELL'].items()}
    # Extensions pick their style sheet by session name: without this Ubuntu's dock would not find its own.
    changes.setdefault('ui/extensionSystem.js', []).append(("            `${global.sessionMode}.css`,\n", "            `${global.sessionMode}.css`,\n            'ubuntu.css',\n"))
    if remove:  # the user's own list of extensions may still ask for them
        changes['ui/extensionSystem.js'].append((
            'return extensions.filter(item => !disabledExtensions.includes(item));',
            f'return extensions.filter(item => !disabledExtensions.includes(item) && !{json.dumps(remove)}.includes(item));'))
    changes.setdefault('ui/main.js', [])
    for name, those in changes.items():
        source = patched(name, stock(name), those)
        (overlay / name).parent.mkdir(parents=True, exist_ok=True)
        (overlay / name).write_text(hooked(source) if name == 'ui/main.js' else source)
    shutil.copytree(ROOT / 'shell/js', overlay / 'ui/design')
    shutil.copytree(ROOT / 'assets', overlay / 'ui/design/assets')
    sheets = overlay / 'theme' / project()['id']
    sheets.mkdir(parents=True)
    for scheme in ('light', 'dark'):
        (sheets / f'gnome-shell-{scheme}.css').write_text(theme.shell_css(scheme))
    (overlay / 'theme/gdm.css').write_text(theme.shell_css('dark'))  # only for the pictures of the login screen: the real one is made by tools/login.py
    # High contrast is an accessibility setting: it stays Ubuntu's.
    (sheets / 'gnome-shell-high-contrast.css').write_text(theme.extract('Yaru/gnome-shell-high-contrast.css'))


def shell_data(share):
    mode = json.loads(MODE.read_text())
    remove = project()['shell']['remove_extensions']
    mode |= {'stylesheetName': f"{project()['id']}/gnome-shell.css", 'enabledExtensions': [e for e in mode['enabledExtensions'] if e not in remove]}
    if panel := project()['shell'].get('panel'):
        mode['panel'] = panel
    (share / 'gnome-shell/modes').mkdir(parents=True)
    (share / f"gnome-shell/modes/{project()['id']}.json").write_text(json.dumps(mode, indent=4))
    for uuid, files in patches()['EXTENSIONS'].items():
        copy = shutil.copytree(EXTENSIONS / uuid, share / 'gnome-shell/extensions' / uuid)
        for name, changes in files.items():
            (copy / name).write_text(patched(f'{uuid}/{name}', (copy / name).read_text(), changes))


# Icons and apps -------------------------------------------------------------------------------------------------------

def icons(share):
    """Named "Yaru" on purpose: in our session this folder is read first, and what is missing comes from Ubuntu's Yaru."""
    ours = ROOT / 'icons'
    for kind in ('apps', 'places', 'mimetypes', 'devices'):
        for file in sorted((ours / kind).glob('*.svg')):
            for size in ICON_SIZES:
                place = share / 'icons/Yaru' / size / kind / file.name
                place.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(file, place)
    for file in sorted((ours / 'symbolic').glob('*.svg')):
        for kind in ('actions', 'apps', 'categories', 'devices', 'mimetypes', 'places', 'status'):
            place = share / 'icons/Yaru/scalable' / kind / file.name
            place.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(file, place)
    # Ubuntu's dock asks for an icon named after the session.
    start = share / 'icons/hicolor/scalable/actions'
    start.mkdir(parents=True)
    name = 'view-app-grid-ubuntu-symbolic.svg'
    shutil.copy(next(p for p in (ours / 'symbolic' / name, Path('/usr/share/icons/Yaru/scalable/actions') / name) if p.exists()), start / f"view-app-grid-{project()['id']}-symbolic.svg")


def gtk3(share):
    """Ubuntu's own theme with the colours changed in tokens.json, for the light and the dark variant."""
    rules = (ROOT / 'gtk/gtk-3.0.css').read_text()
    if not theme.changed() and not re.sub(r'/\*.*?\*/', '', rules, flags=re.S).strip():
        return
    for index, name in enumerate(('Yaru', 'Yaru-dark')):
        source = YARU3 / name / 'gtk-3.0'
        folder = share / 'themes' / name / 'gtk-3.0'
        folder.mkdir(parents=True)
        shutil.copy(source / 'gtk.gresource', folder)
        css = subprocess.run(['gresource', 'extract', source / 'gtk.gresource', f'/com/ubuntu/themes/{name}/3.0/gtk.css'], capture_output=True, text=True, check=True).stdout
        (folder / 'gtk.css').write_text(theme.gtk3_css(css, rules, index))
        shutil.copy(folder / 'gtk.css', folder / 'gtk-dark.css')


def fonts():
    return [f for f in (ROOT / 'fonts').glob('*') if f.suffix.lower() in ('.ttf', '.otf', '.ttc')]


def build(out):
    out = Path(out).resolve()
    shutil.rmtree(out, ignore_errors=True)
    overlay, share = out / 'overlay', out / 'share'
    shell_files(overlay)
    check(overlay)
    shell_data(share)
    icons(share)
    gtk3(share)
    (out / 'gtk-4.0.css').write_text(theme.gtk4_css((ROOT / 'gtk/gtk-4.0.css').read_text()))
    shutil.copytree(ROOT / 'assets', out / 'assets')
    (out / 'fonts').mkdir()
    for file in fonts():  # read from here by the tests and the preview; the package installs them for the whole computer
        shutil.copy(file, out / 'fonts')
    return out


def test_schemas(out, seen_as):
    """Ubuntu's settings with the defaults of this session on top, for the desktops that are not installed: tests and preview."""
    folder = Path(out) / 'schemas'
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree('/usr/share/glib-2.0/schemas', folder, ignore=shutil.ignore_patterns('gschemas.compiled'))
    (folder / f"99_{project()['id']}.gschema.override").write_text(fill((ROOT / 'session/defaults.gschema.override').read_text(), BUILD=seen_as))
    subprocess.run(['glib-compile-schemas', folder], check=True, capture_output=True)
    return folder


def variables(out):
    """What the Shell needs in its environment to become this desktop."""
    data = '/usr/share/ubuntu:/usr/share/gnome:/usr/local/share:/usr/share'
    return {'G_RESOURCE_OVERLAYS': f'/org/gnome/shell={out}/overlay', 'XDG_DATA_DIRS': f'{out}/share:{data}', 'GSETTINGS_SCHEMA_DIR': f'{out}/schemas',
            'GNOME_SHELL_SLOWDOWN_FACTOR': project()['shell']['animation'], 'XDG_CURRENT_DESKTOP': f"{project()['desktop']}:ubuntu:GNOME", 'XDG_SESSION_DESKTOP': project()['id'],
            'DESKTOP_SESSION': project()['id'], 'GNOME_SHELL_SESSION_MODE': project()['id']}


if __name__ == '__main__':
    try:
        print(build(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'build'), *theme.without_effect(), sep='\n')
    except Changed as problem:
        sys.exit(f'Not built: {problem}')
