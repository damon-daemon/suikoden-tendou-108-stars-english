"""Translation files for MSG/MSGnn.BIN: show, apply, check, stats; used by build.py.

tl/msg/NN.txt holds the English (no Japanese) of block NN, one entry per segment (text.py):

    # comment (a line starting with #)
    @<id>            segment 0 of message <id> (= block * 1000 + index)
    @<id>.<n>        segment n (a record holds the same line for several speech types, one segment each)
    English text, possibly over several physical lines (joined with spaces).

Inline syntax: see text.py ({C14027} calls, {020264} names / numbers, \\n, \\p, \\s, ~ = empty).
The game wraps nothing by itself: build.py wraps every segment at the width of its box (text.box), except
the messages other messages print inline.

Translation memory: a segment without English takes the English of a segment with the same Japanese
(explicit English always wins).

usage:
    tl.py show  NN [from] [to] [--todo]   # Japanese segments (from / to = record indexes)
    tl.py apply NN batch.txt              # validate a batch, merge it into tl/msg/NN.txt
    tl.py check [NN]                      # validate everything in tl/ (and the block sizes)
    tl.py stats
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(__file__))
import msgfile, setup, text

TL_MSG = os.path.join(setup.ROOT, 'tl', 'msg')
_REC = re.compile(r'@(\d+)(?:\.(\d+))?\s*$')


def load_blocks():
    """Japanese record lists (from extract/)."""
    return [msgfile.records(b) for b in msgfile.blocks()]


def jp_block(blocks, b):
    """{(id, n): segment tokens} of block b."""
    out = {}
    for i, r in enumerate(blocks[b]):
        for n, seg in enumerate(text.segments(r)):
            out[(b * 1000 + i, n)] = seg
    return out


# ---------------------------------------------------------------- tl files
def tl_path(b):
    return os.path.join(TL_MSG, '%02d.txt' % b)


def parse_tl(path):
    """-> {(id, n): English}"""
    out, key, buf = {}, None, []

    def flush():
        if key is not None:
            out[key] = ' '.join(x.strip() for x in buf if x.strip())
    if not os.path.exists(path):
        return out
    for ln in open(path, encoding='utf-8'):
        ln = ln.rstrip('\n')
        if ln.startswith('#'):
            continue
        m = _REC.match(ln)
        if m:
            flush()
            key, buf = (int(m.group(1)), int(m.group(2) or 0)), []
            if key in out:
                raise ValueError('%s: @%d.%d twice' % (path, *key))
        elif key is not None:
            buf.append(ln)
        elif ln.strip():
            raise ValueError('%s: text before the first @ line: %r' % (path, ln))
    flush()
    return out


def write_tl(b, recs):
    os.makedirs(TL_MSG, exist_ok=True)
    with open(tl_path(b), 'w', encoding='utf-8') as f:
        for (mid, n) in sorted(recs):
            f.write('@%d%s\n%s\n\n' % (mid, '.%d' % n if n else '', recs[(mid, n)]))


def load_tls(only=None):
    return {b: parse_tl(tl_path(b)) for b in range(msgfile.NBLK) if only is None or b == only}


def memory(jps, tls):
    """{Japanese string: English} from every explicit segment."""
    tm = {}
    for b, recs in tls.items():
        for k, en in recs.items():
            if k in jps.get(b, {}):
                tm.setdefault(text.seg_str(jps[b][k]), en)
    return tm


def warn(b, k, toks, en):
    """Warnings of one segment in a wide box (text.box; dialogue pages by itself): more lines than the
    Japanese + 1."""
    px, page = text.box(toks, k[0] // 1000)
    if en == '~' or page:
        return []
    lines = len(text.wrap(en, px))
    if k[0] // 1000 in text.BIO:
        return ['@%d.%d: %d lines, the biography panel has %d' % (*k, lines, text.BIO_LINES)] * (lines > text.BIO_LINES)
    jl = text.seg_str(toks).count('\\n') + 1
    if lines > jl + 1:
        return ['@%d.%d: %d lines (Japanese %d)' % (*k, lines, jl)]
    return []


# ---------------------------------------------------------------- build
def english_blocks(blocks, tls=None):
    """Japanese record lists -> (record lists with the English segments, translated count, errors)."""
    tls = tls if tls is not None else load_tls()
    jps = {b: jp_block(blocks, b) for b in range(len(blocks))}
    tm = memory(jps, tls)
    out, errs, done = [], [], 0
    phrases = text.inline_targets(blocks)
    for b, recs in enumerate(blocks):
        en_b = tls.get(b, {})
        errs += ['@%d.%d: no such segment' % k for k in en_b if k not in jps[b]]
        new = []
        for i, r in enumerate(recs):
            its = text.items(r)
            if its is None:
                new.append(r); continue
            n = 0
            for j, (kind, v) in enumerate(its):
                if kind != 'seg':
                    continue
                key = (b * 1000 + i, n)
                n += 1
                en = en_b.get(key, tm.get(text.seg_str(v)))
                if en is None:
                    continue
                es = text.check(v, en)
                if en != '~' and key[0] not in phrases:
                    px, page = text.box(v, b)
                    size = text.expanded('\\n'.join(text.wrap(en, px, page)))
                    room = text.buffer(v, b, key[0])
                    if size >= room:
                        es.append('%d bytes with names, the message buffer has %d' % (size, room))
                if es:
                    errs += ['@%d.%d: %s' % (*key, e) for e in es]
                    continue
                its[j] = ('code', text.encode(en, *((None,) if b * 1000 + i in phrases else text.box(v, b))))
                done += 1
            new.append(text.join(its))
        out.append(new)
    return out, done, errs


# ---------------------------------------------------------------- commands
def show(b, a=0, z=None, todo=False):
    blocks = load_blocks()
    jp = jp_block(blocks, b)
    tls = load_tls()
    recs = tls[b]
    tm = memory({c: jp_block(blocks, c) for c in tls if tls[c]}, tls)
    calls = set()
    for (mid, n), toks in sorted(jp.items()):
        i = mid % 1000
        if i < a or (z is not None and i > z):
            continue
        s = text.seg_str(toks)
        if todo and ((mid, n) in recs or s in tm):
            continue
        print('@%d%s\n%s\n' % (mid, '.%d' % n if n else '', s))
        calls.update(int(m.group(1)) for m in re.finditer(r'\{C(\d+)\}', s))
    if calls:
        print('# calls:')
        for c in sorted(calls):
            print('#   {C%d} = %s' % (c, legend(blocks, tls, c, tm=tm)[:240]))


def legend(blocks, tls, c, depth=0, tm=None):
    """What call c prints: its alternatives (English if translated, else Japanese); a record without
    text of its own shows where it branches (-> C4 = ...)."""
    b = c // 1000
    segs = jp_block(blocks, b)
    en = tls.get(b, {})
    if tm is None:
        tm = memory({c: jp_block(blocks, c) for c in tls if tls[c]}, tls)
    alts = [en.get(k) or tm.get(text.seg_str(t), text.seg_str(t)) for k, t in sorted(segs.items()) if k[0] == c]
    if alts:
        return ' | '.join(alts)
    if depth > 1 or c % 1000 >= len(blocks[b]):
        return '?'
    outs = []
    for kind, v in msgfile.Parser(blocks[b][c % 1000]).tokens():
        if kind == 'c' and v[:1] == b'\x01' and v[1] in (0x43, 0x4a):
            t = int.from_bytes(v[2:4], 'little')
            if 'C%d' % t not in outs:
                outs.append('C%d' % t)
    if not outs:
        ex = sorted(set('{%s}' % v.hex() for kind, v in msgfile.Parser(blocks[b][c % 1000]).tokens()
                        if kind == 'c' and v[:1] == b'\x02'))
        return 'a name/value: ' + ' | '.join(ex) if ex else '(nothing)'
    return 'branches to ' + ', '.join('%s = %s' % (o, legend(blocks, tls, int(o[1:]), depth + 1, tm)[:60])
                                      for o in outs)


def apply(b, batch):
    blocks = load_blocks()
    jp = jp_block(blocks, b)
    new = parse_tl(batch)
    errs = []
    for k, en in new.items():
        if k not in jp:
            errs.append('@%d.%d: no such segment in block %d' % (*k, b))
        else:
            errs += ['@%d.%d: %s' % (*k, x) for x in text.check(jp[k], en)]
    if errs:
        sys.exit('\n'.join(errs) + '\n%d errors, nothing written' % len(errs))
    for k, en in new.items():
        for w in warn(b, k, jp[k], en):
            print('warning ' + w)
    recs = parse_tl(tl_path(b))
    recs.update(new)
    write_tl(b, recs)
    print('block %d: %d segments merged (%d in file)' % (b, len(new), len(recs)))


def check(only=None):
    blocks = load_blocks()
    tls = load_tls(only)
    out, done, errs = english_blocks(blocks, tls)
    for b, recs in tls.items():
        jp = jp_block(blocks, b)
        for k, en in sorted(recs.items()):
            if k in jp:
                for w in warn(b, k, jp[k], en):
                    print('warning ' + w)
    try:
        sp, _host = msgfile.split_blocks(out)
        print('%d blocks after the split, %d bytes' % (len(sp), sum(len(msgfile.build_block(r)) for r in sp)))
    except ValueError as e:
        errs.append(str(e))
    print('\n'.join(errs))
    print('%d segments translated, %d errors' % (done, len(errs)))
    return not errs


def stats():
    blocks = load_blocks()
    tls = load_tls()
    jps = {b: jp_block(blocks, b) for b in range(msgfile.NBLK)}
    tm = memory(jps, tls)
    tot = done = 0
    for b in range(msgfile.NBLK):
        n = len(jps[b])
        d = sum(1 for k, t in jps[b].items() if k in tls[b] or text.seg_str(t) in tm)
        tot, done = tot + n, done + d
        print('block %02d: %5d / %5d' % (b, d, n))
    print('total   : %5d / %5d (%.1f%%)' % (done, tot, 100.0 * done / max(tot, 1)))


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == 'show':
        nums = [int(x) for x in a[2:] if not x.startswith('--')]
        show(int(a[1]), *(nums + [0, None])[:2], todo='--todo' in a)
    elif a[0] == 'apply':
        apply(int(a[1]), a[2])
    elif a[0] == 'check':
        sys.exit(0 if check(int(a[1]) if len(a) > 1 else None) else 1)
    elif a[0] == 'stats':
        stats()
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
