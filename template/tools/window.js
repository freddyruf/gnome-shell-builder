// A plain window for tests: gjs -m window.js app-id title
import Adw from 'gi://Adw?version=1';
import Gio from 'gi://Gio';
import Gtk from 'gi://Gtk?version=4.0';

const [id, title] = ARGV;
const app = new Adw.Application({application_id: id, flags: Gio.ApplicationFlags.NON_UNIQUE});
app.connect('activate', () => {
    const view = new Adw.ToolbarView({content: new Gtk.TextView({left_margin: 12, top_margin: 12})});
    view.add_top_bar(new Adw.HeaderBar());
    view.content.buffer.text = 'Bread, two lemons, coffee beans.';
    new Adw.ApplicationWindow({application: app, title, content: view, default_width: 860, default_height: 560}).present();
});
app.run([]);
