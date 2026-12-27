"""The hidden desktop has the devices the README promises: without them a menu is photographed with parts missing."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'template/tools'))
import desktop  # noqa: E402
from surfaces import Surfaces  # noqa: E402


def test_quick_settings_are_complete():
    with desktop.Desktop() as running:
        Surfaces(running).open('quick-settings')
        sound, apps = running.js('''const quick = Main.panel.statusArea.quickSettings;
            return [quick._volumeOutput._output.visible, quick._backgroundApps.quickSettingsItems[0].title]''')
    assert sound and apps == '2 Background Apps'
