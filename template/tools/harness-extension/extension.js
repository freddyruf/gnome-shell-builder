// Test only. One D-Bus method, Run(code), executes JavaScript inside the Shell and waits for its result.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import {describe} from './describe.js';

const FACE = `<node><interface name="org.gnomeshellbuilder.Harness">
  <method name="Run"><arg type="s" direction="in"/><arg type="s" direction="out"/></method></interface></node>`;
const AsyncFunction = (async () => {}).constructor;

const sleep = ms => new Promise(done => GLib.timeout_add_once(GLib.PRIORITY_DEFAULT, ms, done));

async function until(test, ms = 6000) {
    for (let waited = 0; waited < ms; waited += 50) {
        const value = await test();
        if (value)
            return value;
        await sleep(50);
    }
    throw new Error(`timed out: ${test}`);
}

async function shot(path, pointer = false) {
    const stream = Gio.File.new_for_path(path).replace(null, false, Gio.FileCreateFlags.NONE, null);
    const camera = new Shell.Screenshot(), {width, height} = global.stage;
    if (Main.sessionMode.isLocked)
        await camera.screenshot_area(0, 0, width, height, stream);
    else
        await camera.screenshot(pointer, stream);
    stream.close(null);
}

class Input {
    constructor() {
        const seat = Clutter.get_default_backend().get_default_seat();
        this._mouse = seat.create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
        this._keys = seat.create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
    }

    get _now() {
        return GLib.get_monotonic_time();
    }

    async move(x, y) {
        // Two steps: a widget only notices the pointer when it moves over it.
        this._mouse.notify_absolute_motion(this._now, x - 1, y - 1);
        await sleep(20);
        this._mouse.notify_absolute_motion(this._now, x, y);
        await sleep(60);
    }

    async click(x, y, button = Clutter.BUTTON_PRIMARY) {
        await this.move(x, y);
        this._mouse.notify_button(this._now, button, Clutter.ButtonState.PRESSED);
        await sleep(40);
        this._mouse.notify_button(this._now, button, Clutter.ButtonState.RELEASED);
        await sleep(120);
    }

    async drag(x1, y1, x2, y2, drop = true) {
        await this.move(x1, y1);
        this._mouse.notify_button(this._now, Clutter.BUTTON_PRIMARY, Clutter.ButtonState.PRESSED);
        for (let i = 1; i <= 12; i++) {
            this._mouse.notify_absolute_motion(this._now, x1 + (x2 - x1) * i / 12, y1 + (y2 - y1) * i / 12);
            await sleep(16);
        }
        if (drop)
            this._mouse.notify_button(this._now, Clutter.BUTTON_PRIMARY, Clutter.ButtonState.RELEASED);
        await sleep(120);
    }

    // "Super+a", "Escape", "Control+Alt+Tab": names are those of Clutter.KEY_*, without _L.
    async key(combo, hold = 0) {
        const codes = combo.split('+').map(n => Clutter[`KEY_${{Super: 'Super_L', Control: 'Control_L', Alt: 'Alt_L', Shift: 'Shift_L'}[n] ?? n}`]);
        codes.forEach(c => this._keys.notify_keyval(this._now, c, Clutter.KeyState.PRESSED));
        await sleep(40);
        if (hold)
            await sleep(hold);
        codes.reverse().forEach(c => this._keys.notify_keyval(this._now, c, Clutter.KeyState.RELEASED));
        await sleep(120);
    }

    async type(text) {
        for (const c of text) {
            const code = Clutter.unicode_to_keysym(c.codePointAt(0));
            this._keys.notify_keyval(this._now, code, Clutter.KeyState.PRESSED);
            this._keys.notify_keyval(this._now, code, Clutter.KeyState.RELEASED);
            await sleep(12);
        }
        await sleep(120);
    }
}

function find(test, from = global.stage) {
    const word = typeof test === 'string' && test.replace(/^[.#]/, '');
    const hit = word ? a => a.name === word || a.has_style_class_name?.(word) : test;
    if (hit(from))
        return from;
    for (const child of from.get_children()) {
        const found = find(hit, child);
        if (found)
            return found;
    }
    return null;
}

export default class Harness {
    enable() {
        this.input ??= new Input();
        const tools = {Main, Clutter, Gio, GLib, GObject, Meta, Shell, St, sleep, until, shot, find, describe, input: this.input,
            load: path => import(`resource:///org/gnome/shell/${path}.js`)};
        this._object ??= Gio.DBusExportedObject.wrapJSObject(FACE, {
            async RunAsync([code], call) {
                try {
                    const value = await new AsyncFunction(...Object.keys(tools), code)(...Object.values(tools));
                    call.return_value(new GLib.Variant('(s)', [JSON.stringify(value ?? null)]));
                } catch (e) {
                    call.return_dbus_error('org.gnomeshellbuilder.Error', `${e}\n${e?.stack ?? ''}`);
                }
            },
        });
        if (!this._name) {
            this._object.export(Gio.DBus.session, '/org/gnomeshellbuilder/Harness');
            this._name = Gio.bus_own_name(Gio.BusType.SESSION, 'org.gnomeshellbuilder.Harness', Gio.BusNameOwnerFlags.NONE, null, null, null);
        }
    }

    disable() {
        // Stays reachable across session modes (lock screen): the cage closes it.
    }
}
