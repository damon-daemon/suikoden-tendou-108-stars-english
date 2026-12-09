"""warauto.py OUTDIR [TURNS] : play our own battle hands-off (put the hero on Auto first: unit menu,
right column, 4th) and keep a screenshot of everything that is not the idle map.

Each step waits for a still screen and looks at it (the panels move with the cursor, so the words are
searched: tools/emu/tpl/*.png = white-pixel masks):
  army menu ("End Turn")              -> X
  idle map (date panel "Turn", alone) -> Z (opens the army menu; X here would open the unit panel)
  anything else                       -> saved to OUTDIR/NNN.png, X; Z if X changed nothing
Frames are also kept while the screen moves (fights), whenever their text changes.
"""
import os, subprocess, sys, time
from PIL import Image, ImageChops

D = os.path.dirname(os.path.abspath(__file__))
out = sys.argv[1]; turns = int(sys.argv[2]) if len(sys.argv) > 2 else 10
os.makedirs(out, exist_ok=True)
n = len([f for f in os.listdir(out) if f[0] != '_'])


def shot():
    p = os.path.join(out, '_cur.png')
    subprocess.run([D + '/hshot.sh', p], capture_output=True)
    return Image.open(p).convert('RGB')


def press(*k):
    subprocess.run([D + '/hpress.sh', '/dev/null', *k])


def rows(im):
    """white mask (all channels > 200) as one int per row, bit x = pixel x"""
    w, h = im.size; px = im.tobytes(); r = []
    for y in range(h):
        v = 0; o = y * w * 3
        for x in range(w):
            if px[o] > 200 and px[o + 1] > 200 and px[o + 2] > 200: v |= 1 << x
            o += 3
        r.append(v)
    return r


def load(name):
    im = Image.open(os.path.join(D, 'tpl', name + '.png')).convert('RGB')
    return rows(im), im.size[0]


TPL = {k: load(k) for k in ('endturn', 'turn')}


def find(r, name):
    """the screenshots blend rows a little differently from place to place: the two middle rows of the
    word must match exactly, the others may differ in a few pixels"""
    t, w = TPL[name]; mask = (1 << w) - 1; m = len(t) // 2
    for y in range(len(r) - len(t) + 1):
        a, b = r[y + m], r[y + m + 1]
        if not a: continue
        for x in range(320 - w + 1):
            if (a >> x) & mask == t[m] and (b >> x) & mask == t[m + 1] and \
               sum(bin(((r[y + i] >> x) & mask) ^ t[i]).count('1') for i in range(len(t))) <= w:
                return x, y
    return None


def diff(a, b):
    return sum(ImageChops.difference(a.convert('L'), b.convert('L')).point(lambda v: v > 24 and 1).histogram()[1:])


def keep(im, r=None):
    """save a frame whose text (white mask) differs from the last one kept"""
    global n, kept
    r = r or rows(im)
    if kept is None or sum(bin(a ^ b).count('1') for a, b in zip(r, kept)) > 120:
        im.save(os.path.join(out, '%03d.png' % n)); n += 1; kept = r


def still():
    """wait for a still screen; frames passed on the way (fights, short messages) are kept too"""
    a = shot()
    for _ in range(60):
        time.sleep(0.3)
        b = shot()
        if diff(a, b) < 40: return b
        keep(b)
        a = b
    return a


done = 0; kept = None
while done < turns:
    im = still(); r = rows(im)
    if find(r, 'endturn'):
        press('X'); done += 1; print('turn ended', done, flush=True); time.sleep(1.5); continue
    if find(r, 'turn'):
        press('Z', 'w'); continue
    keep(im, r)
    press('X', 'w')
    if diff(shot(), im) < 40: press('Z', 'w')
