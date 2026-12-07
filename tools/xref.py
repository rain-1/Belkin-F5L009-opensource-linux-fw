#!/usr/bin/env python3
"""Tiny xref helper for the F5L009 main image (Thumb, base 0x2F66D0).

usage: xref.py <hex value or "string"> [context_insns]
Finds 32-bit literals equal to the value (or the address of a string),
then Thumb `ldr rX,[pc,#imm]` instructions that load them, and prints context.
"""
import struct, sys, re
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

import os
# IMG=loader selects the recovery loader (flash 0x10000, runs from RAM 0x46C80); default is the main app.
_IMGS = {'main': ('main_002f66d0.bin', 0x2F66D0), 'loader': ('loader_00046c80.bin', 0x46C80)}
_f, BASE = _IMGS[os.environ.get('IMG', 'main')]
d = open(__file__.rsplit('/', 2)[0] + '/fw/' + _f, 'rb').read()
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)

def lit_locs(val):
    return [m.start() for m in re.finditer(re.escape(struct.pack('<I', val)), d) if m.start() % 4 == 0]

def loaders(lit_off):
    """Thumb LDR (literal) 0x48xx: target = ((pc+4)&~3) + imm8*4."""
    out = []
    for back in range(0, 1024, 2):
        ins = lit_off - back
        if ins < 0:
            break
        hw = struct.unpack('<H', d[ins:ins + 2])[0]
        if hw >> 11 == 0b01001 and ((ins + 4) & ~3) + (hw & 0xFF) * 4 == lit_off:
            out.append(ins)
    return out

def show(off, before=8, after=8):
    start = max(0, off - before * 2)
    for i in md.disasm(d[start:off + after * 2], BASE + start):
        mark = '>>' if i.address == BASE + off else '  '
        print(f'{mark} {i.address:08x}: {i.mnemonic:8s} {i.op_str}')

if __name__ == '__main__':
    arg = sys.argv[1]
    if arg.startswith('"'):
        s = arg.strip('"').encode()
        vals = [BASE + m.start() for m in re.finditer(re.escape(s), d)]
    else:
        vals = [int(arg, 0)]
    for v in vals:
        for lo in lit_locs(v):
            for ins in loaders(lo):
                print(f'--- value 0x{v:x} literal @0x{BASE + lo:08x} loaded @0x{BASE + ins:08x}')
                show(ins)
