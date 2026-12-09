"""Rebuild track 1 of the disc with the translation and produce a patch.

Output: build/suikoden_en_track1.bin, a copy of the audio track 2 and a .cue next to them (boots in an
emulator), and build/suikoden_en.xdelta (clean track 1 -> English track 1; the audio track is unchanged).

usage: .venv/bin/python tools/build.py [--split LIMIT] [--grow FILE] [clean_track1.bin] [out_track1.bin]
  --split LIMIT  dev test: split the script at a lower block limit (overflow blocks + J stubs)
  --grow FILE    dev test: append 64 KB to FILE (iso path) so it moves after the last data file
"""
import os, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(__file__))
import gfx, iso, menus, msgfile, progstr, records, setup, tl, vwf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'build', 'suikoden_en_track1.bin')
FIXED = (iso.EXE_NAME,)                  # must keep their place


def build_files(disc, recs, limit=msgfile.BLOCK_MAX):
    """{iso path: bytes} of every rebuilt file."""
    clean = progstr.disc_files(disc, recs)
    prog = {t: bytearray(v) for t, v in clean.items()}
    n, moved, pool = progstr.apply(prog, clean, progstr.RESIDENT)
    print('progstr: %d strings (%d moved); free %s; overlays grown %s' % (
        n, moved, dict(pool.room()), {t: e - progstr.OVL_BASE - len(clean[t]) for t, e in pool.grown.items()}))
    menus.apply(menus.images(prog))
    records.patch_sl(prog['SL'])
    exe = prog.pop('PROG')
    blocks = [msgfile.records(disc.file(msgfile.name(b), recs)) for b in range(msgfile.NBLK)]
    blocks, done, errs = tl.english_blocks(blocks)
    if errs:
        sys.exit('\n'.join(errs))
    blocks, host = msgfile.split_blocks(blocks, limit)
    msg, vtab = msgfile.build(blocks, host)
    msgfile.patch_exe(exe, vtab)
    vwf.apply(exe)
    print('MSG: %d segments, %d blocks, %d bytes' % (done, len(blocks), sum(len(v) for v in msg.values())))
    out = {iso.EXE_NAME: bytes(exe)}
    out.update((progstr.ovl_name(t), bytes(v)) for t, v in prog.items() if v != clean[t])
    out.update(msg)
    rtl, nrec = records.load_tl(), 0
    for key, path in records.FILES.items():
        data, n = records.apply(key, disc.file(path, recs), rtl)
        nrec += n
        if data != disc.file(path, recs):
            out[path] = data
    print('records: %d fields' % nrec)
    pics, npic = gfx.apply(lambda path: disc.file(path, recs))
    out.update(pics)
    print('graphics: %d redrawn' % npic)
    return out


def write(clean, out, files):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    moved = iso.write_image(clean, out, files)
    print('rebuilt %s%s' % (out, ' (moved: %s)' % ', '.join(moved) if moved else ''))
    if set(moved) & set(FIXED):
        sys.exit('%s moved on the disc' % ', '.join(set(moved) & set(FIXED)))
    iso.verify(out, files)
    audio = []
    for t, src in enumerate(setup.AUDIO, 2):
        dst = out.replace('_track1.bin', '_track%d.bin' % t)
        if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src):
            shutil.copyfile(src, dst)
        audio.append(dst)
    iso.write_cue(out.replace('_track1.bin', '.cue'), out, audio)
    patch = os.path.join(os.path.dirname(out), 'suikoden_en.xdelta')
    try:
        subprocess.run(['xdelta3', '-e', '-f', '-9', '-S', 'djw', '-B', str(1 << 28), '-s', clean, out, patch],
                       check=True)
        print('patch %s (%d bytes)' % (patch, os.path.getsize(patch)))
    except FileNotFoundError:
        print('xdelta3 not installed; skipped patch')
    return moved


def main():
    args, grow, limit = sys.argv[1:], None, msgfile.BLOCK_MAX
    while args[:1] in (['--grow'], ['--split']):
        if args[0] == '--grow':
            grow = args[1]
        else:
            limit = int(args[1], 0)
        args = args[2:]
    clean = args[0] if args else setup.CLEAN
    out = args[1] if len(args) > 1 else OUT
    disc = iso.Disc(clean)
    recs = disc.records()
    files = build_files(disc, recs, limit)
    if grow:
        files[grow] = files.get(grow) or disc.file(grow, recs)
        files[grow] += bytes(0x10000)
    write(clean, out, files)


if __name__ == '__main__':
    main()
