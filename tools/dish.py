#!/usr/bin/env python3
"""Open the hidden DISH debug shell over telnet (Ctrl-_ = 0x1F after login) and run commands.
usage: dish.py "CMD1" "CMD2" ...   (read-only commands only, please)"""
import socket, time, sys
import os
HUB = os.environ.get('HUB_IP', '10.42.0.174')
class Dish:
    def __init__(self, host=HUB):
        self.s = socket.create_connection((host, 23), timeout=5); self.s.settimeout(0.3)
        self.rd(); self.tx(b'root\r\n'); self.tx(b'\r\n'); self.tx(b'\x1f'); self.tx(b'\r')
    def rd(self, w=1.5, until=None):
        out = b''; end = time.time() + w
        while time.time() < end:
            try:
                c = self.s.recv(65536)
                if not c: break
                out += c; end = max(end, time.time() + 0.4)
                if until and out.rstrip().endswith(until): break
            except socket.timeout: pass
        clean = bytearray(); i = 0
        while i < len(out):
            if out[i] == 0xFF and i + 2 < len(out):
                if out[i + 1] == 0xFD: self.s.sendall(bytes([0xFF, 0xFC, out[i + 2]]))
                i += 3
            else: clean.append(out[i]); i += 1
        return clean.decode('latin1')
    def tx(self, b, w=1.5, until=None):
        self.s.sendall(b); return self.rd(w, until)
    def cmd(self, c, w=3.0):
        return self.tx(c.encode() + b'\r', w, until=b'DISH>')
if __name__ == '__main__':
    d = Dish()
    for c in sys.argv[1:]:
        print(f'### {c}'); print(d.cmd(c))
