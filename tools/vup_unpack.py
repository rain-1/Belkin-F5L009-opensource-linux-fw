#!/usr/bin/env python3
"""Unpack a Silex/Belkin '.VUP' firmware image (e.g. F5L009 v1.2.0).

Layout (as reverse engineered):
  0x00  '.VUP' magic, model string, version string, misc header fields (0x50 bytes)
  then records:
    u16 csum | u16 type (0x0003 = data) | u16 seq | u32 load_addr | u16 len | data[len]
  data bytes are XORed with a single byte that cycles every 8 records: KEYS[(seq-1)%8].
Output: a flat image starting at the lowest load address, gaps filled with 0xFF.
"""
import struct, sys

XOR = 0xC3  # kept for reference; real key cycles per record
KEYS = bytes.fromhex('c3f3bc8acce5d79f')  # key for record seq n is KEYS[(n-1) % 8]

def parse(d):
    assert d[:4] == b'.VUP', 'bad magic'
    off, recs = 0x50, []
    while off + 12 <= len(d):
        csum, typ, seq, addr, ln = struct.unpack('>HHHIH', d[off:off + 12])
        if typ != 0x0003 or seq == 0xFFFF:  # seq 0xFFFF/len 0 = end marker
            break
        raw = d[off + 12: off + 12 + ln]
        recs.append(dict(off=off, csum=csum, seq=seq, addr=addr, data=bytes(b ^ KEYS[(seq - 1) % 8] for b in raw), raw=raw))
        off += 12 + ln
    return recs, off

def csum_guesses(hdr, raw, data):
    s = lambda b: sum(b) & 0xFFFF
    s16 = lambda b: sum(struct.unpack('>%dH' % (len(b) // 2), b[:len(b) // 2 * 2])) & 0xFFFF
    return {'sum8_raw': s(raw), 'sum8_data': s(data), 'sum8_hdr+raw': s(hdr + raw),
            'sum16_raw': s16(raw), 'sum16_hdr+raw': s16(hdr + raw), 'sum16_data': s16(data),
            '~sum16_hdr+raw': (~s16(hdr + raw)) & 0xFFFF, '~sum8_hdr+raw': (~s(hdr + raw)) & 0xFFFF}

def main(path, out):
    d = open(path, 'rb').read()
    recs, end = parse(d)
    print(f'{len(recs)} records, parsed to 0x{end:x} of 0x{len(d):x}')
    print('trailer:', d[end:].hex())
    # checksum algorithm discovery
    hits = {}
    for r in recs:
        hdr = d[r['off'] + 2: r['off'] + 12]
        for k, v in csum_guesses(hdr, r['raw'], r['data']).items():
            hits[k] = hits.get(k, 0) + (v == r['csum'])
    print('checksum candidates matched:', {k: v for k, v in hits.items() if v})
    lo = min(r['addr'] for r in recs)
    hi = max(r['addr'] + len(r['data']) for r in recs)
    img = bytearray(b'\xff' * (hi - lo))
    seqs = [r['seq'] for r in recs]
    print(f'load range 0x{lo:08x}-0x{hi:08x}  seq {seqs[0]}..{seqs[-1]} contiguous={seqs == list(range(seqs[0], seqs[0] + len(seqs)))}')
    for r in recs:
        img[r['addr'] - lo: r['addr'] - lo + len(r['data'])] = r['data']
    open(out, 'wb').write(img)
    print(f'wrote {out} ({len(img)} bytes, base 0x{lo:08x})')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
