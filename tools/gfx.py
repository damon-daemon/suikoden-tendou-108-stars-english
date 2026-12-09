"""Graphics redrawn in English at build time.

GRP/GRP.BIN (4bpp, no header): the icon strip at 0x960 = 404 VRAM words x 16 rows (row pitch 808 B), icon n =
16 x 16 px at x 16 n, low nibble = left pixel. The kanji icons are plates: border 9 (left / bottom) and 5
(top / right), fill c, ink f or 1 with antialias shades d b a e (plate CLUT = VRAM (0, 499): both inks black).
They are redrawn with the labels of tl/gfx.txt ("icon.N<TAB>LABEL") in the tiny caps font below (7 rows;
letters 3 px wide, M N W wider unless the label would touch the plate's border).

GRP/BTL_BG.BIN: the tournament bracket; its plate 武道大会 is redrawn with "btl.title" (stroke font of
tools/latinfont.py, in the kanji's own colours; needs pillow, as the build now does).

usage: python3 tools/gfx.py [preview.png [btl]]     (icons, or the tournament plate)
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TL = os.path.join(ROOT, 'tl', 'gfx.txt')
GRP = 'GRP/GRP.BIN'
STRIP, PITCH, ICON = 0x960, 808, 16
FILL, INK, B_DARK, B_LIGHT = 0xc, 0xf, 0x9, 0x5
INNER = 14

_FONT = """
A .#. #.# #.# ### #.# #.# #.#
B ##. #.# #.# ##. #.# #.# ##.
C .## #.. #.. #.. #.. #.. .##
D ##. #.# #.# #.# #.# #.# ##.
E ### #.. #.. ##. #.. #.. ###
F ### #.. #.. ##. #.. #.. #..
G .## #.. #.. #.# #.# #.# .##
H #.# #.# #.# ### #.# #.# #.#
I # # # # # # #
J ..# ..# ..# ..# ..# #.# .#.
K #.# #.# ##. ##. #.# #.# #.#
L #.. #.. #.. #.. #.. #.. ###
M #...# ##.## #.#.# #.#.# #...# #...# #...#
N #..# ##.# ##.# #.## #.## #..# #..#
O .#. #.# #.# #.# #.# #.# .#.
P ##. #.# #.# ##. #.. #.. #..
R ##. #.# #.# ##. #.# #.# #.#
S .## #.. #.. .#. ..# ..# ##.
T ### .#. .#. .#. .#. .#. .#.
U #.# #.# #.# #.# #.# #.# .#.
V #.# #.# #.# #.# #.# .#. .#.
W #...# #...# #...# #.#.# #.#.# ##.## #...#
Y #.# #.# #.# .#. .#. .#. .#.
"""
_TIGHT = """
N ##. #.# #.# #.# #.# #.# #.#
M #.# ### ### #.# #.# #.# #.#
W #.# #.# #.# #.# ### ### #.#
"""
ROOM = 13                               # a label wider than this gets the 3 px forms of N, M, W (in that order)


def _font(art):
    return {ln.split()[0]: ln.split()[1:] for ln in art.strip().splitlines()}


FONT, TIGHT = _font(_FONT), _font(_TIGHT)


def layout(label):
    """Glyph rows for the label, tightened until it fits (1 px between letters)."""
    gl = [FONT[c] for c in label]
    width = lambda: sum(len(g[0]) for g in gl) + len(gl) - 1
    for c in TIGHT:
        for i in range(len(label) - 1, -1, -1):
            if label[i] == c and width() > ROOM:
                gl[i] = TIGHT[c]
    if width() > INNER:
        raise ValueError('icon label %r is %d px (max %d)' % (label, width(), INNER))
    return gl, width()


def plate(label):
    """16 rows of 16 palette indexes."""
    px = [[FILL] * ICON for _ in range(ICON)]
    for i in range(ICON):
        px[0][i] = px[i][ICON - 1] = B_LIGHT
    for i in range(ICON):
        px[i][0] = px[ICON - 1][i] = B_DARK
    gl, w = layout(label)
    x, y0 = 1 + (INNER - w + 1) // 2, 4
    for g in gl:
        for r, row in enumerate(g):
            for c, ch in enumerate(row):
                if ch == '#':
                    px[y0 + r][x + c] = INK
        x += len(g[0]) + 1
    return px


def load_tl():
    out = {}
    if os.path.exists(TL):
        for ln in open(TL, encoding='utf-8'):
            ln = ln.split('#')[0].rstrip()
            if ln:
                k, v = ln.split('\t')
                out[k.strip()] = v.strip()
    return out


def get(d, n, x, y):
    b = d[STRIP + y * PITCH + (n * ICON + x) // 2]
    return b >> 4 if x & 1 else b & 15


def put(d, n, px):
    for y in range(ICON):
        for x in range(0, ICON, 2):
            d[STRIP + y * PITCH + (n * ICON + x) // 2] = px[y][x] | px[y][x + 1] << 4


def apply_grp(data, tl=None):
    """GRP.BIN with the icons of tl/gfx.txt redrawn -> (bytes, count)."""
    d, n = bytearray(data), 0
    for k, label in sorted((tl if tl is not None else load_tl()).items()):
        if k.startswith('icon.'):
            i = int(k[5:])
            assert get(d, i, 8, 0) == B_LIGHT and get(d, i, 0, 8) == B_DARK, 'icon %d is not a plate' % i
            put(d, i, plate(label))
            n += 1
    return bytes(d), n


# ---- GRP/BTL_BG.BIN: the tournament bracket (512 B palette + 320 x 240, 8bpp) -------------------------
BTL = 'GRP/BTL_BG.BIN'
BTL_BOX = (98, 11, 221, 32)            # the wood inside the plate's frame (inclusive)
SS = 4


def _rgb(d, i):
    c = d[2 * i] | d[2 * i + 1] << 8
    return ((c & 31) * 255 // 31, (c >> 5 & 31) * 255 // 31, (c >> 10 & 31) * 255 // 31)


def _masks(text, cap, widths, condense):
    """Coverage images (SS x) of text in the stroke font, one per stroke width -> (images, ink width)."""
    from PIL import Image, ImageDraw
    import latinfont
    stroke = widths[0]
    s = (cap - stroke) / latinfont.C
    pad = max(widths) / 2 + 1
    xs, x = [], pad
    for c in text:
        xs.append(x)
        x += latinfont.GLYPHS[c][0] * s * condense + stroke + stroke * 0.7 if c != ' ' else cap * 0.32
    width = x - stroke * 0.7 + pad
    base = pad + cap - stroke / 2
    out = []
    for sw in widths:
        im = Image.new('L', (int(width * SS) + 1, int((cap + 2 * pad) * SS) + 1), 0)
        dr = ImageDraw.Draw(im)
        r = sw * SS / 2
        for c, x0 in zip(text, xs):
            for st in latinfont.GLYPHS[c][1]:
                pts = [((x0 + stroke / 2 + px * s * condense) * SS, (base - py * s) * SS) for px, py in st]
                for p, q in zip(pts, pts[1:]):
                    dr.line([p, q], fill=255, width=max(1, round(sw * SS)))
                for px, py in pts:
                    dr.ellipse((px - r, py - r, px + r, py + r), fill=255)
        out.append(im.resize((int(width) + 1, int(cap + 2 * pad) + 1), Image.BOX))
    return out, width - 2 * pad, pad


def apply_btl(data, text):
    """The plate 武道大会 redrawn: the kanji are replaced by wood (random wood pixels of the same plate),
    the English gets the kanji's own colours (row by row: red at the top to yellow) and dark outline."""
    import random
    d = bytearray(data)
    pal = [_rgb(d, i) for i in range(256)]
    x0, y0, x1, y1 = BTL_BOX
    at = lambda x, y: 512 + y * 320 + x
    kind = lambda c: 'B' if c[2] > c[0] else '#' if c[0] >= 215 else '.' if c[0] < 95 else ' '
    rnd = random.Random(1)
    wood = [d[at(x, y)] for y in range(y0, y1 + 1) for x in range(x0, x1 + 1) if kind(pal[d[at(x, y)]]) == ' ']
    fill, dark = [], []
    for y in range(y0, y1 + 1):
        row = [pal[d[at(x, y)]] for x in range(x0, x1 + 1)]
        ink = [c for c in row if kind(c) == '#']
        dark += [c for c in row if kind(c) == '.']
        fill.append(tuple(sum(c[k] for c in ink) / len(ink) for k in range(3)) if ink else None)
        for x in range(x0, x1 + 1):
            if kind(pal[d[at(x, y)]]) != ' ':
                d[at(x, y)] = rnd.choice(wood)
    known = [i for i, c in enumerate(fill) if c]
    fill = [fill[min(known, key=lambda k: abs(k - i))] for i in range(len(fill))]
    edge = tuple(sum(c[k] for c in dark) / len(dark) for k in range(3))
    cap, condense, bw = 14.0, 1.0, x1 - x0 + 1 - 6
    while True:
        widths = [cap * 0.17, cap * 0.17 + 2.4]
        (body, ring), w, pad = _masks(text, cap, widths, condense)
        if w + 2.4 <= bw:
            break
        if condense > 0.75:
            condense *= 0.97
        else:
            cap *= 0.96
    ox = round(x0 + (x1 - x0 + 1 - w) / 2 - pad)
    oy = round(y0 + (y1 - y0 + 1 - cap) / 2 - pad)
    near = {}
    for y in range(ring.size[1]):
        for x in range(ring.size[0]):
            tx, ty = ox + x, oy + y
            if not (x0 <= tx <= x1 and y0 <= ty <= y1):
                continue
            c, e = body.getpixel((x, y)) / 255, ring.getpixel((x, y)) / 255
            if e <= 0.08:
                continue
            col = pal[d[at(tx, ty)]]
            col = tuple(p + (q - p) * min(1, e * 1.3) for p, q in zip(col, edge))
            t = min(1.0, max(0.0, (ty - oy - pad) / cap)) * (len(fill) - 1)
            col = tuple(p + (q - p) * min(1, c * 1.15) for p, q in zip(col, fill[int(round(t))]))
            key = tuple(int(v) >> 2 for v in col)
            if key not in near:
                near[key] = min((i for i in range(256) if kind(pal[i]) != 'B'),
                                key=lambda i: sum((a - b) ** 2 for a, b in zip(pal[i], col)))
            d[at(tx, ty)] = near[key]
    return bytes(d)


def apply(disc_file):
    """{iso path: bytes} of the changed graphics files; disc_file(path) -> clean bytes."""
    tl, out, n = load_tl(), {}, 0
    grp, k = apply_grp(disc_file(GRP), tl)
    if k:
        out[GRP] = grp
        n += k
    if tl.get('btl.title'):
        out[BTL] = apply_btl(disc_file(BTL), tl['btl.title'])
        n += 1
    return out, n


if __name__ == '__main__':
    from PIL import Image
    tl = load_tl()
    clean = open(os.path.join(ROOT, 'extract', GRP), 'rb').read()
    new, n = apply_grp(clean, tl)
    print('%d icons' % n)
    if len(sys.argv) > 2:                 # gfx.py btl.png btl : the tournament picture
        d = apply_btl(open(os.path.join(ROOT, 'extract', BTL), 'rb').read(), tl['btl.title'])
        im = Image.frombytes('P', (320, 240), d[512:512 + 76800])
        im.putpalette([v for i in range(256) for v in _rgb(d, i)])
        im.convert('RGB').crop((80, 0, 240, 44)).resize((1280, 352), Image.NEAREST).save(sys.argv[1])
    elif len(sys.argv) > 1:
        ids = sorted(int(k[5:]) for k in tl if k.startswith('icon.'))
        shade = {0xc: (140, 148, 197), 0xd: (107, 107, 148), 0xb: (66, 74, 99), 0xa: (58, 66, 82),
                 0xe: (33, 33, 49), 0xf: (0, 0, 0), 1: (8, 8, 8), 9: (0, 74, 99), 5: (222, 222, 222), 3: (132, 132, 132)}
        Z = 6
        im = Image.new('RGB', (len(ids) * 17 * Z, 2 * 17 * Z), (40, 0, 40))
        for row, d in enumerate((clean, new)):
            for k, i in enumerate(ids):
                for y in range(ICON):
                    for x in range(ICON):
                        c = shade.get(get(d, i, x, y), (255, 0, 255))
                        im.paste(c, (k * 17 * Z + x * Z, row * 17 * Z + y * Z, k * 17 * Z + x * Z + Z, row * 17 * Z + y * Z + Z))
        im.save(sys.argv[1])
