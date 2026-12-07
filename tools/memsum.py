#!/usr/bin/env python3
"""Check RAM contents on the hub (recovery-loader mode): run payloads/memsum.bin, which prints the 32-bit word
sum of [addr, addr+len) on serial. Compare with the expected sum of a local file.
usage: ./.rawpython -I tools/memsum.py <addr_hex> <file>"""
import struct, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import fldp, fldp_run
ROOT = __file__.rsplit('/', 2)[0]
addr = int(sys.argv[1], 16); data = open(sys.argv[2], 'rb').read()
data += b'\0' * (-len(data) % 4)
stub = bytearray(open(ROOT + '/payloads/memsum.bin', 'rb').read())
assert stub[4:8] == b'MSUM'
stub[8:16] = struct.pack('<II', addr, len(data))
s, me = fldp.open_sock()
fldp_run.write(s, me, 0x02F80000, bytes(stub)); fldp_run.go(s, me, 0x02F80000)
print(f'expect S{addr:08X},{len(data):08X}={sum(struct.unpack("<%dI" % (len(data) // 4), data)) & 0xFFFFFFFF:08X}')
