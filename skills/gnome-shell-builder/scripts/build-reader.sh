#!/bin/sh
# Makes read-figma.min.js, the copy that an agent sends, from read-figma.js. Run it after every change. Needs terser.
cd "$(dirname "$0")" && { echo 'async function w(){'; sed '/^const ASK = /d' read-figma.js; echo '}'; } | terser -c -m -f max_line_len=200 | sed '1s/^async function w(){//; $s/}$//' > read-figma.min.js
