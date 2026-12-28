"""A real GNOME Shell without a screen, driven from Python.

    with Desktop() as d:
        d.js('Main.overview.show()')
        d.key('Escape')
        d.shot('overview.png')"""
import contextlib
import fcntl
import json
import os
import re
import resource
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path

import gi
gi.require_version('Gio', '2.0')
from gi.repository import Gio, GLib  # noqa: E402

import build  # noqa: E402
import sandbox  # noqa: E402

HARNESS = 'harness@gnome-shell-builder'
INSIDE = '/tmp/harness'  # where the cage shows this folder
BUILD = '/tmp/design'  # and the build of the project
DCONF = ['[org/gnome/shell]', f"enabled-extensions=['{HARNESS}']", "welcome-dialog-last-shown-version='999'", 'disable-user-extensions=false',
         '[org/gnome/desktop/interface]', 'enable-animations=false']


def available():
    """Memory that programs can still take, in MB."""
    return int(re.search(r'MemAvailable:\s+(\d+)', Path('/proc/meminfo').read_text())[1]) // 1024


open_here = 0  # desktops of this program


@contextlib.contextmanager
def slot(room=int(os.environ.get('GSB_MEMORY', 2000))):
    """One program with test Shells at a time on the whole computer, and only while `room` MB are free: a Shell takes about 600 MB and a quarter of
    the user's inotify instances. If memory runs out all the same, the kernel must stop the test and not the programs that are open."""
    Path('/proc/self/oom_score_adj').write_text('1000')
    with open(Path(os.environ.get('XDG_RUNTIME_DIR', tempfile.gettempdir())) / 'gnome-shell-builder', 'w') as f:
        global open_here
        if not open_here:  # or it would wait for itself
            fcntl.flock(f, fcntl.LOCK_EX)
        while available() < room:
            time.sleep(2)
        open_here += 1
        try:
            yield
        finally:
            open_here -= 1


class Desktop:
    def __init__(self, base=None, mode='ubuntu', size='1920x1080', dconf=(), env=(), monitors=(), inspect=False, design=None, **cage):
        """Ubuntu's desktop, or this project's when `design` is the folder that tools/build.py made."""
        self._temporary = None if base else tempfile.TemporaryDirectory(prefix='gsb-', ignore_cleanup_errors=True)
        self.base = Path(base or self._temporary.name).resolve()
        self.mode, self.screens = mode, [size, *monitors]
        self.dconf, self.env, self.cage = [*DCONF, *dconf], dict(env), cage
        self.log, self.inspect, self.claimed = self.base / 'shell.log', inspect, set()
        if design:
            build.test_schemas(design, BUILD)
            self.mode, self.env = build.project()['id'], {**build.variables(BUILD), **self.env}
            cage['binds'] = [(design, BUILD), (Path(design) / 'fonts', f'{sandbox.HOME}/.local/share/fonts'), *cage.get('binds', ())]
            self.gtk = f'@import url("file://{BUILD}/gtk-4.0.css");\n'
        if inspect:  # also reaches the programs that the session bus starts by itself
            self.env |= {'GSB_PRELOAD': f'{sandbox.RUN}/preload.so', 'GSB_INSPECT': '1', 'GTK_DEBUG': 'snapshot'}

    def __enter__(self):
        if absent := sandbox.missing():
            raise RuntimeError(f'Install first: {", ".join(absent)}')
        self.base.mkdir(parents=True, exist_ok=True)
        sandbox.prepare(self.base, self.dconf)
        if getattr(self, 'gtk', None):
            (self.base / 'home/.config/gtk-4.0').mkdir(parents=True, exist_ok=True)
            (self.base / 'home/.config/gtk-4.0/gtk.css').write_text(self.gtk)
        shutil.copytree(sandbox.HERE / 'harness-extension', self.base / 'home/.local/share/gnome-shell/extensions' / HARNESS, dirs_exist_ok=True)
        if self.inspect:
            subprocess.run(['gcc', '-shared', '-fPIC', '-o', str(self.base / 'run/preload.so'), str(sandbox.HERE / 'inspector/preload.c'), '-ldl', '-lpthread'], check=True)
        shell = ['gnome-shell', '--wayland', '--headless', '--no-x11', f'--mode={self.mode}', '--wayland-display=wayland-0',
                 *(x for s in self.screens for x in ('--virtual-monitor', s))]
        self._slot = slot()
        self._slot.__enter__()
        try:
            with self.log.open('w') as log:
                self.process = subprocess.Popen(sandbox.command(self.base, shell, self.env, **self.cage), stdout=log, stderr=subprocess.STDOUT,
                                                preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_CORE, (1, resource.getrlimit(resource.RLIMIT_CORE)[1])))
            self._connect()
        except BaseException:
            self.__exit__()
            raise
        return self

    def _connect(self):
        end = time.monotonic() + 40
        while time.monotonic() < end:
            if self.process.poll() is not None:
                break
            with contextlib.suppress(GLib.Error):
                self.bus = Gio.DBusConnection.new_for_address_sync(
                    f'unix:path={self.base}/run/bus', Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
                self.js('await until(() => !Main.layoutManager._startingUp); await sleep(300)')
                return
            time.sleep(.2)
        raise RuntimeError(f'The Shell did not start:\n{self.log.read_text(errors="replace")[-4000:]}')

    def __exit__(self, *_):
        if getattr(self, 'process', None):
            self.process.terminate()
            with contextlib.suppress(subprocess.TimeoutExpired):
                self.process.wait(5)
            self.process.kill()
            self.process.wait()
        self._slot.__exit__(None, None, None)
        if self._temporary:
            self._temporary.cleanup()

    def js(self, code, timeout=30):
        """Runs JavaScript inside the Shell. A single expression is returned; use `return` in longer code.
        In scope: Main, Clutter, Gio, GLib, Meta, Shell, St, sleep, until, shot, find, describe, input, load('ui/panel')."""
        if '\n' not in code and ';' not in code and not code.lstrip().startswith(('return', 'await')):
            code = f'return {code}'
        answer = self.bus.call_sync('org.gnomeshellbuilder.Harness', '/org/gnomeshellbuilder/Harness', 'org.gnomeshellbuilder.Harness', 'Run',
                                    GLib.Variant('(s)', (code,)), None, Gio.DBusCallFlags.NONE, timeout * 1000, None)
        return json.loads(answer.unpack()[0])

    def shot(self, path, pointer=False):
        inside = f'{sandbox.RUN}/shot.png'
        self.js(f'await shot({json.dumps(inside)}, {json.dumps(pointer)})')
        shutil.move(self.base / 'run/shot.png', path)
        return Path(path)

    def tree(self, what='global.stage'):
        """What is on screen as nested data, see harness-extension/describe.js. Takes '.class', '#name' or JavaScript that gives an actor."""
        return self.js(f'return describe({f"find({what!r})" if what[0] in ".#" else what})')

    def move(self, x, y):
        self.js(f'await input.move({x}, {y})')

    def click(self, x, y, button=1):
        self.js(f'await input.click({x}, {y}, {button})')

    def drag(self, *points, drop=True):
        self.js(f'await input.drag({", ".join(map(str, points))}, {json.dumps(drop)})')

    def key(self, combo, hold=0):
        self.js(f'await input.key({json.dumps(combo)}, {hold})')

    def type(self, text):
        self.js(f'await input.type({json.dumps(text)})')

    def wait(self, condition, timeout=10):
        """Waits until a JavaScript expression is true."""
        return self.js(f'return await until(() => {condition}, {timeout * 1000})', timeout + 5)

    def run(self, *argv, env=()):
        """Starts a program inside the cage, on this desktop."""
        self.js(f'''const l = new Gio.SubprocessLauncher({{flags: Gio.SubprocessFlags.NONE}}); l.setenv('WAYLAND_DISPLAY', 'wayland-0', true);
            for (const [k, v] of Object.entries({json.dumps(dict(env))})) l.setenv(k, v, true);
            l.set_stdout_file_path('{sandbox.RUN}/app.txt'); l.set_stderr_file_path('{sandbox.RUN}/app.txt'); l.spawnv({json.dumps(argv)}); return true''')

    def app(self, *argv, env=()):
        """Starts a GTK 3 or GTK 4 program and returns an App to read and drive it."""
        if not self.inspect:
            raise RuntimeError('Open the desktop with Desktop(inspect=True)')
        app = App(self)
        self.run(*argv, env={'LD_PRELOAD': self.env['GSB_PRELOAD'], 'GTK_A11Y': 'none', **dict(env)})
        return app

    def errors(self):
        """JavaScript errors the Shell wrote so far."""
        # The last one is the computer out of inotify instances (fs.inotify.max_user_instances), not the design.
        return [line for line in self.log.read_text(errors='replace').splitlines()
                if ('JS ERROR' in line or 'SyntaxError' in line) and 'Unable to find default local file monitor type' not in line]


class App:
    """A program under inspection. Calling it runs Python inside the program: app("press('Save')"), app("dump()")."""

    def __init__(self, desktop):
        self.desktop, self.folder, self.path = desktop, desktop.base / 'run/inspect', None

    def __call__(self, code, timeout=20):
        with socket.socket(socket.AF_UNIX) as link:
            link.settimeout(timeout)
            folder = os.open(self.folder, os.O_PATH)  # the full path may be too long for a socket
            try:
                link.connect(f'/proc/self/fd/{folder}/{self.path.name}')
            finally:
                os.close(folder)
            link.sendall((json.dumps(code) + '\n').encode())
            with link.makefile() as answer:
                reply = json.loads(answer.readline() or '{"error": "the program closed"}')
        if 'error' in reply:
            raise RuntimeError(reply['error'])
        return reply['value']

    def wait(self, condition='windows()', timeout=25):
        """Waits until a Python expression is true inside the program."""
        end, problem = time.monotonic() + timeout, None
        while time.monotonic() < end:
            for path in [self.path] if self.path else set(self.folder.glob('*.sock')) - self.desktop.claimed:
                known, self.path = self.path, path
                try:
                    if value := self(condition):
                        self.desktop.claimed.add(path)
                        return value
                except (OSError, RuntimeError) as e:
                    problem = e
                self.path = known
            time.sleep(.1)
        output = self.desktop.base / 'run/app.txt'
        raise TimeoutError(f'{condition}: {problem}\n{output.read_text(errors="replace")[-1500:] if output.exists() else ""}')

    def picture(self, path, what='windows()[0]', scale=1):
        box = self(f'picture({what}, "{sandbox.RUN}/picture.png", {scale})')
        shutil.move(self.desktop.base / 'run/picture.png', path)
        return box
