"""Log calls of a function: break at ADDR, print ra and a0-a3, continue (until N hits or T seconds).
usage: bplog.py ADDR [N] [T]   (the game runs on between hits; drive it from another shell)"""
import socket, sys, time
sys.path.insert(0, __import__('os').path.dirname(__file__))
from gdbmem import G


def regs(g):
    h = g.cmd('g').split('x')[0]
    return [int.from_bytes(bytes.fromhex(h[i * 8:i * 8 + 8]), 'little') for i in range(len(h) // 8)]


def main():
    addr = int(sys.argv[1], 16)
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 50
    t = float(sys.argv[3]) if len(sys.argv) > 3 else 60
    g = G()
    g.cmd('Z0,%x,4' % addr)
    end = time.time() + t
    hits = 0
    g.s.settimeout(1)
    g.s.sendall(b'$c#63')
    while hits < n and time.time() < end:
        try:
            g._recv()
        except (socket.timeout, TimeoutError):
            continue
        r = regs(g)
        print('ra %08x a0 %x a1 %x a2 %x a3 %x' % (r[31], r[4], r[5], r[6], r[7]), flush=True)
        hits += 1
        g.s.sendall(b'$c#63')
    g.s.settimeout(5)
    try:
        g.s.sendall(b'\x03'); g._recv()
    except Exception:
        pass
    g.cmd('z0,%x,4' % addr)
    g.resume()


if __name__ == '__main__':
    main()
