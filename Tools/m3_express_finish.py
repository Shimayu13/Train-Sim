"""Prepare the local E257/E259 replacement pack without changing the artist export."""
from pathlib import Path
import struct
import sys
import numpy as np

folder = Path('Local/M3/Passing/E257-E259')
source = folder/'OfunaTraffic.bin'
target = folder/'Furnished.bin'


def finish(raw, leading):
    tri = np.frombuffer(raw, '<u4').reshape(-1, 3, 4).copy()
    pos = tri.view('<f4')[:, :, :3]
    x, y, z = pos.mean(1).T
    color = tri[:, 0, 3].copy()
    kind = color >> 24
    ax = abs(x)
    # Large side lights were exported as opaque paint. Door panes share
    # their RGB but have an existing glass tag. Preserve the windscreens.
    pane = np.isin(color, [0x101918, 0x0e101918]) & (ax > 1.4) & (y > 1.55) & (y < 3.1)
    tri[pane, :, 3] = 0x0e324a4e
    # Use actual seat and lining geometry, excluding the cab ends and body.
    inside = ((abs(pos[:, :, 0]).max(1) < 1.34) & (y > 1.22) &
              (y < 3.18) & (abs(z) < 9.25) & (kind == 0))
    tri[inside, :, 3] = 0x14000000 | (color[inside, None] & 0xfffffc)
    # Painted aluminium has a softer reflection than raw stainless steel.
    coat = (kind == 0) & ~pane & ~inside & (y > .96) & (y < 3.72) & ((ax > 1.4) | (abs(z) > 9.85))
    tri[coat, :, 3] |= 0x0d000000
    if leading:
        # The amber and red LEDs on the E257 centre panel are not lamps.
        display = (ax < .5) & (z > 10.48) & (y > 1.6) & (y < 1.9)
        tri[display & ((kind == 8) | (kind == 9)), :, 3] = 0x15191c
        tri[(kind == 8) & (z > 10) & (ax > .8), :, 3] = 0x292b30
        e257 = (color == 0x09fff7d5) & (ax > 1.1) & (z > 10.3)
        e259 = (color == 0x0d9ea1a5) & (ax > .85) & (ax < 1.06) & (z > 10.55) & (y > 2.34) & (y < 2.71)
        tri[e257 | e259, :, 3] = 0x08fff8dc
        assert (e257 | e259).any()
    assert inside.any() and (pane & (x < 0)).any() and (pane & (x > 0)).any()
    ordered = np.concatenate([tri[~(inside | pane)], tri[inside],
                              tri[pane & (x < 0)], tri[pane & (x > 0)]])
    assert len(ordered) == len(tri)
    return ordered.tobytes()


def build():
    with source.open('rb') as f:
        magic, paths, models, runs = struct.unpack('<4sIII', f.read(16))
        assert magic == b'M3V1'
        def count():
            return struct.unpack('<I', f.read(4))[0]
        for _ in range(paths):
            f.seek(count()*12, 1)
        start = f.tell()
        for _ in range(models):
            f.seek(count()*16, 1)
        tail = f.read()
        assert len(tail) == runs*24
        groups = {}
        for path, model, time, speed, period, offset in struct.iter_unpack('<II4f', tail):
            groups.setdefault((path, time), []).append(model)
        express = {(0,18400):9, (0,44000):14, (2,9620):6, (2,22420):12}
        selected, heads = set(), set()
        for key, length in express.items():
            cars = groups[key]
            assert len(cars) == length
            selected.update(cars)
            heads.add(cars[0])
        assert not any(selected.intersection(ids) for key, ids in groups.items() if key not in express)
        f.seek(0)
        temp = target.with_suffix('.tmp')
        with temp.open('wb') as out:
            out.write(f.read(start))
            for i in range(models):
                n = count()
                raw = f.read(n*16)
                if i in selected:
                    raw = finish(raw, i in heads)
                    if '--preview' in sys.argv:
                        for name, key in [('257',(0,18400)), ('259',(2,9620))]:
                            for prefix, index in [('cab',0),('close',1),('nightclose',1)]:
                                if i == groups[key][index]:
                                    (folder.parent/(prefix+name+'.mesh')).write_bytes(raw)
                out.write(struct.pack('<I', n))
                out.write(raw)
            out.write(tail)
        assert temp.stat().st_size == source.stat().st_size
        temp.replace(target)
        print('Updated', len(selected), 'cars in', len(express), 'formations')


if __name__ == '__main__':
    build()
