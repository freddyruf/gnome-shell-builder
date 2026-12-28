"""A cage for running a desktop nobody can see.

Everything started here gets its own home, buses, fake hardware and fake user name. It cannot reach /home, /media, /mnt,
the network, the audio or the services of your real session. It reads the rest of the system and can change none of it,
and nothing survives when it closes. It is for trying your own design, not for running programs you do not trust."""
import os
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
UID = os.getuid()
HOME, RUN = '/home/user', f'/run/user/{UID}'
USER, REAL_NAME, HOST = 'user', 'Ada Example', 'ubuntu'

BOOT = f'''
set -e
export DBUS_SESSION_BUS_ADDRESS=unix:path={RUN}/bus DBUS_SYSTEM_BUS_ADDRESS=unix:path={RUN}/system_bus
LD_PRELOAD=$GSB_PRELOAD dbus-daemon --session --nopidfile --fork --address=$DBUS_SESSION_BUS_ADDRESS
dbus-daemon --config-file={RUN}/system.conf --nopidfile --fork --address=$DBUS_SYSTEM_BUS_ADDRESS
python3 /tmp/harness/fakes.py {RUN}/fakes.jsonl {RUN}/fakes-ready > {RUN}/fakes.txt 2>&1 &
n=0; while [ ! -e {RUN}/fakes-ready ] && [ $n -lt 100 ]; do sleep .1; n=$((n+1)); done
[ -e {RUN}/fakes-ready ] || {{ cat {RUN}/fakes.txt >&2; exit 1; }}
for part in pipewire wireplumber pipewire-pulse; do $part >> {RUN}/audio.txt 2>&1 & sleep .3; done
exec "$@"
'''

# A bus that starts nothing by itself: only the fakes answer.
SYSTEM_BUS = '''<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN" "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig><type>system</type><auth>EXTERNAL</auth><listen>unix:tmpdir=/tmp</listen>
<policy context="default"><allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/><allow user="*"/></policy></busconfig>
'''


# Speakers, headphones and a microphone that exist only in the cage.
AUDIO = 'context.objects = [' + ''.join(f"""
    {{ factory = adapter args = {{ factory.name = support.null-audio-sink node.name = "{name}" node.description = "{title}"
       media.class = "{kind}" device.icon-name = "{icon}" audio.position = [ FL FR ] monitor.channel-volumes = true priority.session = {rank} }} }}"""
    for name, title, kind, icon, rank in (('speakers', 'Speakers', 'Audio/Sink', 'audio-speakers', 1200), ('headphones', 'Headphones', 'Audio/Sink', 'audio-headphones', 900),
                                          ('microphone', 'Microphone', 'Audio/Source/Virtual', 'audio-input-microphone', 1200))) + '\n]\n'


def sample_home(home):
    """A few believable files, so that file managers and search have something to show."""
    files = {'Documents': ['Budget 2026.csv', 'Meeting notes.md', 'Travel plan.txt'], 'Downloads': ['invoice.txt', 'photos.zip'],
             'Pictures': [], 'Music': [], 'Videos': [], 'Public': [], 'Templates': [], 'Desktop': [], 'Projects': ['README.md', 'main.py']}
    for folder, names in files.items():
        (home / folder).mkdir(parents=True, exist_ok=True)
        for name in names:
            (home / folder / name).write_text(f'{name}\n\nSample content.\n')
    (home / '.config/pipewire/pipewire.conf.d').mkdir(parents=True, exist_ok=True)
    (home / '.config/pipewire/pipewire.conf.d/devices.conf').write_text(AUDIO)
    (home / '.config/user-dirs.dirs').write_text(''.join(
        f'XDG_{key}_DIR="$HOME/{folder}"\n' for key, folder in (
            ('DESKTOP', 'Desktop'), ('DOWNLOAD', 'Downloads'), ('TEMPLATES', 'Templates'), ('PUBLICSHARE', 'Public'),
            ('DOCUMENTS', 'Documents'), ('MUSIC', 'Music'), ('PICTURES', 'Pictures'), ('VIDEOS', 'Videos'))))


def prepare(base, dconf=()):
    """Creates the private home and runtime folder under `base`. `dconf` holds keyfile lines."""
    base = Path(base).resolve()
    home, run = base / 'home', base / 'run'
    sample_home(home)
    shutil.rmtree(run, ignore_errors=True)
    run.mkdir(mode=0o700)
    (run / 'system.conf').write_text(SYSTEM_BUS)
    (base / 'passwd').write_text(f'root:x:0:0:root:/root:/bin/bash\n{USER}:x:{UID}:{UID}:{REAL_NAME},,,:{HOME}:/bin/bash\n')
    (base / 'group').write_text(f'root:x:0:\n{USER}:x:{UID}:\n')
    (base / 'hostname').write_text(HOST + '\n')
    source = base / 'dconf'
    source.mkdir(exist_ok=True)
    (source / 'values').write_text('\n'.join(dconf) + '\n')
    (home / '.config/dconf').mkdir(parents=True, exist_ok=True)
    subprocess.run(['dconf', 'compile', str(home / '.config/dconf/user'), str(source)], check=True)
    return base


def command(base, inner, env=(), read_only=(), binds=(), usr_layers=()):
    """The bwrap command line that runs `inner` in the cage.

    read_only: host paths visible as they are; binds: (host, inside) pairs; usr_layers: folders laid over /usr."""
    base = Path(base).resolve()
    args = ['bwrap', '--die-with-parent', '--unshare-pid', '--unshare-net', '--unshare-uts', '--hostname', HOST,
            '--ro-bind', '/', '/', '--dev', '/dev', '--dev-bind-try', '/dev/dri', '/dev/dri', '--proc', '/proc']
    if usr_layers:
        args += ['--overlay-src', '/usr', *(x for layer in usr_layers for x in ('--overlay-src', str(layer))), '--ro-overlay', '/usr']
    # Without /sys/kernel/security the private bus does not ask AppArmor, which refuses it in the cage.
    for hidden in ('/home', '/tmp', '/run', '/media', '/mnt', '/sys/kernel/security', '/sys/class/sound'):
        args += ['--tmpfs', hidden]
    args += ['--dir', '/run/systemd/seats']  # without it the Shell believes that nothing can lock the screen
    args += ['--bind', str(base / 'home'), HOME, '--bind', str(base / 'run'), RUN, '--ro-bind', str(HERE), '/tmp/harness']
    for name in ('passwd', 'group', 'hostname'):
        args += ['--ro-bind', str(base / name), f'/etc/{name}']
    for path in read_only:
        args += ['--ro-bind', str(path), str(path)]
    for outside, inside in binds:
        args += ['--ro-bind', str(outside), str(inside)]
    args += ['--clearenv']
    inherited = {k: os.environ[k] for k in ('PATH',) if k in os.environ}
    values = {**inherited, 'HOME': HOME, 'USER': USER, 'LOGNAME': USER, 'SHELL': '/bin/bash', 'XDG_RUNTIME_DIR': RUN, 'LANG': 'C.UTF-8',
              'LANGUAGE': 'en', 'TZ': 'Europe/London', 'XDG_SESSION_TYPE': 'wayland', 'XDG_CURRENT_DESKTOP': 'ubuntu:GNOME',
              'XDG_SESSION_DESKTOP': 'ubuntu', 'DESKTOP_SESSION': 'ubuntu', 'GNOME_SHELL_SESSION_MODE': 'ubuntu',
              'XDG_DATA_DIRS': '/usr/share/ubuntu:/usr/share/gnome:/usr/local/share:/usr/share', **dict(env)}
    for key, value in values.items():
        args += ['--setenv', key, str(value)]
    return [*args, '--chdir', HOME, '--', 'sh', '-c', BOOT, 'boot', *inner]


def missing():
    """Programs the harness needs and does not find."""
    return [p for p in ('bwrap', 'dconf', 'dbus-daemon', 'gnome-shell', 'glib-compile-schemas') if not shutil.which(p)]
