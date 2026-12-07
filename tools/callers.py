#!/usr/bin/env python3
"""Find Thumb BL call sites targeting an address in the main image. usage: callers.py <addr_hex>..."""
import sys, struct
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import xref
d, B = xref.d, xref.BASE
def bl_target(o):
    h1, h2 = struct.unpack('<HH', d[o:o + 4])
    if h1 >> 11 == 0b11110 and h2 >> 11 == 0b11111:
        off = ((h1 & 0x7FF) << 12) | ((h2 & 0x7FF) << 1)
        if off & 0x400000: off -= 0x800000
        return B + o + 4 + off
def callers(t):
    return [B + o for o in range(0, len(d) - 4, 2) if bl_target(o) == t]
def fstart(a):
    o = a - B
    while o > 0:
        o -= 2
        if struct.unpack('<H', d[o:o + 2])[0] & 0xFF00 == 0xB500: return B + o
if __name__ == '__main__':
    for a in sys.argv[1:]:
        t = int(a, 16)
        for c in callers(t):
            print(f'0x{t:x} called from 0x{c:x} (func ~0x{fstart(c):x})')
