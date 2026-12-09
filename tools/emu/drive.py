"""Input that checks it was taken: press a key, wait, compare screenshots; press again if the screen
did not change (the game ignores keys while it animates / loads, and those times vary).

  drive.py KEY[:MINPX[:SETTLE]] ...   each step: retry KEY (up to 12 times) until at least MINPX
                                      pixels (default 300) differ from the screen before it;
                                      SETTLE = seconds to wait after each press (default 1),
                                      then until the screen is still
  drive.py --shot out.png ...         screenshot at the end
Keys as in hpress.sh (X confirm, Z cancel, Return Start, Up/Down/Left/Right, ...).
Exit status 1 if a step never changed the screen.
"""
import os, subprocess, sys, tempfile, time

from PIL import Image, ImageChops

D = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix='drive_')


def shot(name):
    path = os.path.join(TMP, name)
    for _ in range(3):
        if subprocess.run([D + '/hshot.sh', path], capture_output=True).returncode == 0:
            return Image.open(path).convert('L')
    sys.exit('drive: no screenshot')


def changed(a, b):
    if a.size != b.size:
        return 1 << 30
    return sum(ImageChops.difference(a, b).point(lambda v: 1 if v > 24 else 0).histogram()[1:])


def stable(limit=30):
    """Screenshot once the screen stops changing (three shots in a row alike, not black: loads go
    through black screens; up to ~limit tries)."""
    a, same = shot('s0.png'), 0
    for _ in range(limit):
        time.sleep(0.5)
        b = shot('s1.png')
        same = same + 1 if changed(a, b) < 20 and b.getextrema()[1] > 40 else 0
        if same >= 2:
            return b
        a = b
    return b


def press(key, minpx=300, settle=1.0, tries=12):
    before = stable()
    for i in range(tries):
        subprocess.run([D + '/hpress.sh', '/dev/null', key], check=True)
        time.sleep(settle)
        n = changed(before, stable())
        if n >= minpx:
            print('%s: taken (try %d, %d px)' % (key, i + 1, n))
            return True
    print('%s: screen never changed' % key)
    return False


def main(args):
    out = None
    if args[:1] == ['--shot']:
        out, args = args[1], args[2:]
    ok = True
    for step in args:
        f = step.split(':')
        ok = press(f[0], int(f[1]) if len(f) > 1 and f[1] else 300,
                   float(f[2]) if len(f) > 2 else 1.0)
        if not ok:
            break
    if out:
        subprocess.run([D + '/hshot.sh', out])
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
