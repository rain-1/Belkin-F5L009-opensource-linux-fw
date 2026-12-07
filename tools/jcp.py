#!/usr/bin/env python3
"""Minimal client for Silex JCP (as found in F5L009 firmware v1.2.0).

Packet (big-endian):  u16 cond | u16 rule | payload
  cond 1..3 : payload is an ASCII command ("GET CONTEXT", "GET USB_DEVICE_LIST", ...)
  cond 4, rule 0x9506 : device search (no payload)
Reply:  u16 cond | u16 rule | u16 0 | u16 len | data
"""
import socket, struct, sys, time

PORT = 19541

def send(pkt, dst, src_ip='0.0.0.0', timeout=3.0, sport=0):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((src_ip, sport))
    s.settimeout(0.3)
    s.sendto(pkt, (dst, PORT))
    out, end = [], time.time() + timeout
    while time.time() < end:
        try:
            out.append(s.recvfrom(4096))
        except socket.timeout:
            pass
    s.close()
    return out

def hexdump(b):
    for i in range(0, len(b), 16):
        c = b[i:i + 16]
        print(f'  {i:04x}: {c.hex(" "):48s} {"".join(chr(x) if 32 <= x < 127 else "." for x in c)}')

def show(replies):
    for data, addr in replies:
        print(f'reply from {addr} ({len(data)} bytes)')
        if len(data) >= 8:
            cond, rule, z, ln = struct.unpack('>HHHH', data[:8])
            print(f'  cond={cond} rule=0x{rule:04x} zero={z} len={ln}')
        hexdump(data)

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--dst', default='255.255.255.255')
    ap.add_argument('--src', default='0.0.0.0')
    ap.add_argument('--cond', type=int, default=4)
    ap.add_argument('--rule', type=lambda x: int(x, 0), default=0x9506)
    ap.add_argument('cmd', nargs='?', default='')
    a = ap.parse_args()
    pkt = struct.pack('>HH', a.cond, a.rule) + (a.cmd.encode() + b'\0' if a.cmd else b'')
    r = send(pkt, a.dst, a.src)
    print(f'sent {pkt.hex()} to {a.dst}:{PORT} from {a.src}; {len(r)} replies')
    show(r)
