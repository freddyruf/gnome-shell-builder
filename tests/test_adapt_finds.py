"""tools/adapt.py finds what it promises to find: a check that never complains is worth nothing."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'template/tools'))
import desktop  # noqa: E402
from adapt import DOCK, misfits  # noqa: E402
from surfaces import Surfaces  # noqa: E402


def test_defects_are_listed():
    with desktop.Desktop(size='1366x768', dconf=[DOCK, "dock-position='BOTTOM'"]) as running:
        Surfaces(running)
        # Between two pictures the pointer rests away from the dock, or a name opens above it.
        assert not running.js("await sleep(1500); return Main.uiGroup.get_children().some(a => a.has_style_class_name?.('dash-label') && a.visible)")
        assert misfits(running) == []
        running.js("""const add = (actor, x) => { Main.uiGroup.add_child(actor); actor.set_position(x, 300); };
            add(new St.Button({label: 'Placed for 1920'}), 1800);
            add(new St.Label({text: 'Height for small text', style: 'height: 6px;'}), 100);
            add(new St.Label({text: 'A word that is long in German', style: 'width: 40px;'}), 500); await sleep(300)""")
        assert set(misfits(running)) == {'off the screen: Placed for 1920', 'cut in height: Height for small text', 'less than half can be read: A word that is long in German'}
