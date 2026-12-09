"""Where a headerless graphics file sits in VRAM: vrmap.py STATE.sav FILE [min words]

Matches every VRAM row against the file (runs of >= min halfwords, default 12) and merges runs of
consecutive rows into rects: "x y w h  file offset  row pitch" (pitch = bytes from row to row in the
file; 2 * w = a plain w x h image). Run it on a state where the file's graphics are on screen.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'emu'))
import vram


def runs(vr, d, index, y, minw):
    row = vr[y * 2048:(y + 1) * 2048]
    x, out = 0, []
    while x <= 1024 - minw:
        key = row[2 * x:2 * x + 2 * minw]
        if key.count(key[:2]) * 2 == len(key):          # flat colour: no information
            x += 1
            continue
        best = (0, None)
        for i in index.get(key, ()):
            m = 2 * minw
            while 2 * x + m < 2048 and i + m < len(d) and row[2 * x + m] == d[i + m]:
                m += 1
            if m > best[0]:
                best = (m, i)
        if best[1] is None:
            x += 1
            continue
        out.append((x, best[0] // 2, best[1]))
        x += best[0] // 2
    return out


def rects(vr, d, minw=12):
    index = {}
    for i in range(0, len(d) - 2 * minw, 2):
        index.setdefault(d[i:i + 2 * minw], []).append(i)
    open_, done = {}, []                                 # (x, w) -> [y0, h, off0, pitch, last off]
    for y in range(512):
        seen = set()
        for x, w, off in runs(vr, d, index, y, minw):
            r = open_.get((x, w))
            if r and r[0] + r[1] == y and (r[3] is None or off - r[4] == r[3]) and off > r[4]:
                r[3] = off - r[4]; r[4] = off; r[1] += 1
            else:
                if r:
                    done.append((x, w, r))
                open_[(x, w)] = [y, 1, off, None, off]
            seen.add((x, w))
        for k in [k for k in open_ if k not in seen]:
            done.append((k[0], k[1], open_.pop(k)))
    done += [(k[0], k[1], r) for k, r in open_.items()]
    return sorted((r[2], x, r[0], w, r[1], r[3]) for x, w, r in done)


if __name__ == '__main__':
    vr = vram.load(sys.argv[1])
    d = open(sys.argv[2], 'rb').read()
    for off, x, y, w, h, pitch in rects(vr, d, int(sys.argv[3]) if len(sys.argv) > 3 else 12):
        if h > 1:
            print('x %4d y %3d w %3d h %3d  file %#07x  pitch %s' % (x, y, w, h, off, pitch))
