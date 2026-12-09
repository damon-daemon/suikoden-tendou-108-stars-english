"""Check the clean disc and extract its files to extract/; write script/ (Japanese text dumps).

The disc images are symlinks in the project root (never modified):
  suikoden_track1.bin (data), suikoden_track2.bin (CD audio), suikoden.cue

usage: python3 tools/setup.py
"""
import hashlib, os, sys

sys.path.insert(0, os.path.dirname(__file__))
import iso

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLEAN = os.path.join(ROOT, 'suikoden_track1.bin')
CLEAN_SHA1 = '71b4083bff289acbe463fec6b5ca4925c244b42f'
AUDIO = [os.path.join(ROOT, 'suikoden_track2.bin')]
AUDIO_SHA1 = ['7c8508996d34d2a39fd75a8fab58e2c9b766b09b']
EXTRACT = os.path.join(ROOT, 'extract')


def sha1(path):
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        while chunk := f.read(1 << 24):
            h.update(chunk)
    return h.hexdigest()


def main():
    for p, want in [(CLEAN, CLEAN_SHA1)] + list(zip(AUDIO, AUDIO_SHA1)):
        got = sha1(p)
        if got != want:
            sys.exit('%s: SHA-1 %s does not match the clean dump (%s)' % (p, got, want))
    print('disc OK')
    d = iso.Disc(CLEAN)
    n = 0
    for name, lba, size in d.walk():
        if name.endswith('.DA') or name.startswith('STR/'):
            continue                     # CD-DA entry; movies are not needed
        p = os.path.join(EXTRACT, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(d.read(lba, size))
        n += 1
    print('%d files -> extract/' % n)
    import msgfile
    os.makedirs(os.path.join(ROOT, 'script'), exist_ok=True)
    msgfile.dump(os.path.join(ROOT, 'script', 'msg_dump.txt'))
    print('script/msg_dump.txt')


if __name__ == '__main__':
    main()
