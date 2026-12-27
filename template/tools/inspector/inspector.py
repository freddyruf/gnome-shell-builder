"""Runs inside the inspected program (see preload.c). Executes Python sent over a socket, on the program's own main loop."""
import json
import os
import sys
import traceback

import gi

VERSION = '4.0' if any('libgtk-4.so' in line for line in open('/proc/self/maps')) else '3.0'
gi.require_version('Gtk', VERSION)
gi.require_version('Gdk', VERSION)
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

sys.path.insert(0, '/tmp/harness/inspector')
tools = __import__('gtk4' if VERSION == '4.0' else 'gtk3')
scope = {'Gtk': Gtk, 'Gdk': Gdk, 'Gio': Gio, 'GLib': GLib, **{k: v for k, v in vars(tools).items() if not k.startswith('_')}}


def answer(stream, task, connection):
    line, _ = stream.read_line_finish_utf8(task)
    if line is None:
        return
    try:
        code = json.loads(line)
        try:
            value = eval(compile(code, 'command', 'eval'), scope)
        except SyntaxError:
            scope['result'] = None
            exec(compile(code, 'command', 'exec'), scope)
            value = scope['result']
        reply = {'value': value}
    except Exception:
        reply = {'error': traceback.format_exc()}
    connection.get_output_stream().write_all((json.dumps(reply, default=str) + '\n').encode(), None)
    stream.read_line_async(0, None, answer, connection)


def connected(_service, connection, _source):
    stream = Gio.DataInputStream.new(connection.get_input_stream())
    alive.append((connection, stream))
    stream.read_line_async(0, None, answer, connection)
    return True


alive = []
if not getattr(sys, '_gsb_inspector', None):
    sys._gsb_inspector = service = Gio.SocketService()
    path = os.path.join(GLib.get_user_runtime_dir(), 'inspect', f'{os.getpid()}.sock')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    service.add_address(Gio.UnixSocketAddress.new(path), Gio.SocketType.STREAM, Gio.SocketProtocol.DEFAULT, None)
    service.connect('incoming', connected)
    service.start()
    os.environ.pop('LD_PRELOAD', None)
