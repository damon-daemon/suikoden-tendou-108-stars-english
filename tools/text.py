"""MSG records <-> translation segments, English encoding and build-time word wrap.

A record (msgfile.Parser tokens) is a chain of structural codes (05 05 05 ends, 01 I / S / J) and segments:
maximal runs of text and inline codes (02 terms = names / numbers, 01 C calls, ESC K / H, 0a) that hold at
least one text token. The English replaces a whole segment; the structure is kept. A record is usually up to
8 segments: the same line for each speech type (old man, woman, rough woman ...), picked by the 01 I tests.

English syntax (tl/msg/NN.txt, see tl.py):
  {C14027}            call of message 14027 (printed inline): must be in the Japanese segment
  {020264}            term from the Japanese segment (hex as shown), e.g. a person's name
  \\n                  forced line break; \\p paragraph break (blank line); \\s a space kept at a segment edge
  ~                   (whole segment) empty
ESC K / ESC H (katakana / hiragana mode of the half-width kana) are dropped: English has no kana.
The game wraps nothing (the Japanese holds its own 0a breaks) -> the English is wrapped here at the width
of the segment's box (box()) with the font's advances (tools/pixfont.py).
"""
import os, re, struct, sys

sys.path.insert(0, os.path.dirname(__file__))
import msgfile

STRUCT = (0x49, 0x53, 0x4a)            # 01 I / S / J: segment boundaries (with 05 05 05)
# Boxes (notes/history.md Session 4). The record does not say which box shows it (the event code does), so a segment is
# classed by the shape of its Japanese:
#   dialogue (portrait box, pager 0x800684b0): text area 225 x 49 px = 3 lines; the pager shows a page at
#     every third newline, so a blank line in the Japanese only fills a page up. Japanese lines <= 13
#     full-width characters. English: wrapped at DIALOG px, \p = new page (newlines up to the page end).
#   wide (narration box 0x80068128: sized and centred on the text, up to 36 cells; biographies, endings):
#     any Japanese line longer than DIALOG_B bytes. English: wrapped at WIDE px, \p = a blank line.
DIALOG, WIDE, PAGE = 216, 288, 3
DIALOG_B = 28
CALL_PX, CALL_B = 40, 16               # guessed width / bytes of an inline call
# Name terms `02 v 64 / 65 / 66`: (bytes, px) of the longest English one in tl/records (Session 7:
# person "Dongxian Wenrong", nickname "Heavenly Master Lingying", place "Liangshan Marsh"); records.check
# fails when a name outgrows these.
NAME, NICK, PLACE = (16, 90), (24, 124), (15, 81)
EXPR_B, EXPR_PX = NAME


def term(tag):
    """(bytes, px) of a `{02..}` term."""
    t = tag.strip('{}')
    return NICK if t.endswith('65') else PLACE if t.endswith('66') or t == '020b64' else NAME
JP_EXPR_B = 8                          # Japanese names: 4 kanji
BIO = (15, 16)                         # biographies: person sheet page 3, 256 px, the panel has room for 6 lines
BIO_PX, BIO_LINES = 256, 6
HELP = (18, 19)                        # help (system menu -> ヘルプ): answers = 28-byte lines, 9 lines a page
HELP_PAGE = 9                          # (the Japanese fills a page with " " lines; the pager counts lines)
# The program expands a message into a buffer on the caller's stack (0x8003e0b0 / 0x8003e1e4(buf, id, ..)):
# 128 B at most call sites, 256 / 512 at some (Session 5). Which site shows which message is not known in
# general, so the English may use the smallest class that holds the Japanese.
BUFFERS = (128, 256, 512)
_TOK = re.compile(r'\{C(\d+)\}|\{(02[0-9a-f]+)\}')
_W = None


def is_struct(v):
    return v[:3] == msgfile.END or (v[:1] == b'\x01' and v[1] in STRUCT)


def items(rec):
    """Record -> [('code', bytes) | ('seg', [tokens])]; None if the record does not parse."""
    try:
        toks = msgfile.Parser(rec).tokens()
    except msgfile.ParseError:
        return None
    out, run = [], []

    def flush():
        if any(k == 't' for k, _ in run):
            out.append(('seg', list(run)))
        else:
            out.extend(('code', v) for _, v in run)
        run.clear()
    for k, v in toks:
        if k == 'c' and is_struct(v):
            flush()
            out.append(('code', v))
        else:
            run.append((k, v))
    flush()
    return out


def join(its):
    return b''.join(v if k == 'code' else b''.join(x for _, x in v) for k, v in its)


def inline(tokens):
    """The {C..} / {02..} tags a segment offers (list, with repeats)."""
    out = []
    for k, v in tokens:
        if k == 'c' and v[:2] == b'\x01C':
            out.append('{C%d}' % struct.unpack_from('<H', v, 2)[0])
        elif k == 'c' and v[:1] == b'\x02':
            out.append('{%s}' % v.hex())
    return out


def seg_str(tokens):
    """Readable Japanese of a segment (kana as full-width; calls as {C..}; ESC K / H hidden)."""
    s, kata = '', False
    for k, v in tokens:
        if k == 't':
            s += msgfile.kana(v.decode('cp932', 'replace'), kata)
        elif v == b'\n':
            s += '\\n'
        elif v[:2] == b'\x01C':
            s += '{C%d}' % struct.unpack_from('<H', v, 2)[0]
        elif v[:1] == b'\x1b':
            kata = v[1:2] == b'K' or (kata and v[1:2] not in b'H')
        else:
            s += '{%s}' % v.hex()
    return s


def segments(rec):
    """[tokens] of every segment of a record ([] if unparseable)."""
    return [v for k, v in items(rec) or [] if k == 'seg']


def inline_targets(blocks):
    """Ids of the messages called from inside a text segment (phrases printed inline: never wrapped)."""
    out = set()
    for recs in blocks:
        for r in recs:
            for seg in segments(r):
                out.update(int(t[2:-1]) for t in inline(seg) if t.startswith('{C'))
    return out


# ---------------------------------------------------------------- English
def widths():
    global _W
    if _W is None:
        try:
            import pixfont
            _W = {c: w for c, (_, w) in pixfont.glyphs().items()}
        except ImportError:
            _W = {}
    return _W


def word_px(w):
    W = widths()
    return sum((CALL_PX if m.group().startswith('{C') else term(m.group())[1]) if m.group().startswith('{')
               else W.get(m.group(), 8) for m in re.finditer(r'\{[^}]*\}|.', w))


def expanded(s, name=None):
    """Bytes of a segment string (tags as written by seg_str / the English) once its terms are printed
    (name = bytes of every term: the Japanese; None = the longest English of its kind)."""
    s = re.sub(r'\{02[0-9a-f]+\}', lambda m: 'x' * (name or term(m.group())[0]), s)
    s = re.sub(r'\{C\d+\}', 'x' * CALL_B, s)
    return len(s.replace('\\n', '\n').replace('\\p', '\n\n').encode('cp932', 'replace'))


SAME_CALLER = {i: 256 for i in range(4110, 4125)}   # place descriptions: one caller; the longest Japanese
                                                    # needs the 256-byte class (4112 alone is 127 bytes)


# Story events (Session 9): block 17 is played by the event runner 0x80083d58 (256 B on its stack, seen in the
# emulator); block 14's callers (0x80084328..0x80088670, CMD 0x800f6d94..) expand into the globals 0x800c8708 /
# 0x800c6480 (256 B each) or 256 B stack buffers. The one exception: CMD 0x800ef0a4 (ids 14246 / 14247, 104 B).
STORY = (14, 17)
SAME_CALLER.update({14246: 104, 14247: 104})


def buffer(tokens, block=None, rec=None):
    """Size of the message buffer a segment is known to fit (its Japanese does)."""
    if block in BIO:
        return 256
    if rec in SAME_CALLER:
        return SAME_CALLER[rec]
    if block in STORY:
        return 256
    n = expanded(seg_str(tokens), JP_EXPR_B)
    return next((b for b in BUFFERS if n < b), BUFFERS[-1])


def box(tokens, block=None):
    """(wrap px, lines a page or None) of a Japanese segment."""
    if block in BIO:
        return BIO_PX, None
    longest = 0
    for line in re.sub(r'\{[^}]*\}', '', seg_str(tokens)).split('\\n'):
        longest = max(longest, len(line.encode('cp932', 'replace')))
    if longest <= DIALOG_B:
        return DIALOG, HELP_PAGE if block in HELP else PAGE
    return WIDE, None


def wrap(en, px, page=None):
    """English -> list of lines (words wrapped at px; \\n kept; \\p = a blank line, or with page the
    blank lines that end the page)."""
    lines = []
    for n, p in enumerate(en.split('\\p')):
        if n:
            lines.extend([' ' if page == HELP_PAGE else ''] * ((-len(lines)) % page if page else 1))
        for para in p.strip(' ').split('\\n'):
            cur, x = [], 0
            for w in para.strip(' ').split(' '):
                add = word_px(w) + (widths().get(' ', 8) if cur else 0)
                if cur and x + add > px:
                    lines.append(' '.join(cur)); cur, x = [w], word_px(w)
                else:
                    cur.append(w); x += add
            lines.append(' '.join(cur))
    return lines


def encode(en, px=None, page=None):
    """English segment -> segment bytes (after check); px None = no wrap (phrases printed inline)."""
    if en == '~':
        return b''
    s = en.replace('\\s', '\x00')
    s = '\n'.join(wrap(s, px, page)) if px else s.replace('\\p', '\n\n').replace('\\n', '\n')
    s = s.replace('\x00', ' ')
    out, pos = bytearray(), 0
    for m in _TOK.finditer(s):
        out += s[pos:m.start()].encode('ascii')
        out += b'\x01C' + struct.pack('<H', int(m.group(1))) if m.group(1) else bytes.fromhex(m.group(2))
        pos = m.end()
    return bytes(out + s[pos:].encode('ascii'))


def check(tokens, en):
    """Errors of one English segment against its Japanese tokens."""
    if en == '~':
        return []
    errs = []
    plain = _TOK.sub('', en).replace('\\n', '').replace('\\p', '').replace('\\s', '')
    bad = sorted(set(c for c in plain if not (' ' <= c <= '~') or c in '{}\\'))
    if bad:
        errs.append('characters not allowed: %s' % ''.join(bad))
    have = inline(tokens)
    for t in set(m.group() for m in _TOK.finditer(en)):
        n = len(re.findall(re.escape(t), en))
        if n > have.count(t):
            errs.append('%s used %d times, Japanese has %d' % (t, n, have.count(t)))
    if '\n' in en or '\\n\\n' in en:
        errs.append('use \\p for a paragraph break')
    return errs
