"""Text fields of the data files: DATA/CMNDATA.SK2 (items, traits, prefectures, persons) and
DATA/SCEDAT01-03.SK2 (scenario title, intro, playable heroes). Fixed-size fields, NUL-terminated,
0xcd fill; the English is written in place (room = field size - 1) until a names engine gives more.

CMNDATA.SK2: u32 section offsets [5] at 0, each section starts with a u16 count:
  item    0x14   148 B: u16 id, u8, name[17], u16, desc[121], 5 B stats
  trait   0x39e6  12 B: u8 id, name[11]                       (あばた ゆすり 意地っ張り 宴会 下戸 ...)
  pref    0x3ca0 20+n+1: u8 id, name[7], reading[10], u8, u8 n, n + 1 B (neighbours?)  (曾頭市 ｿｳﾄｳｼ ...)
  prefd   0x3e11 226 B: u16 id, name[7], reading[10], 6 B, desc[201]
  person  0x4b51 217+k: u16 id, name[9], reading[17], nick[9], nick reading[17], 9 B stats, bio[148],
                        2 * u16, u16 k, k B (ends at the file end)
SCEDATnn.SK2 section 0 (0x18): u8 scenario, title[81] (CRLF), 6 B (year...), intro[299] at 0x71,
  u16 n + n * (x, y) map points, u16 heroes at 0x1dc, then per hero (variable): u16 person, name[9], u8,
  base[7], 2 * u16, text[201], u16 x, u16 y, u16 k, k * 4 B.
Readings are half-width kana (sorting / furigana?): exported, not translated yet.
Hero names: the selection screen (SL 0x800e7760) reads a hero into a struct (name at +4, text at +0x1a) and
copies the name by strlen. patch_sl() makes it take the name from text + HERO_NAME instead, so a hero name has
24 chars, a base 25 and the text 149 (apply writes name and base into the tail of the text field; the text
itself is never shown).

tl/records/*.txt: "key<TAB>English" (key = file:table:index:field, e.g. cmn:person:012:name); "-" = keep.
  records.py export          -> script/records.json
  records.py show [PREFIX]
  records.py check           (English fits every field)
"""
import json, os, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXTRACT = os.path.join(ROOT, 'extract')
TL = os.path.join(ROOT, 'tl', 'records')
SCRIPT = os.path.join(ROOT, 'script', 'records.json')
FILES = {'cmn': 'DATA/CMNDATA.SK2', 'sc1': 'DATA/SCEDAT01.SK2', 'sc2': 'DATA/SCEDAT02.SK2',
         'sc3': 'DATA/SCEDAT03.SK2'}
# CMNDATA tables: name -> (section offset, record size (int or fn(data, offset)), fields {name: (offset, size)})
CMN = {
    'item': (0x14, 148, {'name': (3, 17), 'desc': (22, 121)}),
    'trait': (0x39e6, 12, {'name': (1, 11)}),
    'pref': (0x3ca0, lambda d, o: 21 + d[o + 19], {'name': (1, 7), 'reading': (8, 10)}),
    'prefd': (0x3e11, 226, {'name': (2, 7), 'reading': (9, 10), 'desc': (25, 201)}),
    'person': (0x4b51, lambda d, o: 217 + struct.unpack_from('<H', d, o + 215)[0],
               {'name': (2, 9), 'reading': (11, 17), 'nick': (28, 9), 'nickreading': (37, 17), 'bio': (63, 148)}),
}
NOTL = ('reading', 'nickreading')          # never translated: the game does not use them
# The loaders in SL.BIN (person 0x800e6c2c, pref 0x800e6944, prefd 0x800e6ac0) read a record field by field
# into one stack frame and build the name from the C string there; the kana reading that follows the name
# is read but never used. So an English name may run on into the reading (Session 5).
SPILL = {'cmn:person': {'name': 'reading', 'nick': 'nickreading'}, 'cmn:pref': {'name': 'reading'},
         'cmn:prefd': {'name': 'reading'}}


HERO_NAME = 176                         # offset of the English hero name inside text[201]
HERO_BASE = 150                         # offset of the hero's base (place name) there; the text itself is
                                        # never shown (its getter SL 0x800dfc10 has no caller): room 149 B
SL_NAME = (0x800e7818, 0x26330004)      # SL.BIN: addiu s3, s1, 4 (the name the String is made from)
SL_BASE = (0x800e7888, 0x2633000e)      # addiu s3, s1, 0xe (the base)
OVL_BASE = 0x800deb10


def patch_sl(sl):
    """SL.BIN (bytearray): hero names come from the tail of the hero text."""
    for (va, old), at in ((SL_NAME, HERO_NAME), (SL_BASE, HERO_BASE)):
        o = va - OVL_BASE
        assert struct.unpack_from('<I', sl, o)[0] == old
        struct.pack_into('<I', sl, o, 0x26330000 | 0x1a + at)


def room(k, size, sizes):
    """Bytes for the English of field k (with its NUL): its own size + the reading it may spill into."""
    head, _, f = k.rpartition(':')
    if ':hero:' in k:
        return {'name': 201 - HERO_NAME, 'base': HERO_NAME - HERO_BASE, 'text': HERO_BASE}[f]
    spill = SPILL.get(head.rsplit(':', 1)[0], {}).get(f)
    return size + sizes[head + ':' + spill] if spill else size


def fields(key, data):
    """[(key, offset, size)] of every text field of a data file."""
    out = []
    if key == 'cmn':
        secs = list(struct.unpack_from('<5I', data, 0)) + [len(data)]
        for (t, (sec, size, fs)), end in zip(CMN.items(), secs[1:]):
            assert sec in secs, t
            r = sec + 2
            for i in range(struct.unpack_from('<H', data, sec)[0]):
                for f, (o, n) in fs.items():
                    out.append(('cmn:%s:%03d:%s' % (t, i, f), r + o, n))
                r += size if isinstance(size, int) else size(data, r)
            assert r == end, t
        return out
    out += [(key + ':title', 0x19, 81), (key + ':intro', 0x71, 299)]
    o = 0x1de
    for k in range(struct.unpack_from('<H', data, 0x1dc)[0]):
        out += [('%s:hero:%d:name' % (key, k), o + 2, 9), ('%s:hero:%d:base' % (key, k), o + 12, 7),
                ('%s:hero:%d:text' % (key, k), o + 23, 201)]
        o += 230 + 4 * struct.unpack_from('<H', data, o + 228)[0]
    assert o == struct.unpack_from('<I', data, 4)[0], key
    return out


def load(key):
    return open(os.path.join(EXTRACT, FILES[key]), 'rb').read()


def jp(data, o, size):
    b = data[o:o + size]
    assert 0 in b, 'unterminated field at %#x' % o
    return b[:b.index(0)]


def vis(b):
    return b.decode('cp932').replace('\r\n', '\\n')


def encode(en):
    """English -> bytes: ASCII; \\n = CRLF."""
    b = en.replace('\\n', '\r\n').encode('ascii')
    if any(c < 0x20 and c not in (0x0d, 0x0a) for c in b):
        raise ValueError('control character in %r' % en)
    return b


def rows():
    out = []
    for key in FILES:
        data = load(key)
        fs = fields(key, data)
        sizes = {k: size for k, _, size in fs}
        for k, o, size in fs:
            if k.rsplit(':', 1)[1] not in NOTL:
                out.append({'key': k, 'jp': vis(jp(data, o, size)), 'room': room(k, size, sizes) - 1})
    return out


def export():
    os.makedirs(os.path.dirname(SCRIPT), exist_ok=True)
    rs = rows()
    json.dump(rs, open(SCRIPT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('%d fields -> %s' % (len(rs), SCRIPT))


def load_tl():
    out = {}
    for fn in sorted(os.listdir(TL)) if os.path.isdir(TL) else []:
        if fn.endswith('.txt'):
            for n, line in enumerate(open(os.path.join(TL, fn), encoding='utf-8'), 1):
                line = line.rstrip('\n')
                if not line or line.startswith('#'):
                    continue
                k, sep, en = line.partition('\t')
                if not sep:
                    raise ValueError('%s:%d: not key<TAB>English' % (fn, n))
                out[k] = en
    return out


def apply(key, data, tl=None):
    """Write the English of tl/records into one data file (bytes). Returns (new bytes, fields written)."""
    tl = load_tl() if tl is None else tl
    out, n, errors = bytearray(data), 0, []
    fs = fields(key, data)
    sizes = {k: size for k, _, size in fs}
    for k, o, size in fs:
        en = tl.get(k)
        if en is None or en == '-':
            if ':hero:' in k and k.endswith(':name'):    # untranslated: the Japanese name moves to the tail too
                t = o + 21
                out[t + HERO_NAME:t + HERO_NAME + 9] = data[o:o + 9]
            elif ':hero:' in k and k.endswith(':base'):
                t = o + 11
                out[t + HERO_BASE - 1] = 0               # ends the (never shown) hero text
                out[t + HERO_BASE:t + HERO_BASE + 7] = data[o:o + 7]
            continue
        if k.rsplit(':', 1)[1] in NOTL:
            errors.append('%s: readings are not translated' % k)
            continue
        size = room(k, size, sizes)
        try:
            b = encode(en)
        except (ValueError, UnicodeError) as e:
            errors.append('%s: %s' % (k, e))
            continue
        if len(b) > size - 1:
            errors.append('%s: %d bytes, room %d' % (k, len(b), size - 1))
            continue
        if ':hero:' in k and k.endswith(':name'):        # a short copy in place, the whole name in the text tail
            out[o:o + 9] = (b[:8] + b'\0' + bytes([0xcd]) * 9)[:9]
            o += 21 + HERO_NAME
        elif ':hero:' in k and k.endswith(':base'):
            out[o:o + 7] = (b[:6] + b'\0' + bytes([0xcd]) * 7)[:7]
            out[o + 11 + HERO_BASE - 1] = 0             # ends an untranslated hero text
            o += 11 + HERO_BASE
        out[o:o + size] = (b + b'\0' + bytes([0xcd]) * size)[:size]
        n += 1
    if errors:
        raise ValueError('\n'.join(errors))
    return bytes(out), n


def check():
    tl = load_tl()
    known = {k for key in FILES for k, _, _ in fields(key, load(key))}
    bad = [k for k in tl if k not in known]
    n = sum(apply(key, load(key), tl)[1] for key in FILES)
    if bad:
        sys.exit('unknown keys: ' + ' '.join(bad[:20]))
    import text                              # the script's name terms assume these sizes (text.term)
    W = text.widths()
    for k, en in tl.items():
        lim = (text.NICK if k.endswith(':nick') else text.NAME if ':person:' in k and k.endswith(':name')
               else text.PLACE if k.startswith('cmn:pref') and k.endswith(':name') else None)
        px = sum(W.get(c, 8) for c in en)
        if lim and (len(en) > lim[0] or px > lim[1]):
            sys.exit('%s: "%s" is %d chars / %d px, text.py assumes %d / %d' % ((k, en, len(en), px) + lim))
    print('ok: %d fields' % n)


def main():
    a = sys.argv[1:]
    cmd = a[0] if a else 'show'
    if cmd == 'export':
        export()
    elif cmd == 'show':
        tl = load_tl()
        for r in rows():
            if len(a) < 2 or r['key'].startswith(a[1]):
                print('%s\t%s\t(%d)%s' % (r['key'], r['jp'], r['room'], '\t' + tl[r['key']] if r['key'] in tl else ''))
    elif cmd == 'check':
        check()
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
