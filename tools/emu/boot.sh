#!/bin/bash
# boot.sh [title|event] : cold boot the English build to the title menu (default) or on to the opening
# event of scenario 1's first hero (Lu Zhishen). States from an older build keep the old exe in RAM, so
# every exe change needs this (~1 min). Start is pressed every 5 s (logo, opening movie, attract loop)
# until the title menu's blue box is on screen.
D=$(cd "$(dirname "$0")" && pwd); R=$(cd "$D/../.." && pwd)
w() { timeout "$1" tail -f /dev/null; }
T=$(mktemp -d)
WAIT=10 "$D/restart.sh"
for i in $(seq 1 30); do
  "$D/hshot.sh" "$T/s.png" >/dev/null
  "$R/.venv/bin/python" - "$T/s.png" <<'P' && break
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGB')
box = [im.getpixel((x, y)) for x in (70, 100, 160, 220, 249) for y in (99, 120, 136)]
sys.exit(0 if all(b > 40 and b > r + 25 and b > g + 25 and r < 45 for r, g, b in box) else 1)
P
  "$D/hpress.sh" /dev/null Return; w 5
done
rm -rf "$T"
[ "$i" = 30 ] && { echo "boot: no title menu"; exit 1; }
[ "${1:-title}" = title ] && exit 0
"$D/hpress.sh" /dev/null X w w X w w X w w w w X w w X; w 12
exit 0
