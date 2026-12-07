#!/usr/bin/env python3
"""Show the hub's kernel log live: the open firmware broadcasts kernel messages (netconsole) on UDP port 6666.
usage: hub_log.py [port]      (Ctrl-C to stop)"""
import socket, sys, time
port = int(sys.argv[1]) if len(sys.argv) > 1 else 6666
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(('', port))
print(f'listening for hub kernel messages on UDP {port}...', file=sys.stderr)
while True:
    data, (ip, _) = s.recvfrom(4096)
    for line in data.decode('utf-8', 'replace').splitlines():
        print(f'{time.strftime("%H:%M:%S")} {ip} {line}', flush=True)
