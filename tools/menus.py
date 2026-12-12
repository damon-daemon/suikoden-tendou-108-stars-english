"""Menus: the generic list menu 0x80090c04(list, ?, first) draws a NULL-ended pointer list in the box that
0x80090bdc(x, y, w, h, pitch, cols) set before (cells of 8 px; item n at column x + 3 + (n % cols) * pitch:
3 cells for the hand cursor). Every menu's size is a set of constants at its call site, so English that
is wider than the 2-kanji columns needs those constants changed.

  menus.py            list the call sites: w, h, pitch, cols (and x, y when constant) + the items of the
                      menu call that follows (when its list is a constant)
WIDE = {site va: {field: value}} is applied by build.py (fields: x y w h pitch cols).
"""
import os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import progstr, vwf

SETUP, RUN = 0x80090bdc, 0x80090c04
JAL = lambda t: 0x0c000000 | (t >> 2 & 0x3ffffff)
FIELDS = ('x', 'y', 'w', 'h', 'pitch', 'cols')
WIDE = {}                                # 'TAG:site va' -> {field: value}; see notes/history.md Session 5


def images(files):
    """{tag: progstr.Image} over {tag: bytes / bytearray}."""
    return {i.tag: i for i in progstr.images(files)}


def _consts(img, site):
    """{field: (va of the addiu ..., zero, imm; imm)} for the arguments set by constants before `site`."""
    out, reg_of, stack = {}, {4: 'x', 5: 'y', 6: 'w', 7: 'h'}, {0x10: 'pitch', 0x14: 'cols'}
    imm_at = {}                          # register -> (va, imm) of its last li
    lo = site - 4 * 14
    for va in list(range(lo, site, 4)) + [site + 4]:
        w = img.w(va)
        op, rs, rt, imm = w >> 26, w >> 21 & 31, w >> 16 & 31, w & 0xffff
        if op == 9 and rs == 0:          # addiu rt, zero, imm
            imm_at[rt] = (va, imm)
            if rt in reg_of:
                out[reg_of[rt]] = (va, imm)
        elif op == 0x2b and rs == 29 and imm in stack and rt in imm_at:   # sw rt, imm(sp)
            out[stack[imm]] = imm_at[rt]
        elif op in (0x23, 0x21, 0) and (w >> 11 & 31 if op == 0 else rt) in reg_of and op != 9:
            out.pop(reg_of[w >> 11 & 31 if op == 0 else rt], None)     # loaded / computed: not a constant
        elif w >> 26 == 3 and va != site:
            imm_at.clear()
    return out


def sites(imgs):
    """[(tag, site va, {field: (va, imm)}, list va or None)]"""
    out = []
    for tag, img in imgs.items():
        code = range(img.code_start, img.code_end, 4)
        calls = [va for va in code if img.w(va) == JAL(SETUP)]
        runs = [va for va in code if img.w(va) == JAL(RUN)]
        for s in calls:
            nxt = min((r for r in runs if r > s), default=None)
            lst = None
            if nxt:
                for va in range(nxt - 16, nxt + 8, 4):          # lui a0 / addiu a0
                    w, w2 = img.w(va), img.w(va + 4)
                    if w >> 16 == 0x3c04 and w2 >> 16 == 0x2484:
                        lst = ((w & 0xffff) << 16) + ((w2 & 0xffff) ^ 0x8000) - 0x8000
            out.append((tag, s, _consts(img, s), lst))
    return out


def items(imgs, tag, lst):
    out = []
    img = imgs[tag]
    while True:
        p = img.w(lst)
        if not p:
            return out
        src = img if img.base <= p < img.base + len(img.data) - img.foff else imgs['PROG']
        o = src.f(p)
        out.append(bytes(src.data[o:src.data.index(b'\0', o)]).decode('cp932', 'replace'))
        lst += 4


# Layout tables / constants patched as they are: {'TAG': {va: [u32, ...]}} and {'TAG': {va: u16 immediate}}.
# Band List (system menu -> Lists, 0x8006d1f8): columns Heroes, Fort, Fame, Forts, Outlaws, Ties, Pact =
# header x 0x800a8c20, value x 0x800a8c3c, header box width 0x800a8c58 (cells). The Fort column grows from 7
# to 10 cells ("Liangshan Marsh" = 81 px); 0x8006d6c8 = width of the rect that clears columns 3.. (ends 304).
TABLES = {'PROG': {0x800a8c20: [4, 13, 23, 27, 32, 27, 32],
                   0x800a8c3c: [4, 13, 23, 29, 35, 28, 34],
                   0x800a8c58: [9, 10, 4, 5, 6, 5, 6]}}
# Outlaw List (0x8006b198 headers / 0x8006b2e4 rows / 0x8006b574 page clear; 5 pages = 6, 5, 6, 5, 4 columns
# after the name): header x 0x800a8aa8, value x 0x800a8b14, header widths 0x800a8b80. The name column grows
# from 8 to 10 cells and the page columns move 2 cells right (the box ends at column 38; page 4 pays with
# its Charm column, 6 -> 4 cells). The page clear starts at the first value column (15) and not at the
# first header (0x8006b584: lw -> li), so a name has 88 px. Charm prints "%3d" (0x800af064) for "%4d".
# Page 2 (also the March / Move pick lists): the Morale header box 4 -> 5 cells (34 px text).
TABLES['PROG'].update({
    0x800a8aa8: [4, 14, 18, 22, 26, 30, 34, 14, 18, 22, 26, 31, 14, 20, 26, 32, 34, 36, 14, 18, 22, 28, 34,
                 14, 24, 26, 36],
    0x800a8b14: [4, 15, 18, 23, 28, 32, 36, 15, 19, 23, 27, 32, 15, 21, 27, 32, 34, 36, 15, 18, 22, 29, 34,
                 17, 25, 29, 37],
    0x800a8b80: [10, 4, 4, 4, 4, 4, 4, 4, 4, 4, 5, 5, 6, 6, 6, 2, 2, 2, 4, 4, 6, 6, 4, 10, 2, 10, 2],
    0x8006b584: [0x2410000f]})
# Fort List (CMD 0x800f4b20; 4 pages of 3 columns after the fort name): header x 0x80104514, value x
# 0x80104548, header widths 0x8010457c; the fort column grows from 7 to 11 cells. 0x800f5060 = width of the
# rect that clears the page columns.
# (numbers are "%7d": a column ends 7 cells after its value x)
TABLES['CMD'] = {0x80104514: [4, 15, 24, 31, 15, 24, 31, 15, 22, 30, 15, 22, 30],
                 0x80104548: [4, 15, 26, 32, 15, 25, 32, 16, 23, 31, 16, 23, 31],
                 0x8010457c: [11, 9, 7, 7, 9, 7, 4, 7, 8, 8, 7, 8, 8],
                 # Fort Info, Bldgs page (CMD 0x800f4314): 4 columns of name + "%3d" count; name x
                 # 0x801044a8, count x 0x801044b8 (were 1, 10, 19, 30 / 5, 15, 25, 34: names of 4, 5, 6, 4
                 # cells). Now 5, 6, 6, 5 cells: Pasture 38 px, Barracks 43, Drill Yard 45, Outpost 38.
                 0x801044a8: [1, 10, 19, 29, 6, 16, 25, 34]}
def words(d):
    """whole instruction words as IMM halves (low half at va, high half at va + 2)."""
    out = {}
    for va, w in d.items():
        out[va], out[va + 2] = w & 0xffff, w >> 16
    return out


# Fort Info, Stock panel (CMD 0x800f3cb8): label boxes 16 -> 24 px (Iron / Fish / Meat), values and the
# "Stock" header text from column 31 to 33.
IMM = {'PROG': {0x8006d6c8: 0x58, 0x8006b5a0: 0xb8, 0x8006a860: 0xf064, 0x8006a878: 0xf064,
                # Date panel (0x80014c28): sprintf(buf, "%4d%c%2d%c%2d%c", y, 0x1d, m, 0x1e, d, 0x1f) with
                # the half-width glyphs 年 月 日 -> "1101/ 4/23 "
                0x80014c0c: 0x2f, 0x80014c14: 0x2f, 0x80014c1c: 0x20,
                # All Outlaws picker of the system menu (0x8008e910; list 0x8009122c + "Status" box, both
                # x 26 w 12: a name had 68 px): 3 cells wider to the left, x 23 w 15 (92 px). Status box
                # and its close, the label's backing rect (px) and text, the value (0x8008e8e8), the list.
                0x8008ea4c: 0x17, 0x8008ea54: 0xf, 0x8008eb20: 0x17, 0x8008eb28: 0xf, 0x8008ea7c: 0xc0,
                0x8008ea8c: 0x18, 0x8008e8e8: 0x1c, 0x8008eabc: 0x17, 0x8008eac4: 0xf,
                # Unit panel (0x8006c918, under the command menu / tile unit list): strcpy of the status
                # into an 8 B stack buffer right below the saved s0 ("Military" + NUL = 9 B). The status
                # is printed from its own pointer now: the strcpy (0x8006c9ac) becomes `move a2, a1` and
                # the print's `addiu a2, sp, 0x10` (0x8006c9c0) a nop (a1 = status or "Wait", whose lui /
                # addiu pair progstr may move, is left alone).
                **words({0x8006c9ac: 0x00a03021, 0x8006c9c0: 0}),
                # Its status moves from col + 10 to col + 12 (`move a0, s3` -> `addiu a0, s5, 12`; s3 stays
                # the men count's column): a name has 88 px, was 72 (13 names wider; "Waituit" over
                # "Dongxian Wenr"). The panel grows 15 -> 17 cells: menus.IMM 'CMD' 0x800fb554 ff.
                **words({0x8006c9b4: 0x26a4000c}),
                # Person sheet (0x80069308): the "Alias" label box (x 152 w 32) and text (col 19) one cell
                # right, the box 30 px (nickname at col 24): the name (col 9) has 88 px, was 80.
                0x8006930c: 0xa0, 0x80069318: 0x1e, 0x8006931c: 0x14},
       'CMD': {0x800f5060: 0xb8, 0x800f3ce8: 0x18, 0x800f3cfc: 0x18, 0x800f3d10: 0x18, 0x800f3d14: 0x21,
               # Fort Info page 1: the Fame label + icon 2 cells right (a hero name has 88 px, was 72);
               # the two header boxes at the right of the goods table 32 -> 48 px ("Captive").
               0x800f3b80: 0x13, 0x800f3b9c: 0xb8, 0x800f4178: 0x30, 0x800f4224: 0x30,
               # March summary (0x800ed94c), Force rows: the icons / counts move right so a fort name has
               # 88 px (was 64; Liangshan Marsh = 81): outlaw icon col 20 -> 23, count 22 -> 25 as "%2d"
               # (was "%3d", 0x800dfb58), men icon 26 -> 27, men 28 -> 29 as "%5d" (was "%6d", 0x800dfb5c).
               0x800edb6c: 0x12, 0x800edbb4: 0x14, 0x800edb8c: 0x16, 0x800edbe0: 0x18,
               0x800dfb58: 0x3225, 0x800dfb5c: 0x3525,
               # Target row: the chief's icon / name 2 cells right (fort name 80 px, was 64) and the
               # box 30 -> 32 cells wide (chief name 85 px).
               # (0x800edd30 = the same rect when the box is closed)
               0x800ed95c: 0x20, 0x800edd30: 0x20, 0x800eda80: 0xc0, 0x800edab0: 0x1a,
               # Policy panel (0x800ee1ec; label boxes 32 px at x = 96): the values (fort name, policy,
               # march) one cell right, col 16 -> 17, so they do not touch the label boxes.
               0x800ee29c: 0x11, 0x800ee340: 0x11, 0x800ee350: 0x11, 0x800ee370: 0x11,
               # Tournament match panel (0x800f6220.., box cols 10-30): the two names were centred under
               # the portraits on strlen; the two `jal strlen` now call vwf.CELLS1 (ceil(px / 8); same
               # high half 0x0c02), else a long name overhung the box and left pixels behind. "VS" one
               # cell right (the full-width one filled the gap between the portraits).
               0x800f6314: vwf.CELLS1 >> 2 & 0xffff, 0x800f6364: vwf.CELLS1 >> 2 & 0xffff, 0x800f62ec: 0x13,
               # Band map / Full Map banner (0x800f8a64): sprintf("%-6s %-8s", fort, chief) into 24 B at
               # sp + 0x10, the string holders right behind it ("Liangshan Marsh Wang Lun" = 25 B wrote
               # into them). The frame grows 0x48 -> 0x70 and the buffer moves to its new top, sp + 0x48
               # (40 B; the longest pair is 15 + 1 + 16 + NUL = 33). The rect it clears first (x 16,
               # w 136: 128 px of text) becomes 192 wide: a long pair runs past the scroll onto the map
               # (the scroll holds ~126 px) and left pixels behind.
               0x800f8a78: 0xc0, 0x800f8a64: 0xff90, 0x800f8bb4: 0x70, 0x800f8b2c: 0x48, 0x800f8b6c: 0x48, 0x800f8b98: 0x48,
               # Recruit target panel (0x800ea244): the name came from the Outlaw List getter
               # 0x8006af04(person, 0, sp + 0x18), a strcpy into 16 B right below the saved s0 of the
               # caller (its loop flag): "Dongxian Wenrong" + NUL zeroed it and the whole Recruit screen
               # quit (issue #1). The 4 words now fetch the name pointer itself, as the getter's column 0
               # does (0x8006a37c: jal 0x8004f0ec(person); jal 0x80030ec4(v0)), and print it as is.
               **words({0x800ea36c: 0x0c013c3b, 0x800ea370: 0x02802021, 0x800ea374: 0x0c00c3b1,
                        0x800ea378: 0x00402021}),
               # Person pickers (list widget 0x8009122c; a name has w * 8 - 28 px): Oath (0x800e9e70)
               # and Recruit target (0x800ea858) x 14 w 12 -> x 11 w 15 (y kept: `move a1, a0` becomes
               # `li a1, 14`); 0x800e9924 x 21 w 14 -> x 20 w 15; 0x800f196c (x 5 / 23 by the cursor)
               # w 12 -> 15. "Wen Huanzhang" (77 px) ran past the frame and stayed on the map.
               0x800e9e60: 0xb, **words({0x800e9e64: 0x2405000e}), 0x800e9e68: 0xf,
               0x800ea848: 0xb, **words({0x800ea84c: 0x2405000e}), 0x800ea850: 0xf,
               0x800e9914: 0x14, 0x800e991c: 0xf, 0x800f1954: 0xf,
               # Tile unit list (X on a tile with people, 0x800fd060; frame at x 5 / 23 from 0x80104cd4,
               # names at x + 3): w 12 -> 15, open (0x800fd0ac) and close (0x800fd440). "Dongxian Wenrong"
               # ran 20 px past the frame and stayed on the map. (The tile name box under it stays 12.)
               0x800fd0ac: 0xf, 0x800fd440: 0xf,
               # Unit panel (PROG 0x8006c918; status 2 cells right, menus.IMM 'PROG'): its frame 15 -> 17
               # cells wide at the three opens / closes (0x800f153c / 1644, 0x800f1b90 / 1bc0,
               # 0x800fb590 / b7bc), the inner fill 120 -> 136 px (0x800f1864, 0x800fb60c), and the
               # right-hand position (0x800fb538: x 2 or 23) 23 -> 21 so it ends at col 38.
               0x800f153c: 0x11, 0x800f1644: 0x11, 0x800f1b90: 0x11, 0x800f1bc0: 0x11,
               0x800fb590: 0x11, 0x800fb7bc: 0x11, 0x800f1864: 0x88, 0x800fb60c: 0x88, 0x800fb554: 0x15},
       # War status panel date (WAR 0x80107400..: the same sprintf with 年 月 日 as %c) -> "1101/ 9/20 "
       'WAR': {0x80107400: 0x2f, 0x80107408: 0x2f, 0x80107410: 0x20,
               # Fight HUD names (0x800e1f08 / 28, 0x800e9450): sprintf("%-8s", name) into 16 B buffers
               # that sit back to back: a 16-character name ("Dongxian Wenrong") lost its NUL to the
               # next buffer. The two formats become "%-8.15s" (8 B slots).
               0x800dec1a: 0x2e38, 0x800dec1c: 0x3531, 0x800dec1e: 0x0073,
               0x800df16e: 0x2e38, 0x800df170: 0x3531, 0x800df172: 0x0073},
       # Memory card title (SL 0x800e61f4; progstr.SPLIT 'SL:800e6354'): lui v0 / addiu v0 (low halves from
       # SPLIT) / sw v0, 0x218(sp) over three `sb zero` of the stack format, and the sprintf takes
       # lw a1, 0x218(sp) instead of addiu a1, sp, 0x218.
       'SL': {0x800e6352: 0x3c02, 0x800e6356: 0x2442, 0x800e6358: 0x0218, 0x800e635a: 0xafa2,
              0x800e6468: 0x0218, 0x800e646a: 0x8fa5}}
assert vwf.CELLS1 >> 18 & 0xff == 0x02


def apply(imgs):
    """Patch WIDE / TABLES / IMM into the images (bytearrays inside progstr images)."""
    for tag, t in TABLES.items():
        for va, words in t.items():
            imgs[tag].put(va, struct.pack('<%dI' % len(words), *words))
    for tag, t in IMM.items():
        for va, v in t.items():
            imgs[tag].put(va, struct.pack('<H', v))
    if not WIDE:
        return 0
    by = {'%s:%08x' % (t, s): (t, c) for t, s, c, _ in sites(imgs)}
    for key, change in WIDE.items():
        tag, c = by[key]
        for f, v in change.items():
            va, _ = c[f]                 # KeyError: not a constant at this site
            imgs[tag].put(va + 0, struct.pack('<H', v))
    return len(WIDE)


def main():
    from iso import Disc
    import setup
    disc = Disc(setup.CLEAN)
    imgs = images(progstr.disc_files(disc, disc.records()))
    for tag, s, c, lst in sites(imgs):
        its = items(imgs, tag, lst) if lst else None
        print('%s:%08x  %-44s %s' % (tag, s, ' '.join('%s=%d' % (f, c[f][1]) for f in FIELDS if f in c),
                                      ' '.join(its) if its else ''))


if __name__ == '__main__':
    main()
