#!/bin/sh
# Downloads the apps of the full Ubuntu 26.04 install that are missing here and unpacks them in a cache.
# Nothing gets installed: ubuntu.py lays these folders over /usr inside the cage.
set -eu
cache=${GSB_CACHE:-$HOME/.cache/gsb}
apps="gnome-calendar showtime gnome-snapshot simple-scan rhythmbox shotwell transmission-gtk remmina remmina-plugin-rdp remmina-plugin-vnc
      deja-dup usb-creator-gtk file-roller gstreamer1.0-libcamera software-properties-gtk systemd-journal-remote"
mkdir -p "$cache/debs" "$cache/root" "$cache/layer/share/glib-2.0/schemas"
cd "$cache/debs"
# shellcheck disable=SC2086
apt-get install --print-uris -y --no-install-recommends $apps | sed -n "s/^'\([^']*\)' \([^ ]*\) .*/\1/p" | xargs -r -P 6 -n 4 curl -sfL --remote-name-all
for deb in *.deb; do
    [ -e "$deb" ] || continue
    wanted=$(apt-cache show "$(dpkg-deb -f "$deb" Package)=$(dpkg-deb -f "$deb" Version)" | sed -n 's/^SHA256: //p' | head -1)
    [ "$wanted" = "$(sha256sum "$deb" | cut -d' ' -f1)" ] || { echo "Wrong checksum: $deb" >&2; exit 1; }
    dpkg-deb -x "$deb" "$cache/root"
done
schemas=$(mktemp -d)
cp /usr/share/glib-2.0/schemas/*.xml /usr/share/glib-2.0/schemas/*.override "$cache"/root/usr/share/glib-2.0/schemas/*.xml "$schemas/"
glib-compile-schemas --targetdir="$cache/layer/share/glib-2.0/schemas" "$schemas"
rm -r "$schemas"
# Thunderbird is a snap: only its icon is needed.
mkdir -p "$cache/snaps"
cd "$cache/snaps"
snap download thunderbird --basename=thunderbird
unsquashfs -q -n -f -d thunderbird thunderbird.snap meta/gui
rm thunderbird.snap
