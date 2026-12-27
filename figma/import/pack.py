"""Hides any data in the pixels of a PNG picture: pack.py data out.png"""
import json, struct, sys, zlib
def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
def pack(data: bytes, side=256):
    raw = struct.pack('>I', len(data)) + data
    row = side * 3; rows = -(-len(raw) // row); raw = raw.ljust(rows * row, b'\0')
    body = b''.join(b'\0' + raw[i * row:(i + 1) * row] for i in range(rows))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', side, rows, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(body, 0)) + chunk(b'IEND', b'')
if __name__ == '__main__':
    open(sys.argv[2], 'wb').write(pack(open(sys.argv[1], 'rb').read()))
