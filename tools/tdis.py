#!/usr/bin/env python3
"""Disassemble Thumb code from the main image with literal/string annotations.
usage: tdis.py <start_hex> <len_hex>"""
import sys, struct
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import xref
d, B = xref.d, xref.BASE
w = lambda a: struct.unpack('<I', d[a - B:a - B + 4])[0]
def s(v):
    if B <= v < B + len(d):
        t = d[v - B:v - B + 48].split(b'\0')[0]
        if len(t) > 2 and all(32 <= c < 127 or c in (9, 10, 13) for c in t):
            return repr(t.decode())
    return ''
def dis(a, n):
    for i in xref.md.disasm(d[a - B:a - B + n], a):
        extra = ''
        if i.mnemonic == 'ldr' and '[pc, #' in i.op_str:
            lit = ((i.address + 4) & ~3) + int(i.op_str.split('#')[1].rstrip(']'), 16)
            if B <= lit < B + len(d):
                v = w(lit); extra = f'   ; =0x{v:x} {s(v)}'
        print(f'{i.address:08x}: {i.mnemonic:8s} {i.op_str}{extra}')
if __name__ == '__main__':
    dis(int(sys.argv[1], 16), int(sys.argv[2], 16))
