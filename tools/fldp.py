#!/usr/bin/env python3
"""Client for the F5L009 recovery-loader raw-Ethernet protocol ("FLDP", EtherType 0x8813).
Reverse engineered from the loader (flash 0x10000, runs at RAM 0x46C80): receive filter 0x48D50,
dispatcher 0x4804C (table 0x52674, cmds 0..11), reply = u16 BE (0x80|cmd) + data, padded to 60 bytes.

Only read-only commands are implemented here (see NOTES.md for the full map):
  1  BROWSE  -> 01 06 MAC[6] + 4x16-byte strings (name, vendor, model, version) + 2 bytes
  6  VER     -> u16 (4)
  7  STATUS  -> u16 bits 1=image csum bad, 2=?, 4=no app, 8=settings csum bad
  8  ?       -> u16 (byte from loader RAM 0x45128)
!! cmd 10 is WRITE MEMORY (memcpy(addr, pkt+9, len); args u8 ? | u32 BE addr | u32 BE len | data),
!! NOT read. It was mis-identified once (2026-12-07): 3 stray 1 KB writes hit flash 0x03000000/0x01000000/
!! 0x03010000; NOR ignored them (serial readback matched backup). Do not send cmds 2-11 until decoded.
Needs CAP_NET_RAW (raw AF_PACKET socket).
usage: fldp.py browse | status"""
import socket, struct, sys, time
IFACE, ETYPE = 'enp0s31f6', 0x8813
HUB = bytes.fromhex('001cdf000000')

def open_sock():
    s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(ETYPE))
    s.bind((IFACE, ETYPE)); s.settimeout(0.3)
    return s, s.getsockname()[4]

def xfer(s, me, cmd, args=b'', timeout=2.0, dst=HUB):
    frame = dst + me + struct.pack('>HH', ETYPE, cmd) + args
    s.send(frame.ljust(60, b'\0'))
    end = time.time() + timeout
    while time.time() < end:
        try: f = s.recv(2048)
        except socket.timeout: continue
        if f[6:12] == me or len(f) < 16: continue  # our own frame looped back
        rc = struct.unpack('>H', f[14:16])[0]
        if rc == 0x80 | cmd: return f[6:12], f[16:]
    return None, None

def hexdump(b):
    for i in range(0, len(b), 16):
        c = b[i:i + 16]
        print(f'  {i:04x}: {c.hex(" "):48s} {"".join(chr(x) if 32 <= x < 127 else "." for x in c)}')

if __name__ == '__main__':
    s, me = open_sock()
    if sys.argv[1] == 'browse':
        src, r = xfer(s, me, 1, dst=b'\xff' * 6)
        if r is None: sys.exit('no reply')
        print('reply from', src.hex(':')); hexdump(r)
        print('MAC', r[2:8].hex(':'), [r[8 + 16 * i:24 + 16 * i].split(b'\0')[0] for i in range(4)], 'tail', r[72:74].hex())
    elif sys.argv[1] == 'status':
        for cmd, name in ((6, 'VER'), (7, 'STATUS'), (8, 'CMD8')):
            src, r = xfer(s, me, cmd)
            print(f'{name:6s}', 'no reply' if r is None else f'0x{struct.unpack(">H", r[:2])[0]:04x}')
