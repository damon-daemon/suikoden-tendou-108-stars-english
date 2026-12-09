#!/bin/bash
# hffev.sh out.png [MAX [FINE [SECS]]] : fast forward to the next event and show it. Before each slice
# (SECS of F4, default 0.4) the state is quick-saved; when more than 10 % of the frame changes, the
# slice is undone (F1) and FINE (default 12) slices of 0.08 s follow, a frame after each (grid in
# out.png). A season change on the map also counts as an event. Exit 1 = nothing in MAX (40) slices.
D=$(cd "$(dirname "$0")" && pwd); R=$(cd "$D/../.." && pwd); S=$(mktemp -d)
"$D/hshot.sh" "$S/p.png"
for i in $(seq 1 "${2:-40}"); do
  "$D/hsave.sh" "$S/q.sav"
  python3 "$D/xkeys.py" hold F4 150; sleep "${4:-0.4}"; python3 "$D/xkeys.py" hold F4 150; sleep 0.7
  "$D/hshot.sh" "$S/c.png"
  if "$R/.venv/bin/python" - "$S/p.png" "$S/c.png" <<'P'
import sys
from PIL import Image, ImageChops
a, b = (Image.open(f).convert('RGB').resize((320, 240)) for f in sys.argv[1:3])
d = ImageChops.difference(a, b).convert('L').point(lambda v: 255 if v > 24 else 0)
sys.exit(0 if d.histogram()[255] > 7680 else 1)
P
  then
    "$D/hpress.sh" /dev/null F1 w w
    echo "event in slice $i"; exec "$D/hff.sh" "$1" "${3:-12}" 0.08
  fi
  mv "$S/c.png" "$S/p.png"
done
echo "no event"; exit 1
