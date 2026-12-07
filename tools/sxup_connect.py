#!/usr/bin/env python3
"""Experiment: open an SXUPTP session for a hub USB port via JCP, capture what the hub sends.

Derived from F5L009 fw v1.2.0:
  JCP (UDP 19541) "EXEC SCANNER CONNECT" handler 0x2FA478. Data directly follows the command's NUL:
     u8 addr_type=1 | u8 addr_len=6 | hub MAC[6] | u32 client IP (BE) | port name\0 (<16) | u16 client port (BE, 0=19540) | u8 crypt
  "EXEC SCANNER DISCONNECT" (0x2FA534): u8 1 | u8 6 | hub MAC | u32 client IP | port name\0
  The hub then sends USB descriptors by UDP (src 19540) to client IP:port and expects a TCP connect to hub:19540.
"""
import os, socket, struct, sys, time, select

HUB, ME = '10.42.0.174', '10.42.0.1'
HUB_MAC = bytes.fromhex(os.environ["HUB_MAC"].replace(":", ""))  # the hub to talk to, e.g. 00:1c:df:..:..:..
PORTNAME = sys.argv[1] if len(sys.argv) > 1 else 'dev01'
CPORT = 19540

def jcp(cmd, data, cond=1, rule=0):
    pkt = struct.pack('>HH', cond, rule) + cmd.encode() + b'\0' + data
    pkt = pkt.ljust(0x58, b'\0')           # keep the +0x54/+0x56 multi-part fields zero
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((ME, 0)); s.settimeout(3)
    s.sendto(pkt, (HUB, 19541))
    try:
        r, _ = s.recvfrom(4096)
    except socket.timeout:
        r = b''
    s.close()
    return r

def addr():
    return bytes([1, 6]) + HUB_MAC + socket.inet_aton(ME)

def hexdump(b, n=512):
    for i in range(0, min(len(b), n), 16):
        c = b[i:i + 16]
        print(f'    {i:04x}: {c.hex(" "):48s} {"".join(chr(x) if 32 <= x < 127 else "." for x in c)}')
    if len(b) > n: print(f'    ... ({len(b)} bytes)')

udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
udp.bind((ME, CPORT))

log = []
print(f'[*] CONNECT {PORTNAME}')
r = jcp('EXEC SCANNER CONNECT', addr() + PORTNAME.encode() + b'\0' + struct.pack('>HB', CPORT, 0))
print('    reply:', r[:8].hex(), r[8:].split(b'\0')[0])

tcp = None
end = time.time() + 8
while time.time() < end:
    socks = [udp] + ([tcp] if tcp else [])
    rd, _, _ = select.select(socks, [], [], 0.5)
    for s in rd:
        if s is udp:
            data, src = udp.recvfrom(65535)
            print(f'[UDP] {len(data)} bytes from {src}'); hexdump(data); log.append(('udp', data))
            if tcp is None:
                try:
                    tcp = socket.create_connection((HUB, 19540), timeout=3)
                    print('[*] TCP 19540 connected')
                except OSError as e:
                    print('[!] TCP connect failed:', e)
        else:
            data = tcp.recv(65535)
            if not data:
                print('[TCP] closed by hub'); tcp.close(); tcp = None; end = time.time() + 1
            else:
                print(f'[TCP] {len(data)} bytes'); hexdump(data); log.append(('tcp', data))

print(f'[*] DISCONNECT {PORTNAME}')
r = jcp('EXEC SCANNER DISCONNECT', addr() + PORTNAME.encode() + b'\0')
print('    reply:', r[:8].hex(), r[8:].split(b'\0')[0])
if tcp: tcp.close()
with open(__file__.rsplit('/', 2)[0] + f'/captures/sxup_{PORTNAME}.log', 'w') as f:
    for kind, data in log: f.write(f'{kind} {data.hex()}\n')
