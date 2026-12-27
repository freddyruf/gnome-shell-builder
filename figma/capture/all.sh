#!/bin/bash
# Captures every app, one at a time and at the lowest priority. It waits while the computer is short of memory and skips what is already done.
# Usage: all.sh out-folder [app…]
cd "$(dirname "$0")" && out=$1 && shift
[ $# = 0 ] && set -- $(python3 -c 'from apps import APPS; print(*APPS)')
for app; do
    [ -e "$out/$app/done" ] && continue
    while [ "$(awk '/MemAvailable/ {print int($2 / 1024)}' /proc/meminfo)" -lt "${GSB_MEMORY:-2000}" ]; do sleep 20; done
    flock "$XDG_RUNTIME_DIR/gnome-shell-builder" true  # another test is running: wait here, where the time limit does not count
    rm -rf "${out:?}/$app"
    nice -n 19 timeout 210 python3 -u crawl.py "$out" "$app" && touch "$out/$app/done"
done
