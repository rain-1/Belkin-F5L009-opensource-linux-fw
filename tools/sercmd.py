#!/usr/bin/env python3
"""Run shell commands on the hub's serial console (logged in as root) and print the output.
Reads the capture file written by the background `cat /dev/ttyUSB0` logger.
usage: sercmd.py <logfile> "cmd1" ["cmd2" ...]"""
import sys, time, os
LOG, cmds = sys.argv[1], sys.argv[2:]
tty = os.open('/dev/ttyUSB0', os.O_WRONLY | os.O_NOCTTY)
def send(s):
    for ch in s.encode():                     # 9600 baud: pace input so the hub's UART FIFO never overflows
        os.write(tty, bytes([ch])); time.sleep(0.002)
def run(cmd, timeout=60):
    start = os.path.getsize(LOG)
    marker = f'__done_{int(time.time() * 1000) % 100000}__'
    send(f'{cmd}; echo {marker}\r')
    end = time.time() + timeout
    while time.time() < end:
        with open(LOG, 'rb') as f:
            f.seek(start); out = f.read().decode('latin1').replace('\r', '')
        if out.count(marker) >= 2: break      # once echoed, once printed
        time.sleep(0.5)
    lines = out.split('\n')
    return '\n'.join(l for l in lines[1:] if marker not in l)
send('\r'); time.sleep(1)
with open(LOG, 'rb') as f:
    f.seek(max(0, os.path.getsize(LOG) - 200)); tail = f.read().decode('latin1')
if 'login:' in tail.split('\n')[-1] or tail.rstrip().endswith('login:'):
    send('root\r'); time.sleep(3)
for c in cmds:
    print(f'# {c}'); print(run(c))
