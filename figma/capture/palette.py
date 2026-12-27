"""Reads every named colour of Ubuntu's GTK 4 style, light and dark, by painting it and looking at the result."""
NAMES = '''window-bg window-fg view-bg view-fg headerbar-bg headerbar-fg headerbar-border headerbar-shade headerbar-darker-shade headerbar-backdrop
sidebar-bg sidebar-fg sidebar-backdrop sidebar-border sidebar-shade secondary-sidebar-bg secondary-sidebar-fg secondary-sidebar-border card-bg card-fg card-shade
dialog-bg dialog-fg popover-bg popover-fg popover-shade overview-bg overview-fg thumbnail-bg thumbnail-fg active-toggle-bg active-toggle-fg shade scrollbar-outline
accent-bg accent-fg accent destructive-bg destructive-fg destructive success-bg success-fg success warning-bg warning-fg warning error-bg error-fg error'''.split()

APP = '''
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gtk
app = Adw.Application(application_id='org.gnomeshellbuilder.Gallery')
def up(app):
    w = Adw.ApplicationWindow(application=app, default_width=1000, default_height=800)
    w.box = Gtk.Box(orientation=1, spacing=12, margin_top=24, margin_bottom=24, margin_start=24, margin_end=24, halign=1, valign=1)
    w.set_content(w.box)
    w.present()
app.connect('activate', up)
app.run()
'''


def palette(app):
    app('''import gi
gi.require_version('Adw', '1')
from gi.repository import Adw
provider = Gtk.CssProvider()
provider.load_from_string(''.join(f'.probe-{n} {{ background: var(--{n}-color); min-width: 10px; min-height: 10px }}' for n in %r))
Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider, 900)
probe = Gtk.Box()
for n in %r:
    probe.append(Gtk.Box(css_classes=[f'probe-{n}']))
windows()[0].get_content().append(probe)''' % (NAMES, NAMES))
    light, dark = app('both(probe)')
    app('probe.get_parent().remove(probe)')

    def color(kid):
        fills = [p for p in kid.get('paint', []) if p['k'] == 'fill']
        return fills[0]['color'] if fills else '#00000000'
    return {n: [color(a), color(b)] for n, a, b in zip(NAMES, light['kids'], dark['kids'])}
