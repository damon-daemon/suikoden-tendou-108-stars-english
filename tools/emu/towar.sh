#!/bin/bash
# towar.sh [rounds] : from build/states/cmd_menu.sav, let the calendar run (time passes by itself on the
# map, 1 day in ~5 s; fast forward = hotkey F4) until the WAR overlay is loaded (overlay id = u32 at
# 0x800deb10: CMD 4, WAR 5; e.g. a neighbours' war that the game offers to show), then save
# build/states/war.sav. X / Z alternate: X answers whatever box is open, Z leaves the unit list or the
# system menu that the presses open on the map. build/towar.png = the latest screenshot.
D=$(cd "$(dirname "$0")" && pwd); R=$(cd "$D/../.." && pwd)
POKE=1 WAIT=3 "$D/restart.sh" "$R/build/states/cmd_menu.sav" >/dev/null 2>&1
"$D/hpress.sh" /dev/null Z w Z w
python3 "$D/xkeys.py" hold F4 150
for i in $(seq 1 ${1:-600}); do
  if python3 "$D/ram.py" read 0x800deb10 4 | grep -q ' 05 00 00 00'; then
    python3 "$D/xkeys.py" hold F4 150
    "$D/hsave.sh" "$R/build/states/war.sav"; echo "WAR overlay after $i rounds"; exit 0
  fi
  timeout 4 tail -f /dev/null
  "$D/hpress.sh" /dev/null X Z
  "$D/hshot.sh" "$R/build/towar.png"
done
python3 "$D/xkeys.py" hold F4 150
echo "no war"; exit 1
