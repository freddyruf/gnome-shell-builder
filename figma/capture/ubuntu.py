"""A stock Ubuntu 26.04 desktop, full install, with sample files and no trace of the computer it runs on."""
import math
import os
import shutil
import struct
import subprocess
import sys
import wave
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'template/tools'))
from desktop import Desktop  # noqa: E402

CACHE = Path(os.environ.get('GSB_CACHE', Path.home() / '.cache/gsb'))
if not (CACHE / 'layer').is_dir():
    sys.exit(f'{CACHE} does not have the apps of Ubuntu yet: run figma/capture/fetch.sh first')
BIN = '/home/user/bin'
GRID = '''gnome-language-selector im-config net.nokyan.Resources nm-connection-editor org.freedesktop.IBus.Setup org.gnome.baobab org.gnome.Calculator
org.gnome.Characters org.gnome.clocks org.gnome.DiskUtility org.gnome.font-viewer org.gnome.Logs org.gnome.Loupe org.gnome.Nautilus org.gnome.Papers
org.gnome.Ptyxis org.gnome.seahorse.Application org.gnome.Settings org.gnome.Sysprof org.gnome.TextEditor org.gnome.Yelp update-manager org.gnome.Calendar
org.gnome.DejaDup org.gnome.FileRoller org.gnome.Rhythmbox3 org.gnome.Shotwell org.gnome.Showtime org.gnome.Snapshot org.remmina.Remmina simple-scan
transmission-gtk usb-creator-gtk software-properties-gtk software-properties-drivers org.gnome.Tecla org.gnome.Zenity'''.split()

EVENTS = '''BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Example//EN
{}END:VCALENDAR
'''
EVENT = '''BEGIN:VEVENT
UID:{n}@example
DTSTAMP:20260901T080000Z
DTSTART:{start}
DTEND:{end}
SUMMARY:{title}
END:VEVENT
'''
CPU = '''processor	: {n}
vendor_id	: GenuineExample
cpu family	: 6
model		: 1
model name	: Example CPU 8-Core
cpu MHz		: 3200.000
cache size	: 8192 KB
physical id	: 0
siblings	: 8
core id		: {n}
cpu cores	: 8
flags		: fpu

'''
NOTES = '''Shopping list

Bread, two lemons, coffee beans.
Paint for the kitchen shelf.

Ideas for the weekend

Walk along the river if the weather holds.
Call Grace about the concert tickets.
'''
LOG = [(3, 'kernel', 'usb 1-2: device descriptor read/64, error -71'), (6, 'systemd', 'Started Network Manager.'), (6, 'NetworkManager', 'device (wlp2s0): state change: connected'),
       (4, 'gnome-shell', 'Window manager warning: last_user_time is newer'), (6, 'gdm-password', 'session opened for user user'), (5, 'systemd', 'Reached target Graphical Interface.'),
       (3, 'bluetoothd', 'Failed to set mode: Blocked through rfkill'), (6, 'cupsd', 'Loaded configuration file'), (4, 'kernel', 'ACPI: thermal zone at 62 C'),
       (6, 'org.gnome.Nautilus', 'Connecting to org.freedesktop.Tracker3.Miner.Files')]


def journal(folder):
    """A short system log, so that Logs has something harmless to show."""
    tool = CACHE / 'root/usr/lib/systemd/systemd-journal-remote'
    text = ''.join(f'__REALTIME_TIMESTAMP={1798365600000000 + i * 61_000_000}\n__MONOTONIC_TIMESTAMP={i * 61_000_000}\n_BOOT_ID={"b" * 32}\n_MACHINE_ID={"a" * 32}\n'
                   f'_HOSTNAME=ubuntu\nPRIORITY={p}\nSYSLOG_IDENTIFIER={who}\n_COMM={who[:15]}\n_UID=0\nMESSAGE={what}\n'
                   + ('_TRANSPORT=kernel\n' if who == 'kernel' else '_TRANSPORT=syslog\n') + '\n' for i, (p, who, what) in enumerate(LOG))
    where = folder / ('a' * 32)
    where.mkdir(parents=True, exist_ok=True)
    if tool.exists():
        subprocess.run([tool, '-o', where / 'system.journal', '-'], input=text.encode(), capture_output=True)


def tone(path, title):
    raw = path.with_suffix('.wav')
    with wave.open(str(raw), 'w') as f:
        f.setparams((1, 2, 8000, 0, 'NONE', ''))
        f.writeframes(b''.join(struct.pack('<h', int(6000 * math.sin(i / 12))) for i in range(8000 * 40)))
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', raw, '-metadata', f'title={title}', '-metadata', 'artist=The Examples', '-metadata', 'album=First Album',
                    '-metadata', 'genre=Jazz', path], check=True)
    raw.unlink()


def sample(home):
    """Pictures, music, a video, a document, an archive and a calendar."""
    import cairo
    walls = Path('/usr/share/backgrounds')
    for name, source in (('Bluebells.jpg', 'mendhak-Bluebells_Suspended_In_Time.jpg'), ('Red acer.jpg', 'mendhak-Red_Acer.jpg'), ('Winter triangle.jpg', 'mizuno-as-Winter_Grand_Triangle.jpg'),
                         ('Big dipper.jpg', 'mizuno-as-Big_Dipper.jpg')):
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', walls / source, '-vf', 'scale=1200:-2', home / 'Pictures' / name], check=True)
    pdf = cairo.PDFSurface(str(home / 'Documents/Report.pdf'), 595, 842)
    c = cairo.Context(pdf)
    for page in range(1, 5):
        c.select_font_face('Ubuntu Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        c.set_font_size(26)
        c.move_to(60, 90)
        c.show_text(f'Chapter {page}')
        c.select_font_face('Ubuntu Sans')
        c.set_font_size(12)
        for line in range(32):
            c.move_to(60, 130 + line * 20)
            c.show_text('Sample text for a page that only needs to look like a page of a report.'[:74 - line % 7 * 5])
        c.show_page()
    pdf.finish()
    (home / 'Documents/Notes.txt').write_text(NOTES)
    for title in ('Morning', 'Harbour', 'Slow Train', 'Lantern'):
        tone(home / 'Music' / f'{title}.ogg', title)
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-loop', '1', '-i', home / 'Pictures/Bluebells.jpg', '-t', '65', '-r', '5', '-vf', 'scale=1280:720', '-c:v', 'libvpx',
                    '-b:v', '300k', home / 'Videos/Walk.webm'], check=True)
    with zipfile.ZipFile(home / 'Downloads/photos.zip', 'w') as z:
        for photo in (home / 'Pictures').glob('*.jpg'):
            z.write(photo, f'photos/{photo.name}')
        z.write(home / 'Documents/Report.pdf', 'Report.pdf')
    calendar = home / '.local/share/evolution/calendar/system'
    calendar.mkdir(parents=True, exist_ok=True)
    plan = [('01', '09', 'Team meeting'), ('03', '12', 'Lunch with Grace'), ('08', '15', 'Dentist'), ('10', '10', 'Design review'), ('15', '09', 'Team meeting'),
            ('17', '18', 'Concert'), ('22', '11', 'Call the bank'), ('23', '16', 'Pack for the trip'), ('28', '10', 'Quarterly plan'), ('28', '14', 'Coffee with Alan'), ('30', '20', 'Dinner')]
    (calendar / 'calendar.ics').write_text(EVENTS.format(''.join(
        EVENT.format(n=i, title=t, start=f'202612{d}T{h}0000', end=f'202612{d}T{int(h) + 1:02d}0000') for i, (d, h, t) in enumerate(plan))))


def ubuntu(base, dconf=(), icons=False, **more):
    """Opens the desktop. `icons` keeps the desktop icons, which most captures do not need."""
    base = Path(base)
    home, side = base / 'home', base / 'side'
    side.mkdir(parents=True, exist_ok=True)
    if not (side / 'done').exists():
        files = CACHE / 'sample'
        if not files.exists():
            for folder in ('Pictures', 'Documents', 'Music', 'Videos', 'Downloads', 'bin'):
                (files / folder).mkdir(parents=True, exist_ok=True)
            sample(files)
        shutil.copytree(files, home, dirs_exist_ok=True)
        journal(side / 'journal')
        # Programs with an AppArmor profile lose the inspector: a copy elsewhere has no profile.
        for name, source in (('papers', '/usr/bin/papers'), ('transmission-gtk', CACHE / 'root/usr/bin/transmission-gtk')):
            shutil.copy(source, home / 'bin' / name)
        (home / 'bin/systemd-run').write_text('#!/bin/sh\nwhile [ $# -gt 0 ]; do case "$1" in --) shift; break;; -*) shift;; *) break;; esac; done\nexec "$@"\n')
        (home / 'bin/systemd-run').chmod(0o755)
        (side / 'cpuinfo').write_text(''.join(CPU.format(n=n) for n in range(8)))
        (side / 'machine-id').write_text('a' * 32 + '\n')
        shown = side / 'applications'
        shown.mkdir(exist_ok=True)
        for folder in (Path('/usr/share/applications'), CACHE / 'root/usr/share/applications'):
            for name in GRID + [p.stem for p in folder.glob('gnome-*-panel.desktop')]:
                if (folder / f'{name}.desktop').exists():
                    shutil.copy(folder / f'{name}.desktop', shown)
        for name, title, icon in (('thunderbird_thunderbird', 'Thunderbird', 'thunderbird'), ('firefox_firefox', 'Web Browser', 'web-browser'),
                                  ('snap-store_snap-store', 'App Center', 'snap-store'), ('libreoffice-writer', 'LibreOffice Writer', 'libreoffice-writer'),
                                  ('libreoffice-calc', 'LibreOffice Calc', 'libreoffice-calc'), ('libreoffice-impress', 'LibreOffice Impress', 'libreoffice-impress'),
                                  ('firmware-updater_firmware-updater', 'Firmware Updater', 'firmware-updater'),
                                  ('desktop-security-center_desktop-security-center', 'Security Center', 'desktop-security-center')):
            (shown / f'{name}.desktop').write_text(f'[Desktop Entry]\nType=Application\nName={title}\nIcon={icon}\nExec=true\n')
        subprocess.run(['update-desktop-database', shown], check=False)
        (side / 'done').touch()
    (side / 'empty').mkdir(exist_ok=True)
    layers = [CACHE / 'root/usr', CACHE / 'layer']
    binds = [(side / 'applications', '/usr/share/applications'), (side / 'cpuinfo', '/proc/cpuinfo'), (side / 'machine-id', '/etc/machine-id'),
             (side / 'journal', '/var/log/journal'), (side / 'empty', '/run/log'), (side / 'empty', '/var/lib/snapd/desktop'), (side / 'empty', '/usr/local/share')]
    off = [] if icons else ["disabled-extensions=['ding@rastersoft.com']"]
    env = {'PATH': f'{BIN}:/usr/bin:/bin:/usr/sbin:/usr/games', 'WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS': '1', 'LANG': 'en_US.UTF-8', 'TERM': 'xterm-256color', **more.pop('env', {})}
    return Desktop(base, dconf=['[org/gnome/shell]', *off, *dconf], usr_layers=[p for p in layers if p.exists()], binds=binds, env=env, **more)
