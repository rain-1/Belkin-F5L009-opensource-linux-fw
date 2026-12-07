#!/usr/bin/env python3
"""Update or control a hub running the open firmware over the network (telnet, port 23; no reset button needed).

  hub_update.py test  [image]   boot the image from RAM via kexec (flash untouched; power cycle = back to flash)
  hub_update.py flash [image]   write the image to flash, verify, reboot into it (--no-reboot to skip)
  hub_update.py run "cmd" ...   run shell commands on the hub and print their output

image defaults to payloads/firmware-f5l009.bin; hub address from -H or $HUB_IP (default 10.42.0.174).
The hub fetches the image from a temporary HTTP server on this PC, so no extra tools are needed on the hub.
"""
import argparse, functools, hashlib, http.server, os, re, socket, sys, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240


class Telnet:
    """Minimal telnet client: refuses every option, strips negotiation from the data."""
    def __init__(self, host):
        self.s = socket.create_connection((host, 23), timeout=10)
        self.s.settimeout(0.5)
        self.read(1.0)

    def read(self, wait):
        out, end = bytearray(), time.time() + wait
        while time.time() < end:
            try:
                d = self.s.recv(4096)
            except socket.timeout:
                continue
            if not d:
                break
            i = 0
            while i < len(d):
                if d[i] == IAC and i + 1 < len(d):
                    cmd = d[i + 1]
                    if cmd in (DO, DONT, WILL, WONT) and i + 2 < len(d):
                        if cmd in (DO, WILL):
                            self.s.sendall(bytes([IAC, WONT if cmd == DO else DONT, d[i + 2]]))
                        i += 3
                    elif cmd == SB:
                        j = d.find(bytes([IAC, SE]), i)
                        i = len(d) if j < 0 else j + 2
                    else:
                        i += 2
                else:
                    out.append(d[i]); i += 1
            end = max(end, time.time() + 0.2)
        return out.decode('latin1')

    def run(self, cmd, timeout=120):
        """Run a shell command; return (exit code, output). The marker is built at run time,
        so the echoed command line never matches it."""
        self.s.sendall(f'{cmd}; echo "__R""C$?__"\n'.encode())
        out, end = '', time.time() + timeout
        while time.time() < end:
            out += self.read(1.0)
            m = re.search(r'__RC(\d+)__', out)
            if m:
                body = out[:m.start()].replace('\r', '')
                k = body.rfind('?__"')                   # end of the echoed (possibly wrapped) command line
                body = body[body.find('\n', k) + 1:] if k >= 0 else body
                return int(m.group(1)), body.rstrip()
        raise TimeoutError(f'no answer to {cmd!r}')


def local_ip_for(host):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect((host, 9)); ip = s.getsockname()[0]; s.close()
    return ip


def serve(path, bind_ip):
    """Serve one file over HTTP from a background thread; return (url, server)."""
    d, name = os.path.split(os.path.abspath(path))
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    handler = functools.partial(Quiet, directory=d)
    srv = http.server.ThreadingHTTPServer((bind_ip, 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f'http://{bind_ip}:{srv.server_address[1]}/{name}', srv


def wait_up(host, timeout=120):
    end = time.time() + timeout
    while time.time() < end:
        try:
            socket.create_connection((host, 23), timeout=2).close()
            return True
        except OSError:
            time.sleep(2)
    return False


def wait_down(host, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            socket.create_connection((host, 23), timeout=1).close()
            time.sleep(1)
        except OSError:
            return True
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-H', '--host', default=os.environ.get('HUB_IP', '10.42.0.174'))
    ap.add_argument('--no-reboot', action='store_true')
    ap.add_argument('mode', choices=['test', 'flash', 'run'])
    ap.add_argument('args', nargs='*')
    a = ap.parse_args()

    t = Telnet(a.host)
    if a.mode == 'run':
        rc = 0
        for c in a.args:
            rc, out = t.run(c)
            print(out)
        sys.exit(rc)

    image = a.args[0] if a.args else os.path.join(ROOT, 'payloads', 'firmware-f5l009.bin')
    data = open(image, 'rb').read()
    assert data[4:8] == b'F5L9', f'{image} is not an F5L009 firmware image'
    sha = hashlib.sha256(data).hexdigest()
    _, before = t.run('uname -v')
    print(f'hub {a.host} running: {before}')
    print(f'image {image}: {len(data)} bytes, sha256 {sha[:16]}')

    url, srv = serve(image, local_ip_for(a.host))
    try:
        rc, out = t.run(f'wget -q -O /tmp/fwup.bin {url} && fwup {a.mode} /tmp/fwup.bin {sha}', timeout=300)
    finally:
        srv.shutdown()
    print(out)
    if rc:
        sys.exit(f'fwup failed (exit {rc})')

    if a.mode == 'flash':
        if a.no_reboot:
            return
        t.s.sendall(b'reboot\n')
    print('waiting for the hub to restart...')
    if not wait_down(a.host):
        sys.exit('hub did not go down')
    if not wait_up(a.host):
        sys.exit('hub did not come back within 2 minutes (serial console will tell why)')
    time.sleep(1)
    _, after = Telnet(a.host).run('uname -v')
    print(f'hub {a.host} now running: {after}')


if __name__ == '__main__':
    main()
