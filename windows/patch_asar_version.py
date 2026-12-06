#!/usr/bin/env python3
"""Patch the version in package.json inside an app.asar without repacking.

Usage: python3 patch_asar_version.py <app.asar> <new-version>

The replacement must be the same byte length as the old one (e.g. 9.0.45 ->
9.0.46), because the asar header stores file offsets and sizes and this script
does not rewrite them.
"""
import json
import struct
import sys


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    path, new = sys.argv[1], sys.argv[2]
    data = bytearray(open(path, 'rb').read())
    header_size = struct.unpack('<I', data[4:8])[0]
    json_len = struct.unpack('<I', data[12:16])[0]
    header = json.loads(bytes(data[16:16 + json_len]))
    base = 8 + header_size
    entry = header['files']['package.json']
    off = base + int(entry['offset'])
    size = int(entry['size'])
    blob = bytes(data[off:off + size])
    pkg = json.loads(blob)
    old = pkg['version']
    if len(old) != len(new):
        sys.exit('new version must be the same length as %r' % old)
    patched = blob.replace(('"version": "%s"' % old).encode(), ('"version": "%s"' % new).encode(), 1)
    if len(patched) != len(blob):
        sys.exit('replacement changed the file size; refusing')
    data[off:off + size] = patched
    open(path, 'wb').write(bytes(data))
    print('%s: %s -> %s' % (path, old, new))


if __name__ == '__main__':
    main()
