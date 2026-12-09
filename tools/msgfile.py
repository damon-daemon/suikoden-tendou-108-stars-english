"""MSG/MSGnn.BIN (20 files): Koei message script, one block per file (same engine family as Genghis Khan IV).

Loader 0x8003cf80(block): path "\\MSG\\MSG%02d.BIN;1", size from the EXE u32 table 0x800a8390[block]; block 0
is resident at 0x80110000 (slot 0x2268 bytes = MSG00 8,806 + 2), other blocks load at 0x80112268 one at a time
(buffer up to the heap at 0x80118800). The file read (0x8008d754 -> 0x8008d5f8) ignores the size table and reads
the whole file in sectors (block 0 = 5 sectors already spills into 0x80112268..0x80112800).
Message id = block * 1000 + index (0x8003cff0). Byte reader 0x8003cd1c (offset u16 from 0x80110000).
C (0x8003de4c) pushes position + block, J selects the id (loads its block); the return 0x8003dedc reloads the
caller's block -> records can move to any block without callee copies.

Build path (split_blocks / build / patch_exe): block 0 slot grows to 0x2800 (5 sectors), the other blocks load
at 0x80112800 (12 sectors = 0x6000 up to the heap). Virtual blocks 20.. are overflow blocks stored in the MSG
files after their main block (sector aligned); the loader 0x8003cf80 is rewritten to read u16 VTAB[block] =
file | sectors << 5 | sector offset << 9 (VTAB = the old size table, 40 entries) via 0x8008d774(path, dest,
sector offset, bytes).

Block = u16 count, count u16 offsets (block-relative), records.
Record = segments, each ending in 05 05 05. Text loop 0x8003df44 (bytes 1..0x1b, table 0x80010ac8):
  01 op   command (0x8003de08, table 0x80010a80): 'I' cond, 'S' expr, 'C' u16 call, 'J' u16 jump
  02 ...  term printed as text (names, numbers)
  05 05 05 end of segment
  08 09 0a passed to the renderer (0a = newline)
  1b x    ESC: C, W, H (hiragana mode), K (katakana mode), k
  0xa6-0xdf half-width kana; other bytes >= 0x20: SJIS (2 bytes) / ASCII
Term (0x8003d70c):
  02 v f      v 1..0xf: one field byte (0x8003d3cc / 0x8003d674)
  02 v        v 0x10..0x28, 0x2b..0x2e (and unknown ones): no operand
  02 29 x d.. one byte then a number (digits)
  02 v (02 a) (02 b)  v 0x2f..0x35: two "02 nn" operands (0x8003d128; 0x31 seen in 14.27: I + J)
  '%' | digit, then up to 5 digits: a number
expr := term (03 op term)* ; cmp := expr [04 op expr] (op = ! = < > { }) ; cond := cmp (06 ('&'|'|') cmp)*
"""
import os, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MSG = os.path.join(ROOT, 'extract', 'MSG')
NBLK = 20
END = b'\x05\x05\x05'
SIZE_TAB = 0x800a8390                 # u32 sizes [20] in the EXE (only the loader reads it)
SECTOR = 0x800
BLOCK0_MAX = 0x2800                   # resident slot (0x80110000), after patch_exe (was 0x2268)
BLOCK0_SPLIT = int(os.environ.get('BLOCK0_SPLIT', '0'), 0) or BLOCK0_MAX   # dev test: move more of block 0
BLOCK_MAX = 0x6000                    # other blocks at 0x80112800 (was 0x80112268) up to the heap 0x80118800
VTAB = SIZE_TAB                       # u16 per virtual block after patch_exe
MAX_BLOCKS = 40                       # VTAB fits the old table (80 bytes)
EXE_BASE = 0x80010000 - 0x800         # vaddr -> EXE file offset
LOADER = 0x8003cf80                   # 28 instructions (to 0x8003cfec)
SPRINTF, READ_PART = 0x80091e54, 0x8008d774
FMT = 0x80010a08                      # "\\MSG\\MSG%02d.BIN;1"
SLOT_REFS = [0x8003d0bc, 0x8003d0c4, 0x8003d0dc, 0x8003d0e4, 0x8003d104]   # imm 0x2268..0x226b (select)


def name(b):
    return 'MSG/MSG%02d.BIN' % b


def blocks():
    return [open(os.path.join(MSG, 'MSG%02d.BIN' % b), 'rb').read() for b in range(NBLK)]


def records(blk):
    n = struct.unpack_from('<H', blk, 0)[0]
    offs = struct.unpack_from('<%dH' % n, blk, 2)
    ends = list(offs[1:]) + [len(blk)]
    return [blk[a:b] for a, b in zip(offs, ends)]


def build_block(recs):
    head = 2 + 2 * len(recs)
    offs, pos = [], head
    for r in recs:
        offs.append(pos); pos += len(r)
    if pos > 0xffff:
        raise ValueError('block too big for u16 offsets: %d' % pos)
    return struct.pack('<H%dH' % len(recs), len(recs), *offs) + b''.join(recs)


class ParseError(Exception):
    pass


def isdigit(c):
    return c is not None and 0x30 <= c <= 0x39


class Parser:
    """Splits a record into tokens: ('t', bytes) text, ('c', bytes) code (kept verbatim)."""

    def __init__(self, b):
        self.b, self.i = b, 0

    def peek(self, k=0):
        return self.b[self.i + k] if self.i + k < len(self.b) else None

    def take(self, n=1):
        s = self.b[self.i:self.i + n]
        if len(s) < n:
            raise ParseError('eof at %#x' % self.i)
        self.i += n
        return s

    def digits(self):
        k = 0
        while k < 5 and isdigit(self.peek()):
            self.take(); k += 1

    def term(self):
        c = self.peek()
        if c == 2:
            v = self.take(2)[1]
            if 1 <= v <= 0xf:
                self.take()
            elif v == 0x29:
                self.take()
                if not isdigit(self.peek()):
                    raise ParseError('29 at %#x' % self.i)
                self.digits()
            elif 0x2f <= v <= 0x35:
                for _ in range(2):
                    if self.peek() != 2:
                        raise ParseError('arg at %#x' % self.i)
                    self.take(2)
        elif c == 0x25 or isdigit(c):
            self.take()
            self.digits()
        elif c is not None and c < 0x20 and c not in (1, 5):
            self.take()                   # junk byte (e.g. '06 26 0a 04': the game reads it as 0)
        else:
            raise ParseError('term %r at %#x' % (c, self.i))

    def expr(self):
        self.term()
        while self.peek() == 3:
            self.take(2)
            self.term()

    def cmp(self):
        self.expr()
        if self.peek() == 4:
            self.take(2)
            self.expr()

    def cond(self):
        self.cmp()
        while self.peek() == 6:
            self.take(2)
            self.cmp()

    def tokens(self):
        try:
            return self._tokens()
        except ParseError:
            # bytes after the last complete segment that do not parse (never run): keep raw
            k = self.b.rfind(END) + 3
            if k < 3:
                raise
            out = Parser(self.b[:k])._tokens()
            return out + [('c', self.b[k:])]

    def _tokens(self):
        out, txt = [], bytearray()

        def code(start):
            if txt:
                out.append(('t', bytes(txt))); txt.clear()
            out.append(('c', self.b[start:self.i]))

        seg = 0                           # start of the current segment
        while self.i < len(self.b):
            s, c = self.i, self.b[self.i]
            if c == 5 and self.b[self.i:self.i + 3] == END:
                self.i += 3; code(s); seg = self.i
            elif c == 1:
                op = self.take(2)[1]
                if op == 0x49:
                    self.cond()
                elif op == 0x53:
                    self.expr()
                elif op in (0x43, 0x4a):
                    self.take(2)
                else:
                    raise ParseError('cmd %02x at %#x' % (op, s))
                code(s)
            elif c == 2:
                self.expr(); code(s)
            elif c == 0x1b:
                self.take(2); code(s)
            elif c in (8, 9, 0x0a):
                self.i += 1; code(s)
            elif c < 0x20:
                raise ParseError('ctl %02x at %#x' % (c, s))
            elif 0x81 <= c <= 0x9f or 0xe0 <= c <= 0xfc:
                txt += self.take(2)
            else:
                txt += self.take()
        if txt:
            out.append(('t', bytes(txt)))
        return out


def check():
    """Every record parses and re-joins byte-identically; every block rebuilds identically."""
    tot = bad = 0
    for b, blk in enumerate(blocks()):
        recs = records(blk)
        assert build_block(recs) == blk, b
        for i, r in enumerate(recs):
            tot += 1
            try:
                t = Parser(r).tokens()
                assert b''.join(v for _, v in t) == r
            except ParseError as e:
                bad += 1
                print('%d.%d: %s  %s' % (b, i, e, r[:48].hex()))
    print('%d records, %d unparsed' % (tot, bad))


if __name__ == '__main__' and not sys.argv[1:]:
    check()


def kana(s, kata):
    """Half-width kana -> full-width hiragana (default) or katakana (after ESC K)."""
    import unicodedata
    out = ''
    for ch in s:
        if 'ｦ' <= ch <= 'ﾟ':
            ch = unicodedata.normalize('NFKC', ch)
            if not kata and 'ァ' <= ch <= 'ヶ':
                ch = chr(ord(ch) - 0x60)
        out += ch
    return unicodedata.normalize('NFC', out.replace('゛', '゙').replace('゜', '゚'))


def readable(tokens):
    """Record tokens -> one readable string: text as Japanese, codes as {hex}, newline as \\n."""
    s, kata = '', False
    for k, v in tokens:
        if k == 't':
            s += kana(v.decode('cp932', 'replace'), kata)
        elif v == b'\n':
            s += '\\n'
        else:
            if v[:1] == b'\x1b' and len(v) > 1:
                kata = v[1:2] == b'K' or (kata and v[1:2] not in b'H')
            s += '{' + v.hex() + '}'
    return s


def dump(path):
    with open(path, 'w', encoding='utf-8') as f:
        for b, blk in enumerate(blocks()):
            for i, r in enumerate(records(blk)):
                f.write('%d.%d\t%s\n' % (b, i, readable(Parser(r).tokens())))


if __name__ == '__main__' and sys.argv[1:] == ['dump']:
    dump(os.path.join(ROOT, 'script', 'msg_dump.txt'))


# ---- build path ----
def stub(mid):
    return b'\x01J' + struct.pack('<H', mid) + END


def retarget(rec, new_id):
    """Rewrite the C / J operands of rec that point at moved records."""
    toks = Parser(rec).tokens()
    out = bytearray()
    for k, v in toks:
        if k == 'c' and len(v) == 4 and v[0] == 1 and v[1] in b'CJ':
            t = struct.unpack_from('<H', v, 2)[0]
            if new_id.get(t) is not None:
                v = v[:2] + struct.pack('<H', new_id[t])
        out += v
    return bytes(out)


def split_blocks(blocks, limit=BLOCK_MAX):
    """blocks: list of record lists. Blocks over the limit move records (from the end) to overflow blocks
    NBLK.. (first-fit), leaving a J stub at the old index (program code calls messages by id); C / J operands
    of all records are retargeted to the new ids. Returns (record lists, host file of each block)."""
    blocks = [list(r) for r in blocks]
    over, new_id = [], {}                     # over: [(source block, idx)] per overflow block
    for b in range(len(blocks)):
        recs = blocks[b]
        size = len(build_block(recs))
        # block 0 (resident): its records may move too; the J stub loads the overflow block like any
        # message of another block (a disc read when such a line shows), block 0 itself stays in its slot
        for i in reversed(range(len(recs))):
            if size <= (BLOCK0_SPLIT if b == 0 else limit):
                break
            if len(recs[i]) <= len(stub(0)):
                continue
            for ob in over:
                if len(build_block([blocks[c][j] for c, j in ob + [(b, i)]])) <= limit:
                    break
            else:
                ob = []; over.append(ob)
            ob.append((b, i))
            size -= len(recs[i]) - len(stub(0))
    if len(blocks) + len(over) > MAX_BLOCKS:
        raise ValueError('%d blocks > %d' % (len(blocks) + len(over), MAX_BLOCKS))
    for n, moved in enumerate(over):
        nb = (len(blocks) + n) * 1000
        new_id.update((b * 1000 + i, nb + k) for k, (b, i) in enumerate(moved))
    out = [[retarget(stub(new_id[b * 1000 + i]) if b * 1000 + i in new_id else r, new_id)
            for i, r in enumerate(recs)] for b, recs in enumerate(blocks)]
    out += [[retarget(blocks[b][i], new_id) for b, i in moved] for moved in over]
    host = list(range(len(blocks))) + [moved[0][0] for moved in over]
    for b, recs in enumerate(out):
        n = len(build_block(recs))
        if n > (BLOCK0_MAX if b == 0 else limit):
            raise ValueError('block %d still %d bytes' % (b, n))
    return out, host


def build(blocks, host=None):
    """Record lists (+ host file per block) -> ({iso path: file bytes}, VTAB entries)."""
    host = host or list(range(len(blocks)))
    files, vtab = {}, [0] * len(blocks)
    for b in sorted(range(len(blocks)), key=lambda b: (host[b], b != host[b], b)):
        f = host[b]
        data = files.setdefault(f, bytearray())
        data += bytes(-len(data) % SECTOR)
        blk = build_block(blocks[b])
        off, nsec = len(data) // SECTOR, (len(blk) + SECTOR - 1) // SECTOR
        assert f < 32 and nsec < 16 and off < 128, (b, f, nsec, off)
        vtab[b] = f | nsec << 5 | off << 9
        data += blk
    return {name(f): bytes(d) for f, d in files.items()}, vtab


def patch_exe(exe, vtab):
    """exe: bytearray of SLPS_013.05. Block slot 0x2268 -> 0x2800, loader reads VTAB entries."""
    import asm
    f = lambda va: va - EXE_BASE
    for va in SLOT_REFS:
        w = struct.unpack_from('<I', exe, f(va))[0]
        assert 0x2268 <= w & 0xffff <= 0x226b, hex(va)
        struct.pack_into('<I', exe, f(va), (w & 0xffff0000) | ((w & 0xffff) - 0x2268 + BLOCK0_MAX))
    assert len(vtab) <= MAX_BLOCKS
    struct.pack_into('<%dH' % MAX_BLOCKS, exe, f(VTAB), *(vtab + [0] * (MAX_BLOCKS - len(vtab))))
    code = asm.assemble(LOADER, [
        ('addiu', 'sp', 'sp', -0x38), ('sw', 'ra', 0x30, 'sp'), ('sw', 's1', 0x2c, 'sp'),
        ('sw', 's0', 0x28, 'sp'), ('sll', 'v0', 'a0', 1),          # callers pass a0 & 0xffff
        ('lui', 'v1', asm.hi(VTAB)), ('addu', 'v1', 'v1', 'v0'), ('lhu', 's0', asm.lo(VTAB), 'v1'),
        ('beqz', 'a0', 'path'), ('lui', 's1', 0x8011), ('ori', 's1', 's1', BLOCK0_MAX),
        'path:', ('addiu', 'a0', 'sp', 0x10), ('lui', 'a1', asm.hi(FMT)), ('addiu', 'a1', 'a1', asm.lo(FMT)),
        ('jal', SPRINTF), ('andi', 'a2', 's0', 0x1f),
        ('addiu', 'a0', 'sp', 0x10), ('addu', 'a1', 's1', 'zero'), ('srl', 'a2', 's0', 9), ('srl', 'a3', 's0', 5),
        ('andi', 'a3', 'a3', 0xf), ('jal', READ_PART), ('sll', 'a3', 'a3', 11),
        ('lw', 'ra', 0x30, 'sp'), ('lw', 's1', 0x2c, 'sp'), ('lw', 's0', 0x28, 'sp'),
        ('jr', 'ra'), ('addiu', 'sp', 'sp', 0x38)])
    assert len(code) == 0x8003cff0 - LOADER, len(code)
    exe[f(LOADER):f(LOADER) + len(code)] = code
