#!/bin/bash
# tomenu.sh [go] : cold boot -> new game (scenario 1, Lu Zhishen) -> through the opening event -> raise the
# flag at Wanzhou -> the journey's random events -> the command menu of the first turn (~8 min).
# Saves build/states/cmd_menu.sav. "go" = no boot: carry on from wherever the running game is.
# The fort selection map's hot spot is hard to steer, so while the map's cursor object exists (0x80105368)
# its position 0x80105370 is written through GDB before every press. The end is the command menu itself:
# the menu globals 0x800af5f8 (w 15, h 12, pitch 7, cols 2 = CMD 0x800fba0c); the number of presses on the
# journey depends on its random events.
D=$(cd "$(dirname "$0")" && pwd); R=$(cd "$D/../.." && pwd)
[ "$1" = go ] || "$D/boot.sh" event || exit 1
for i in $(seq 1 300); do
  if python3 "$D/ram.py" read 0x800af5f8 16 | grep -q '0f 00 00 00 0c 00 00 00 07 00 00 00 02 00 00 00'; then
    "$D/hsave.sh" "$R/build/states/cmd_menu.sav"; echo "command menu after $i presses"; exit 0
  fi
  if python3 "$D/ram.py" read 0x80105368 8 | grep -q 'b4 04 04 80 68 53 10 80'; then
    python3 "$D/gdbmem.py" write 0x80105370 54006800 >/dev/null
  fi
  "$D/hpress.sh" /dev/null X w w
done
echo "no command menu"; exit 1
