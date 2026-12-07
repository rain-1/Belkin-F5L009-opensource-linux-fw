#!/usr/bin/env python3
"""Load a raw ARM binary into hub RAM via the recovery loader and run it (FLDP cmd 10 WRITE + cmd 11 GO).
Hub must be in recovery-loader mode (short reset press at power-on). Needs ./.rawpython (cap_net_raw).
SAFETY: only addresses inside the uncached RAM alias window below are accepted, so flash can't be hit.
usage: fldp_run.py <payload.bin> [load_addr_hex=2F00000] [--nogo]"""
import struct, sys, time
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import fldp

RAM_LO, RAM_HI = 0x02800000, 0x03000000          # uncached alias of physical RAM 8..16 MB
CHUNK = 1024

def write(s, me, addr, data, tries=5):
    assert RAM_LO <= addr and addr + len(data) <= RAM_HI, f'refusing write outside RAM window: {addr:#x}'
    for _ in range(tries):                     # memcpy is idempotent, so resending is safe
        src, r = fldp.xfer(s, me, 10, struct.pack('>BII', 0, addr, len(data)) + data)
        if r is not None and r[:2] == b'\0\0': return
    raise RuntimeError(f'write {addr:#x} failed after {tries} tries')

def go(s, me, addr):
    assert RAM_LO <= addr < RAM_HI, f'refusing GO outside RAM window: {addr:#x}'
    src, r = fldp.xfer(s, me, 11, struct.pack('>BI', 0, addr))
    if r is None: raise RuntimeError('no GO reply')

if __name__ == '__main__':
    payload = open(sys.argv[1], 'rb').read()
    addr = int(sys.argv[2], 16) if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else 0x02F00000
    s, me = fldp.open_sock()
    src, r = fldp.xfer(s, me, 1, dst=b'\xff' * 6)
    if r is None: sys.exit('no BROWSE reply - is the hub in recovery-loader mode?')
    print('loader at', src.hex(':'))
    for off in range(0, len(payload), CHUNK):
        write(s, me, addr + off, payload[off:off + CHUNK])
    print(f'wrote {len(payload)} bytes to {addr:#x}')
    if '--nogo' not in sys.argv:
        go(s, me, addr); print(f'GO {addr:#x} sent')
