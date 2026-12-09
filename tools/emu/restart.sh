#!/bin/bash
# restart.sh [state.sav] : stop this project's emulator and boot the English build (optionally
# from a state). CUE=path boots another image (e.g. the clean suikoden.cue). WAIT=seconds.
# POKE=1: write this build's exe code + FONT.DAT into RAM 3 s after it starts (tools/emu/poke.py), so a
# state from an older build runs the current exe / strings (graphics in VRAM stay old).
D=$(cd "$(dirname "$0")" && pwd); R=$(cd "$D/../.." && pwd)
"$D/headless.sh" stop; timeout 2 tail -f /dev/null
"$D/headless.sh" "${CUE:-$R/build/suikoden_en.cue}" ${1:+"$1"}
for i in $(seq 1 40); do python3 "$D/xkeys.py" pid >/dev/null 2>&1 && break; timeout 0.5 tail -f /dev/null; done
if [ -n "$POKE" ]; then timeout 3 tail -f /dev/null; python3 "$D/poke.py"; fi
timeout ${WAIT:-10} tail -f /dev/null
