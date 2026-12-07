#!/usr/bin/env python3
"""Dump memory via DISH 'BYTE <addr> LEN <len>' over telnet. Read-only.
usage: flash_dump.py <start_hex> <length_hex> <out.bin> [chunk_hex]"""
import sys, re, time
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from dish import Dish
LINE = re.compile(r'^([0-9A-F]{8}):((?: [0-9A-F]{2}|[0-9A-F]{2}(?= |\|))+)', re.M)
def parse(txt, start, length):
    buf = {}
    for m in re.finditer(r'^([0-9A-F]{8}):([0-9A-F ]{47,48})', txt, re.M):
        a = int(m.group(1), 16)
        for i, h in enumerate(m.group(2).split()):
            buf[a + i] = int(h, 16)
    out = bytearray()
    for a in range(start, start + length):
        if a not in buf: raise ValueError(f'missing byte at {a:08x}')
        out.append(buf[a])
    return bytes(out)
def read(d, addr, n, tries=3):
    for t in range(tries):
        txt = d.cmd(f'BYTE {addr:X} LEN {n:X}', w=10)
        try: return parse(txt, addr, n)
        except ValueError as e: err = e
    raise err
if __name__ == '__main__':
    start, length, out = int(sys.argv[1], 16), int(sys.argv[2], 16), sys.argv[3]
    chunk = int(sys.argv[4], 16) if len(sys.argv) > 4 else 0x1000
    d = Dish(); data = bytearray(); t0 = time.time()
    for a in range(start, start + length, chunk):
        n = min(chunk, start + length - a)
        data += read(d, a, n)
        if (a - start) % 0x10000 == 0:
            print(f'{a:08x} {len(data)/1024:.0f} KiB {time.time()-t0:.0f}s', flush=True)
            open(out, 'wb').write(data)
    open(out, 'wb').write(data)
    print(f'done {len(data)} bytes in {time.time()-t0:.0f}s')
