"""Proportional Latin font: a hook in the program's character printer (notes/history.md Session 4).

putc 0x800299bc draws every character as an opaque cell with LoadImage into the 4bpp text layer (VRAM
x 0x2f0 + px / 4: one VRAM word = 4 px) and moves the pen 8 px (single byte, 8x16 font without lowercase)
or 16 px (Shift-JIS, BIOS kanji ROM). The hook (HOOK_AT, where putc has the character code in s0):
  - 0x20..0x7e: our 8x16 1bpp font (tools/pixfont.py) with its own advance. LoadImage works in words, so
    the glyph is composed with what the previous glyph left in the shared word: STATE keeps, for each
    row, the ink of the word the pen is in (CARRY: bit 7 = the pixel left of the word, bits 6..4 = its
    first 3 pixels) and the pen position it belongs to (pen moved elsewhere -> carry cleared).
    Shadow (colour 2) one pixel right and down, as the game's own shadow mode does (0x80029818:
    gp+0x19c != 1 and colour != 2), computed from the composed rows so it is right across words.
    The upload is ceil((x & 3 + advance) / 4) words: nothing right of the glyph's advance is touched
    beyond the end of its last word.
  - any other code (half-width kana, 0x1d-0x1f, Shift-JIS): the pen is rounded up to a word and the
    game's code runs (its cells need x % 4 == 0).
The game never wraps (every printer sets the right margin to x + 320); the margin test is kept anyway.

RAM: code + STATE in the old 0x20..0x5f glyphs (0x800a9f54, 1,024 B; 0x1d-0x1f and the kana stay), font
(96 x 16 B: 0x7f = BLANK) + advances at the start of the custom kanji glyphs (FONT; progstr.RESIDENT starts at FONT_END).
"""
import os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asm, pixfont

EXE_BASE = 0x80010000 - 0x800
HOOK_AT = 0x80029a3c                 # lhu v1, 0x18c(gp) / andi v0, s0, 0xffff
HOOK_ORIG = (0x9783018c, 0x3202ffff)
BACK = 0x80029a44                    # the game's path: v0 = code, v1 = x
EXIT = 0x80029b1c                    # putc's epilogue
NEWLINE = 0x80029574
LOADIMAGE = 0x8008d154               # (vram x, y, words, rows, sp+0x10 = data)
VRAM_X = 0x2f0
GP_X, GP_Y, GP_MARGIN, GP_COLOUR, GP_MODE = 0x18c, 0x18e, 0x192, 0x195, 0x19c
COLTAB = 0x800af3f4                  # colour -> 4bpp pixel value
SHADOW = 2
STATE = 0x800a9f54                   # s16 pen x, y after the last glyph; 16 B carry
MONO, RUN, TABULAR = 20, 22, 23       # column snap: s16 x in the 8 px layout, u8 spaces before, u8 digits mode
CODE = STATE + 24
CODE_END = 0x800aa354                # half-width kana glyphs
FONT = 0x800aa904
ASCII = range(0x20, 0x80)
BLANK, BLANK_ADV = '\x7f', 4          # an opaque blank of 4 px (progstr.PAD: wipes a longer older value)
WIDTHS = FONT + 16 * len(ASCII)
FONT_END = (WIDTHS + len(ASCII) + 3) & ~3
FRAME, BUF = 0x80, 0x18              # 16 rows x 3 words

_G = dict(pixfont.glyphs(), **{BLANK: (bytes(16), BLANK_ADV)})
ADV = bytes(_G[chr(c)][1] for c in ASCII)
BITMAPS = b''.join(_G[chr(c)][0] for c in ASCII)


def width(s):
    """pixels of an ASCII string."""
    return sum(ADV[ord(c) - 0x20] if ' ' <= c <= BLANK else 8 for c in s)


def listing():
    hi, lo = asm.hi, asm.lo
    return [
        # v0 = code (the hook's delay slot)
        ('addiu', 't0', 'v0', -0x20),
        ('lh', 'v1', GP_X, 'gp'),
        ('sltiu', 'at', 't0', len(ASCII)),
        ('bnez', 'at', 'ascii'),
        ('lui', 't8', hi(STATE)),
        ('addiu', 'v1', 'v1', 3),             # the game's cells: pen to a word boundary
        ('srl', 'v1', 'v1', 2),
        ('sll', 'v1', 'v1', 2),
        ('j', BACK),
        ('sh', 'v1', GP_X, 'gp'),
        'ascii:',
        ('addiu', 't8', 't8', lo(STATE)),
        ('lh', 'a1', GP_Y, 'gp'),
        ('lh', 't1', 0, 't8'),
        ('lh', 't2', 2, 't8'),
        ('xor', 't1', 't1', 'v1'),
        ('xor', 't2', 't2', 'a1'),
        ('or', 't1', 't1', 't2'),
        ('beqz', 't1', 'same'),
        ('addiu', 't2', 'zero', 2),
        ('sh', 'v1', MONO, 't8'),             # pen moved: a new field (counts as a run of spaces)
        ('sb', 't2', RUN, 't8'),
        ('sb', 'zero', TABULAR, 't8'),
        'same:',
        ('lh', 't4', MONO, 't8'),             # t4 = x of this byte in the Japanese layout
        ('lbu', 't5', RUN, 't8'),
        ('addiu', 't6', 't4', 8),
        ('sh', 't6', MONO, 't8'),
        ('lui', 't1', hi(WIDTHS)),
        ('addu', 't1', 't1', 't0'),
        ('lbu', 't9', lo(WIDTHS), 't1'),      # t9 = advance
        ('bnez', 't0', 'notspace'),
        ('sltiu', 'at', 't5', 2),             # at = no column snap here
        ('addiu', 't5', 't5', 1),
        ('sb', 't5', RUN, 't8'),
        ('sltiu', 'at', 't5', 2),
        ('bnez', 'at', 'go'),                 # first space: its own width
        ('sb', 'zero', TABULAR, 't8'),
        'refill:',                            # further spaces blank up to their column (8 px a slice)
        ('subu', 't1', 't6', 'v1'),
        ('slti', 'at', 't1', 3),
        ('bnez', 'at', 'go'),
        ('slti', 'at', 't1', 9),
        ('bnez', 'at', 'fill'),
        ('nop',),
        ('addiu', 't1', 'zero', 8),
        'fill:',
        ('b', 'go'),
        ('addu', 't9', 't1', 'zero'),
        'notspace:',
        ('sb', 'zero', RUN, 't8'),
        ('addiu', 't1', 't0', -0x10),
        ('bnez', 'at', 'nosnap'),
        ('sltiu', 't2', 't1', 10),            # t2 = digit
        ('slt', 'at', 'v1', 't4'),
        ('beqz', 'at', 'tab'),
        ('nop',),
        ('addu', 'v1', 't4', 'zero'),         # column snap
        ('b', 'tab'),
        ('sh', 'v1', GP_X, 'gp'),
        'nosnap:',
        ('lbu', 't3', TABULAR, 't8'),
        ('nop',),
        ('and', 't2', 't2', 't3'),
        'tab:',
        ('beqz', 't2', 'go'),                 # digits from a column start keep the 8 px pitch
        ('sb', 't2', TABULAR, 't8'),
        ('addiu', 't9', 'zero', 8),
        'go:',
        ('lhu', 'v0', GP_MARGIN, 'gp'),
        ('sll', 't0', 't0', 4),
        ('addu', 't2', 'v1', 't9'),
        ('addiu', 'v0', 'v0', 8),
        ('slt', 'at', 'v0', 't2'),
        ('beqz', 'at', 'nowrap'),
        ('lui', 't1', hi(FONT)),
        ('jal', NEWLINE),                     # uses v0, v1
        ('nop',),
        'nowrap:',
        ('addu', 't0', 't0', 't1'),
        ('addiu', 't0', 't0', lo(FONT)),      # t0 = glyph rows
        ('lh', 'a0', GP_X, 'gp'),
        ('lh', 'a1', GP_Y, 'gp'),
        ('lui', 't8', hi(STATE)),
        ('addiu', 't8', 't8', lo(STATE)),
        ('lh', 't1', 0, 't8'),
        ('lh', 't2', 2, 't8'),
        ('xor', 't1', 't1', 'a0'),
        ('xor', 't2', 't2', 'a1'),
        ('or', 't1', 't1', 't2'),
        ('beqz', 't1', 'keep'),
        ('andi', 't3', 'a0', 3),              # t3 = x & 3
        ('sw', 'zero', 4, 't8'),
        ('sw', 'zero', 8, 't8'),
        ('sw', 'zero', 12, 't8'),
        ('sw', 'zero', 16, 't8'),
        'keep:',
        ('lbu', 't4', GP_COLOUR, 'gp'),
        ('lui', 't5', hi(COLTAB)),
        ('addu', 't6', 't5', 't4'),
        ('lbu', 't6', lo(COLTAB), 't6'),      # t6 = ink
        ('lbu', 't5', lo(COLTAB) + SHADOW, 't5'),   # t5 = shadow (0 = none)
        ('lbu', 't7', GP_MODE, 'gp'),
        ('addiu', 'at', 'zero', SHADOW),
        ('beq', 't4', 'at', 'plain'),
        ('addiu', 'at', 'zero', 1),
        ('bne', 't7', 'at', 'shadow'),
        ('nop',),
        'plain:',
        ('addu', 't5', 'zero', 'zero'),
        'shadow:',
        ('addu', 't1', 'a0', 't9'),           # carry shift = 9 - (word of x + advance - word of x) * 4
        ('srl', 't1', 't1', 2),
        ('srl', 't2', 'a0', 2),
        ('subu', 't1', 't1', 't2'),
        ('sll', 't1', 't1', 2),
        ('addiu', 't4', 'zero', 9),
        ('subu', 't4', 't4', 't1'),
        ('addu', 'ra', 't3', 't9'),           # ra = pixels a row = words * 4
        ('addiu', 'ra', 'ra', 3),
        ('srl', 'ra', 'ra', 2),
        ('sll', 'ra', 'ra', 2),
        ('addiu', 'v0', 'zero', 8),
        ('subu', 'v0', 'v0', 't3'),           # v0 = 8 - (x & 3)
        ('addiu', 'sp', 'sp', -FRAME),
        ('addiu', 'a2', 'sp', BUF),
        ('addiu', 'a1', 't0', 16),
        ('addu', 't7', 'zero', 'zero'),       # t7 = the row above
        'row:',
        ('lbu', 't1', 4, 't8'),
        ('lbu', 't2', 0, 't0'),
        ('sll', 't1', 't1', 9),
        ('sllv', 't2', 't2', 'v0'),
        ('or', 't1', 't1', 't2'),             # bit 16 = pixel left of the word, bit 15 = its first pixel
        ('srlv', 't2', 't1', 't4'),
        ('sb', 't2', 4, 't8'),
        ('srl', 't2', 't7', 1),               # shadow: the row above, one pixel right
        ('addu', 't7', 't1', 'zero'),
        ('sll', 't1', 't1', 16),
        ('sll', 't2', 't2', 16),
        ('addu', 'a3', 'ra', 'zero'),
        'pix:',
        ('addu', 'v1', 'zero', 'zero'),
        ('bgez', 't2', 'noshadow'),
        ('sll', 't2', 't2', 1),
        ('addu', 'v1', 't5', 'zero'),
        'noshadow:',
        ('bgez', 't1', 'noink'),
        ('sll', 't1', 't1', 1),
        ('addu', 'v1', 't6', 'zero'),
        'noink:',
        ('andi', 'at', 'a3', 1),
        ('bnez', 'at', 'high'),
        ('addiu', 'a3', 'a3', -1),
        ('b', 'pix'),
        ('addu', 'a0', 'v1', 'zero'),         # left pixel = low nibble
        'high:',
        ('sll', 'v1', 'v1', 4),
        ('or', 'v1', 'v1', 'a0'),
        ('sb', 'v1', 0, 'a2'),
        ('bnez', 'a3', 'pix'),
        ('addiu', 'a2', 'a2', 1),
        ('addiu', 't0', 't0', 1),
        ('bne', 't0', 'a1', 'row'),
        ('addiu', 't8', 't8', 1),
        ('addiu', 't8', 't8', -16),
        ('lh', 'a0', GP_X, 'gp'),
        ('lh', 'a1', GP_Y, 'gp'),
        ('srl', 'a2', 'ra', 2),
        ('addu', 't1', 'a0', 't9'),
        ('sh', 't1', GP_X, 'gp'),
        ('sh', 't1', 0, 't8'),
        ('sh', 'a1', 2, 't8'),
        ('sra', 'a0', 'a0', 2),
        ('addiu', 'a0', 'a0', VRAM_X),
        ('addiu', 'a3', 'zero', 16),
        ('addiu', 't1', 'sp', BUF),
        ('jal', LOADIMAGE),
        ('sw', 't1', 0x10, 'sp'),
        ('addiu', 'sp', 'sp', FRAME),
        ('lui', 't8', hi(STATE)),             # a space short of its column: another blank slice
        ('addiu', 't8', 't8', lo(STATE)),
        ('lbu', 't5', RUN, 't8'),
        ('lh', 't6', MONO, 't8'),
        ('lh', 'v1', GP_X, 'gp'),
        ('sltiu', 'at', 't5', 2),
        ('bnez', 'at', 'done'),
        ('subu', 't1', 't6', 'v1'),
        ('slti', 'at', 't1', 3),
        ('beqz', 'at', 'refill'),
        ('addu', 't0', 'zero', 'zero'),
        'done:',
        ('j', EXIT),
        ('nop',),
    ]


CELLS, CELLS_END = 0x80068074, 0x80068128   # longest line(int *lines, str) in bytes, whole function


def line_cells():
    """0x80068074 counted the lines of a text and returned the longest in bytes; 0x80068128 (narration box)
    and two more callers size and centre a box with it (cells of 8 px). Now ceil(longest line px / 8)
    with the font's advances (other bytes 8 px each, CR ignored)."""
    hi, lo = asm.hi, asm.lo
    return [
        ('addu', 'v1', 'zero', 'zero'),       # px of this line
        ('sw', 'zero', 0, 'a0'),
        ('addu', 'a2', 'zero', 'zero'),       # longest
        ('lui', 't0', hi(WIDTHS - 0x20)),
        ('addiu', 't0', 't0', lo(WIDTHS - 0x20)),
        'loop:',
        ('lbu', 'v0', 0, 'a1'),
        ('addiu', 'a1', 'a1', 1),
        ('beqz', 'v0', 'end'),
        ('addiu', 'at', 'zero', 0x0a),
        ('beq', 'v0', 'at', 'eol'),
        ('addiu', 'at', 'zero', 0x0d),
        ('beq', 'v0', 'at', 'loop'),
        ('addiu', 't1', 'v0', -0x20),
        ('sltiu', 'at', 't1', len(ASCII)),
        ('beqz', 'at', 'add'),
        ('addiu', 't2', 'zero', 8),
        ('addu', 't1', 't0', 'v0'),
        ('lbu', 't2', 0, 't1'),
        ('nop',),
        'add:',
        ('b', 'loop'),
        ('addu', 'v1', 'v1', 't2'),
        'eol:',
        ('sltu', 'at', 'a2', 'v1'),
        ('beqz', 'at', 'count'),
        ('lw', 'v0', 0, 'a0'),
        ('addu', 'a2', 'v1', 'zero'),
        'count:',
        ('addu', 'v1', 'zero', 'zero'),
        ('addiu', 'v0', 'v0', 1),
        ('b', 'loop'),
        ('sw', 'v0', 0, 'a0'),
        'end:',
        ('sltu', 'at', 'a2', 'v1'),
        ('beqz', 'at', 'last'),
        ('lw', 'v0', 0, 'a0'),
        ('addu', 'a2', 'v1', 'zero'),
        'last:',
        ('beqz', 'v1', 'out'),
        ('addiu', 'v0', 'v0', 1),
        ('sw', 'v0', 0, 'a0'),
        'out:',
        ('addiu', 'v0', 'a2', 7),
        ('jr', 'ra'),
        ('srl', 'v0', 'v0', 3),
    ]


CELLS1 = CODE_END - 20                # cells(str): line_cells with a scratch line counter (4 B after it)


def cells1():
    """strlen replacement for code that centres a name on its byte count (tournament panel, menus.IMM)."""
    return [('addu', 'a1', 'a0', 'zero'), ('lui', 'a0', asm.hi(CELLS1 + 16)), ('j', CELLS),
            ('addiu', 'a0', 'a0', asm.lo(CELLS1 + 16))]


def put(exe, va, data):
    exe[va - EXE_BASE:va - EXE_BASE + len(data)] = data


def apply(exe):
    """Patch the program (bytearray) in place."""
    assert struct.unpack_from('<2I', exe, HOOK_AT - EXE_BASE) == HOOK_ORIG, 'putc'
    for c in ASCII:
        rows, adv = _G[chr(c)]
        assert len(rows) == 16 and adv <= 8 and not any(r & (0xff >> (adv - 1)) for r in rows), chr(c)
        assert not rows[15], chr(c)           # the shadow of the last row would be lost
    code = asm.assemble(CODE, listing())
    assert CODE + len(code) <= CELLS1, 'vwf code too long (%d bytes)' % len(code)
    put(exe, STATE, bytes(CODE_END - STATE))
    put(exe, CODE, code)
    put(exe, CELLS1, asm.assemble(CELLS1, cells1()))
    put(exe, FONT, (BITMAPS + ADV).ljust(FONT_END - FONT, b'\0'))
    put(exe, HOOK_AT, asm.assemble(HOOK_AT, [('j', CODE), ('andi', 'v0', 's0', 0xffff)]))
    assert struct.unpack_from('<2I', exe, CELLS - EXE_BASE) == (0x00001821, 0xac800000), 'longest line'
    code = asm.assemble(CELLS, line_cells())
    assert CELLS + len(code) <= CELLS_END, 'line_cells too long (%d bytes)' % len(code)
    put(exe, CELLS, code.ljust(CELLS_END - CELLS, b'\0'))


if __name__ == '__main__':
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 | capstone.CS_MODE_LITTLE_ENDIAN)
    code = asm.assemble(CODE, listing())
    print('%d bytes of %d' % (len(code), CODE_END - CODE))
    for i in md.disasm(code, CODE):
        print('%08x  %-8s %s' % (i.address, i.mnemonic, i.op_str))
