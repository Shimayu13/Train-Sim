"""Check packed PLATEAU UVs against the crowd discriminator in Calibration.metal."""
import struct
from pathlib import Path

import numpy as np

resources = Path(__file__).resolve().parents[1] / "Packages/TrainSimKit/Sources/TrainSimGraphics/Resources"
for name in ("Kawasaki", "YokosukaTokyo"):
    path = resources / (name + ".m3pack")
    with path.open("rb") as f:
        tag, n, count, bins = struct.unpack("<4sIII", f.read(16))
    offset = 16 + n * (44 if tag == b"KW01" else 36) + 4 * (bins + 1)
    assert offset + count * 16 == path.stat().st_size
    faces = np.memmap(path, "<u4", "r", offset=offset, shape=(count // 3, 3, 4))
    words = faces[:, :, 3]
    tags = words[:, 0] >> 24
    for kind in (37, 38, 39, 40, 45, 46, 47):
        candidates = words[tags == kind]
        fixed = candidates[(candidates >> 24 == kind).all(axis=1)]
        mapped = fixed[(fixed != fixed[:, :1]).any(axis=1)]
        assert 0 < len(mapped) < len(fixed)
        print(name, kind, len(mapped), "mapped,", len(fixed)-len(mapped), "flat")
        if kind in (37, 45, 46, 47):
            # Minimum photo cell is now 32 pixels on a 4096-pixel page.
            for shift in (0, 12):
                coord = (mapped >> shift) & 4095
                assert ((coord >= 4) & (coord < 4092)).all()
