#!/bin/bash
# hseq.sh out.png "keys" "keys" ... : run each key group, screenshot after each, stitch into a grid (3 per row)
D=$(cd "$(dirname "$0")/../.." && pwd); S=$(mktemp -d); out=$1; shift; n=0; fs=()
for g in "$@"; do $D/tools/emu/hpress.sh $S/_s$n.png $g; fs+=($S/_s$n.png); n=$((n+1)); done
$D/.venv/bin/python - "$out" "${fs[@]}" <<'P'
import sys
from PIL import Image
fs=sys.argv[2:]; c=min(3,len(fs)); r=(len(fs)+c-1)//c
im=Image.new('RGB',(320*c,240*r))
for i,f in enumerate(fs): im.paste(Image.open(f).convert('RGB').resize((320,240)),(320*(i%c),240*(i//c)))
im.save(sys.argv[1])
P
