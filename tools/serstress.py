#!/usr/bin/env python3
"""Serial console stress test: interleave kernel printk (via /dev/kmsg) with tty output on the hub and check
that everything arrives. Needs a root shell on the console and the background logger writing LOGFILE.
usage: serstress.py <logfile> [rounds]"""
import os, sys, time
LOG = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 100
tty = os.open('/dev/ttyUSB0', os.O_WRONLY | os.O_NOCTTY)
def send(s):
    for ch in s.encode(): os.write(tty, bytes([ch])); time.sleep(0.003)
def size(): return os.path.getsize(LOG)
send('\r'); time.sleep(1)
with open(LOG, 'rb') as f:
    f.seek(max(0, size() - 100)); tail = f.read()
if tail.rstrip().endswith(b'login:'):
    send('root\r'); time.sleep(3)
start = size(); tag = f'S{int(time.time()) % 10000}'
send(f'i=0; while [ $i -lt {N} ]; do i=$((i+1)); echo "<4>{tag} kmsg $i" > /dev/kmsg; echo {tag} tty $i abcdefghijklmnopqrstuvwxyz; done; echo {tag}_END\r')
last, t_last = start, time.time()
while time.time() - t_last < 15:                  # stop once nothing has arrived for 15 s
    time.sleep(1)
    if size() != last: last, t_last = size(), time.time()
    with open(LOG, 'rb') as f: f.seek(start); out = f.read().decode('latin1')
    if f'\n{tag}_END' in out.replace('\r', ''): break
out = out.replace('\r', '')
tty_n = sum(1 for l in out.split('\n') if l.startswith(f'{tag} tty '))
kmsg_n = out.count(f'{tag} kmsg ')
print(f'tty lines {tty_n}/{N}, kmsg lines {kmsg_n}/{N}, end marker {"seen" if f"{tag}_END" in out.split(chr(10))[-2:] or (chr(10)+tag+"_END") in out else "MISSING"}, {len(out)} bytes')
print('last bytes:', repr(out[-160:]))
