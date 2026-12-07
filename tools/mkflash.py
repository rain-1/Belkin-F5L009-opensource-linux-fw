#!/usr/bin/env python3
"""Build the F5L009 'firmware' partition image (flash 0x20000..0x1F0000): boot stub + zImage at +0x200.
usage: mkflash.py [zImage] [out]   (defaults: linux/linux-4.19.325/arch/arm/boot/zImage -> payloads/firmware-f5l009.bin)"""
import struct, sys, hashlib
ROOT = __file__.rsplit('/', 2)[0]
PART_SIZE = 0x1D0000                      # flash 0x20000..0x1F0000: after the 128 KB Silex area, before the 64 KB config block
zimg = open(sys.argv[1] if len(sys.argv) > 1 else ROOT + '/linux/linux-4.19.325/arch/arm/boot/zImage', 'rb').read()
out = sys.argv[2] if len(sys.argv) > 2 else ROOT + '/payloads/firmware-f5l009.bin'
stub = bytearray(open(ROOT + '/payloads/flashboot.bin', 'rb').read())
assert struct.unpack('<I', zimg[0x24:0x28])[0] == 0x016F2818, 'not a zImage'
STUB_SIZE = 0x200                         # must match ZIMAGE_OFF in payloads/flashboot.S
assert stub[4:8] == b'F5L9' and len(stub) <= STUB_SIZE, 'bad stub'
assert struct.unpack('<I', stub[0:4])[0] != 0xFFFFFFFF
stub[8:12] = struct.pack('<I', (len(zimg) + 3) & ~3)
img = bytes(stub.ljust(STUB_SIZE, b'\xff')) + zimg
img += b'\xff' * (-len(img) % 4)
assert len(img) <= PART_SIZE, f'image {len(img)} > partition {PART_SIZE}'
open(out, 'wb').write(img)
print(f'{out}: {len(img)} bytes ({100 * len(img) / PART_SIZE:.0f}% of partition), sha256 {hashlib.sha256(img).hexdigest()[:16]}')
