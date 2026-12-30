"""Verify the exported JK driving line, bridge steelwork and Kamata roads."""

import numpy as np, struct
from pathlib import Path
from m4534_kamata import A, B, layout, faces

root = Path("Packages/TrainSimKit/Sources/TrainSimGraphics/Resources")
p = np.fromfile(
    "Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/Kawasaki.m3pack",
    "<f4",
    28701 * 8,
    offset=16,
).reshape(-1, 8)


def project(q):
    i = np.searchsorted(p[:, 1] + 0.65 * p[:, 0], q[:, 1] + 0.65 * q[:, 0]).clip(
        0, len(p) - 1
    )
    for _ in range(4):
        i = (i + np.rint(((q - p[i, :2]) * p[i, 2:4]).sum(1)).astype(int)).clip(
            0, len(p) - 1
        )
    return i, ((q - p[i, :2]) * p[i, 2:4][:, ::-1] * [1, -1]).sum(1)


routes = []
with (root / "NorthTraffic.bin").open("rb") as f:
    assert f.read(4) == b"NT01"
    for key in ("JK+", "JK-"):
        r = np.fromfile(f, "<f4", 3 * struct.unpack("<I", f.read(4))[0]).reshape(-1, 3)
        j, x = project(r[:, [0, 2]])
        routes.append((key, 0, r, np.interp(np.arange(len(p)), j, x)))
roads = layout(routes)
for west in (True, False):
    c, w = faces(roads, west)
    print("Kamata width", west, w.min(), w.max())
    assert w.min() > 2.8 and w.max() < 11
jk = np.fromfile(root / "KeihinUp.bin", "<f4", offset=16).reshape(-1, 8)
for stop, a, b in [(27787, 10025, 10240), (31724, A, B)]:
    j, x = project(jk[stop - 17111 - 200 : stop - 17111 + 1, :2])
    assert j.min() >= a and j.max() <= b
    edge = (
        (faces(roads, True)[0] - faces(roads, True)[1] / 2)[j - a, 0]
        if a == A
        else -14.0
    )
    assert np.max(abs(edge - x - 1.76)) < 0.09
    print(stop, j.min(), j.max())
with (root / "Kawasaki.m3pack").open("rb") as f:
    _, n, _, b = struct.unpack("<4sIII", f.read(16))
    f.seek(44 * n, 1)
    offsets = np.fromfile(f, "<u4", b + 1)
    f.seek(int(offsets[107]) * 16, 1)
    vertices = np.fromfile(f, "<u4", int(offsets[112] - offsets[107]) * 4).reshape(
        -1, 4
    )
steel = vertices[vertices[:, 3] == 0x13657B70, :3].copy().view("<f4")
j, x = project(steel[:, [0, 2]])
mask = (steel[:, 1] > p[j, 4] - 0.4) & (steel[:, 1] < p[j, 4] + 5.05) & (x < 0)
assert mask.sum() > 200
for key, _, _, road in routes:
    gap = np.min(abs(road[j[mask]] - x[mask]))
    print(key, "truss vertex clearance", gap)
    assert gap > 2.05
