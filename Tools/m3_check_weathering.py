"""Check the triangle layout used by M against the packaged Ofuna scene."""
import struct
from pathlib import Path
import numpy as np
from m3_weathering import local_distance

path = Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/Ofuna.m3pack')
with path.open('rb') as stream:
    _, n, c, g = struct.unpack('<4sIII', stream.read(16))
faces = np.memmap(path, '<u4', 'r', offset=16+32*n, shape=((c+g)//3, 3, 4))
for tag in (10, 17, 11):
    vertices = faces[faces[:, 0, 3] >> 24 == tag].reshape(-1, 4)
    xyz = vertices.view('<f4')[:, [0, 2, 1]]
    d = local_distance(tag, xyz, vertices[:, 3] & 0xffffff).reshape(-1, 3)
    active = d[d[:, 0] != 4]
    print(tag, len(active))
    assert len(active) and np.isfinite(active).all()
    if tag == 11:
        assert (active.min(axis=1) == 0).all()
    else:
        assert (active[:, 2] < 0).sum() * 2 == len(active)
        assert (active[:, 0] == -active[:, 1]).all()
