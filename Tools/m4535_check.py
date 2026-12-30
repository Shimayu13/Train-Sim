"""Validate the JK stops and the exported Oi yard sample paths."""

import numpy as np, struct
from pathlib import Path
from m4535_oi import island, A, B, depot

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
import json

center, width = island(routes)
print("Oimachi width", width.min(), width.max())
jk = np.fromfile(root / "KeihinUp.bin", "<f4", offset=16).reshape(-1, 8)
for stop, a, b in [(31724, 13969, 14180), (34849, 17092, 17307), (36888, A, B)]:
    j, x = project(jk[stop - 17111 - 200 : stop - 17111 + 1, :2])
    print(stop, j.min(), j.max())
    assert j.min() >= a and j.max() <= b
    if stop == 36888:
        gap = (center - width / 2)[j - a, 0] - x
        assert np.max(abs(gap - 1.76)) < 0.09
for key, _, path, _ in routes:
    j, x = project(path[19246 - 100 : 19246 + 101][:, [0, 2]])
    print(key, j.min(), j.max())
    assert j.min() >= A and j.max() <= B
with (root / "OiYard.bin").open("rb") as f:
    assert struct.unpack("<4sI", f.read(8)) == (b"OY01", 5)
    trains = np.fromfile(f, "<f4").reshape(5, 221, 3)[:, :, [0, 2, 1]]
assert np.max(abs(np.linalg.norm(np.diff(trains, axis=1), axis=2) - 1)) < 0.006
n, w = json.load(open("Local/M455/map.json"))
main = p[:, [0, 1, 4]].astype(float)
right = np.c_[p[:, 3], -p[:, 2], np.zeros(len(p))]
rows, parked = depot(
    w,
    lambda ids: np.array([n[i] for i in ids]),
    project,
    main,
    right,
    np.zeros(len(p)),
    lambda *a, **kw: None,
)
assert len(rows) == 30 and np.max(abs(parked - trains)) < 0.01
for t in trains:
    gaps = sorted(
        np.min(np.linalg.norm(t[:, None, :2] - v[None, :, :2], axis=2)) for k, v in rows
    )
    assert gaps[1] > 3.5
print("Oi yard: 5 x 220 m OK")
