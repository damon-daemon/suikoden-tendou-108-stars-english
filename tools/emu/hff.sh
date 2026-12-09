#!/bin/bash
# hff.sh out.png N [SECS] : N slices of fast forward (hotkey F4 on, SECS seconds (0.5 = ~6 days on the
# map), F4 off), a screenshot after each, stitched into a grid (3 per row). Events and talks run through
# by themselves under F4; menus and Yes / No boxes wait.
D=$(cd "$(dirname "$0")/../.." && pwd); S=$(mktemp -d); out=$1; n=$2; fs=()
for i in $(seq 1 "$n"); do
  python3 "$D/tools/emu/xkeys.py" hold F4 150; sleep "${3:-0.5}"
  python3 "$D/tools/emu/xkeys.py" hold F4 150; sleep 0.7
  "$D/tools/emu/hshot.sh" "$S/_s$i.png"; fs+=("$S/_s$i.png")
done
"$D/.venv/bin/python" - "$out" "${fs[@]}" <<'P'
import sys
from PIL import Image
fs=sys.argv[2:]; c=min(3,len(fs)); r=(len(fs)+c-1)//c
im=Image.new('RGB',(320*c,240*r))
for i,f in enumerate(fs): im.paste(Image.open(f).convert('RGB').resize((320,240)),(320*(i%3),240*(i//3)))
im.save(sys.argv[1])
P
