#!/usr/bin/env python3
"""RAM-boot Linux on the F5L009 via the recovery loader. Flash is never touched.
zImage -> 0x02800000 (phys 8 MB), boot shim (payloads/linuxboot.bin) -> 0x02F00000, then GO.
usage: ./.rawpython -I tools/boot_linux.py [zImage|Image]   (default payloads/Image-f5l009)
An uncompressed Image is copied by the shim to phys 0x8000 (avoids the zImage decompressor, which caches the
UART on this SoC and so prints nothing); a zImage is run in place."""
import sys, time, struct, subprocess
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import fldp, fldp_run
ROOT = __file__.rsplit('/', 2)[0]
zimg = open(sys.argv[1] if len(sys.argv) > 1 else ROOT + '/payloads/Image-f5l009', 'rb').read()
shim = bytearray(open(ROOT + '/payloads/linuxboot.bin', 'rb').read())
is_zimage = struct.unpack('<I', zimg[0x24:0x28])[0] == 0x016F2818       # zImage magic
if not is_zimage:
    nm = subprocess.run(['arm-none-eabi-nm', ROOT + '/payloads/linuxboot.elf'], capture_output=True, text=True).stdout
    off = int(next(l.split()[0] for l in nm.splitlines() if l.endswith(' image_len')), 16) - 0x02F00000
    shim[off:off + 4] = struct.pack('<I', (len(zimg) + 3) & ~3)
assert len(zimg) <= 0x00700000, 'kernel too big for the 0x02800000..0x02F00000 window'
print('zImage' if is_zimage else 'Image', len(zimg), 'bytes')
s, me = fldp.open_sock()
src, r = fldp.xfer(s, me, 1, dst=b'\xff' * 6)
if r is None: sys.exit('no BROWSE reply - is the hub in recovery-loader mode?')
src, r = fldp.xfer(s, me, 6)                  # the main firmware also speaks a cut-down FLDP: only the loader says 4
if r is None or r[:2] != b'\x00\x04':
    sys.exit(f'not the recovery loader (VER={r and r[:2].hex()}); power-cycle with a short reset press')
t0 = time.time()
for off in range(0, len(zimg), 1024):
    fldp_run.write(s, me, 0x02800000 + off, zimg[off:off + 1024])
    if off % (128 * 1024) == 0: print(f'  zImage {off // 1024} KiB  {time.time() - t0:.0f}s', flush=True)
print(f'zImage {len(zimg)} bytes loaded in {time.time() - t0:.0f}s')
fldp_run.write(s, me, 0x02F00000, bytes(shim))
print('shim loaded; GO'); fldp_run.go(s, me, 0x02F00000)
