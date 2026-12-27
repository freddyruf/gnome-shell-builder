"""Opens an app, presses everything and saves every window, dialog and menu that appears. Usage: crawl.py out-folder app…"""
import gzip
import json
import re
import shutil
import signal
import sys
import tempfile
import time
from pathlib import Path

from apps import APPS
from gallery import icon_names
from ubuntu import ubuntu

import sandbox

FIRST = re.compile(r'^(Preferences|Keyboard Shortcuts|About.*|Properties|Settings|Open|Save As…?|New Folder…?)$', re.I)
NEVER = re.compile(r'^(Quit|New Tab|Close|Exit|Log ?Out|_?Quit.*|New Window|Leave Fullscreen|Fullscreen|F11|Report.*Issue|Donate.*|Website|Help|Online Help|Contents)$', re.I)


def shape(dump):
    return dump['css'], len(dump.get('paint', [])), [shape(k) for k in dump.get('kids', [])]


class Crawl:
    def __init__(self, desktop, key, out, budget=100, limit=34):
        self.d, self.key, self.spec = desktop, key, APPS[key]
        self.out = Path(out) / key
        self.out.mkdir(parents=True, exist_ok=True)
        self.seen, self.names, self.budget, self.limit, self.saved, self.icons = {}, {}, budget, self.spec.get('limit', limit), [], {}

    def open(self):
        self.app = self.d.app(*self.spec['run'])
        self.app.wait(self.spec.get('wait', 'windows()'), self.spec.get('patience', 25))
        time.sleep(self.spec.get('settle', .8))
        self.app((Path(__file__).resolve().parents[2] / 'template/tools/inspector/explore.py').read_text())
        if self.spec.get('size'):
            w, h = self.spec['size']
            self.app(f'''w = windows()[0]
w.set_default_size({w}, {h}) if FOUR else w.resize({w}, {h})''')
            time.sleep(.3)
        if self.spec.get('setup'):
            self.app(self.spec['setup'])
            time.sleep(self.spec.get('settle', .8))

    def alive(self):
        try:
            return self.app('len(windows())')
        except (OSError, RuntimeError, json.JSONDecodeError):
            return 0

    def calm(self):
        """Waits for the front surface to stop moving."""
        last = None
        for _ in range(15):
            now = self.app('shape()')
            if now == last:
                return
            last = now
            self.d.js('await sleep(90)')

    def save(self, name, how='', force=False):
        """Reads the front surface, unless the same one is already here."""
        self.calm()
        mark = self.app('signature()')
        if mark in self.seen and not force:
            return False
        self.seen[mark] = name
        kind, title = self.app('title()')
        base = (re.sub(r'[^\w .,&+-]', '', name).strip() or re.sub(r'[^\w .,&+-]', '', title).strip() or kind)[:60]
        self.names[base] = self.names.get(base, 0) + 1
        label = base if self.names[base] == 1 else f'{base} {self.names[base]}'
        for _ in range(3):
            light, dark = self.app(f'both(front()[1], "{sandbox.RUN}/picture.png")', 60)
            if shape(light) == shape(dark):
                break
            self.calm()
        file = self.out / f'{len(self.saved):02} {label}'
        shutil.move(self.d.base / 'run/picture.png', f'{file}.png')
        icons = {n: i for n in set(icon_names(light)) if n not in self.icons and (i := self.app(f'icon_source({n!r}, 32)'))}
        self.icons |= icons
        with gzip.open(f'{file}.json.gz', 'wt') as f:
            json.dump({'app': self.spec['name'], 'name': label, 'kind': kind, 'title': title, 'how': how, 'toolkit': self.spec.get('toolkit', 'gtk4'), 'light': light, 'dark': dark, 'icons': icons}, f)
        self.saved.append(label)
        return True

    def replay(self, path):
        self.app('back()')
        self.d.js('await sleep(60)')
        for step in path:
            for left in (4, 3, 2, 1, 0):  # the window of the step before may still be opening
                try:
                    self.app(f'hit(*{step!r})')
                    break
                except RuntimeError as e:
                    if 'LookupError' not in str(e) or not left or step is path[0]:
                        raise
                    self.d.js('await sleep(300)')
            self.d.js(f'await sleep({self.spec.get("pause", 160)})')

    def rank(self, path):
        """What to open first: the windows every app has, then menus, then the rest."""
        kind, text = path[-1][:2]
        return (0 if FIRST.match(text) else 1 if kind == 'menu' and len(path) == 1 else 2 if len(path) == 1 else 3, len(path))

    def explore(self):
        """Presses everything on the first window, then everything inside the menus, dialogs and pages that it opened."""
        start, depth, self.home = time.monotonic(), self.spec.get('depth', 2), self.app('title()')
        self.replay([])
        queue = self.found([])
        while queue and time.monotonic() - start < self.budget and len(self.saved) < self.limit:
            queue.sort(key=self.rank)
            path = queue.pop(0)
            try:
                self.replay(path)
                if not self.save(f'Menu {path[-1][1]}'.strip() if path[-1][0] == 'menu' else path[-1][1], ' › '.join(p[1] for p in path)):
                    continue
                now = self.app('title()')
                if len(path) < depth and (now[0] != 'window' or self.spec.get('pages') and now != self.home or self.app('front()[1] not in START')):
                    queue += self.found(path)
            except (LookupError, RuntimeError, OSError, json.JSONDecodeError, TimeoutError) as e:
                if not self.alive():
                    print(f'  {self.key}: closed after {[p[1] for p in path]}')
                    self.open()
                elif 'LookupError' not in str(e):
                    print(f'  {self.key}: {path}: {str(e).strip().splitlines()[-1][:160]}')
        return len(queue)

    def found(self, path):
        return [[*path, t] for t in self.app('targets()') if not NEVER.match(t[1]) and t[1] not in self.spec.get('skip', ())]

    def run(self):
        self.open()
        self.save('Main window')
        for name, code in self.spec.get('steps', {}).items():
            try:
                self.app('back()')
                self.app(code)
                time.sleep(self.spec.get('settle', .8))
                self.save(name, 'step')
            except Exception as e:
                print(f'  {self.key}: {name}: {str(e).strip().splitlines()[-1][:200]}')
        left = self.explore() if self.spec.get('depth', 2) else 0
        print(f'{self.key}: {len(self.saved)} screens{f", {left} paths not tried" if left else ""}: {", ".join(self.saved)}')


if __name__ == '__main__':
    out, *keys = sys.argv[1:]
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # leaves the cage in order
    for key in keys:
        with tempfile.TemporaryDirectory(prefix='gsb-') as base, ubuntu(base, inspect=True, size='1920x1200') as d:
            try:
                Crawl(d, key, out).run()
            except Exception as e:
                print(f'{key}: FAILED {str(e).strip()[-500:]}')
