#!/bin/sh
# send.sh job.png… < upload addresses, one per line. Uploads the jobs and prints the image hashes to put in bootstrap.js.
for f in "$@"; do
  read -r url
  curl -sS -F "file=@$f;type=image/png" "$url" | python3 -c 'import json, sys; r = json.load(sys.stdin); print(sys.argv[1], r.get("imageHash") or r, r.get("placedOnNodeId"))' "$(basename "$f")"
done
