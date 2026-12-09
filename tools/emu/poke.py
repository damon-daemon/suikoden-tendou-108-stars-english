"""poke.py : write this build's patches into the running emulator's RAM, so a state made on an older build
runs the current program / strings without a cold boot (restart.sh with POKE=1 runs it after the state
has loaded). Written through the GDB server (CPU halted meanwhile; the JIT drops stale blocks):
  - the program: every byte the build changed from the clean exe (code, strings, VWF, tables), up to the bss;
  - the overlay that is loaded at 0x800deb10 (found by its id, the first u32): the bytes the build changed + a grown tail;
  - MSG block 0 (resident at 0x80110000). The current block N (gp+0x422) is set to none, so the next message
    rereads its block from the disc (a state keeps the old build's block in RAM: wrong text, even a hang). Graphics in VRAM are not updated;
  - the game's file cache (0x800c6ce0.., disc position + size of every file opened so far): files that the
    build moved (the MSG files after any text change) would be read from their old sectors."""
import os, re, sys

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
sys.path.insert(0, os.path.join(D, '..'))
import iso, ram, gdbmem, progstr, setup, msgfile

ROOT = os.path.abspath(os.path.join(D, '..', '..'))


GAP = 32


def diff_runs(base, new, old, m, runs, const=0):
    """Bytes to write: inside the areas the build changed (new != old, old shorter: the tail counts; changed
    bytes less than GAP apart are one area, because a new byte may equal the old one by chance while the RAM
    holds an older build's byte) and in the first `const` bytes (code: never game state), where RAM != new."""
    last = -GAP
    area = bytearray(len(new))
    for k in range(len(new)):
        if k >= len(old) or new[k] != old[k]:
            if k - last < GAP:
                area[last:k] = b'\1' * (k - last)
            area[k] = 1
            last = k
    for k in range(len(new)):
        a = base + k
        if (area[k] or k < const) and m[a & 0x1fffff] != new[k]:
            if runs and runs[-1][2] is new and a == runs[-1][1]:
                runs[-1][1] = a + 1
            else:
                runs.append([a, a + 1, new, base])


def main():
    en = iso.Disc(os.path.join(ROOT, 'build', 'suikoden_en_track1.bin'))
    jp = iso.Disc(setup.CLEAN)
    er, jr = en.records(), jp.records()
    m = ram.ram()
    runs = []
    n = progstr.PROG_END - 0x80010000
    diff_runs(0x80010000, en.file(iso.EXE_NAME, er)[0x800:0x800 + n], jp.file(iso.EXE_NAME, jr)[0x800:0x800 + n], m, runs,
              progstr.PROG_CODE[1] - 0x80010000)
    o = progstr.OVL_BASE & 0x1fffff
    for tag in progstr.OVERLAYS:
        old = jp.file(progstr.ovl_name(tag), jr)
        if m[o:o + 4] == old[:4]:               # u32 overlay id (the strings after it change with the build)
            diff_runs(progstr.OVL_BASE, en.file(progstr.ovl_name(tag), er), old, m, runs)
            print('overlay', tag)
    b0 = en.file(msgfile.name(0), er)
    b0 = b0[:0x2800]
    diff_runs(0x80110000, b0, b'', m, runs)
    # the game's cache of the files it has opened (48 B entries: path[24], BCD min / sec / frame, 0, u32 size,
    # name[16]): a state made on another build has the old places of the files that moved
    bcd = lambda v: v // 10 << 4 | v % 10
    fix = []
    for mm in re.finditer(rb'\\[A-Z0-9_\\]+\.[A-Z0-9]+;1\0', bytes(m[0xc0000:0xd0000])):
        a = 0xc0000 + mm.start()
        r = er.get(mm.group()[1:-3].decode().replace('\\', '/'))
        if r is None or m[a + 32:a + 48].split(b'\0')[0] != mm.group()[:-1].split(b'\\')[-1]:
            continue
        f = r.lba + 150
        new = bytes([bcd(f // 4500), bcd(f // 75 % 60), bcd(f % 75), 0]) + r.size.to_bytes(4, 'little')
        if bytes(m[a + 24:a + 32]) != new:
            fix.append((0x80000000 + a + 24, new))
    g = gdbmem.G()
    for a, new in fix:
        assert g.cmd('M%x,8:%s' % (a, new.hex())) == 'OK'
    print('file cache: %d entries updated' % len(fix))
    n = 0
    for a, b, new, base in runs:
        while a < b:
            k = min(b - a, 0x200)
            r = g.cmd('M%x,%x:%s' % (a, k, new[a - base:a - base + k].hex()))
            assert r == 'OK', r
            a += k; n += k
    assert g.cmd('M800aea5e,2:ffff') == 'OK'      # current block N (gp+0x422) = none: the next message rereads it
    g.resume()
    print('poked %d B in %d runs' % (n, len(runs)))


if __name__ == '__main__':
    main()
