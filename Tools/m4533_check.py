import numpy as np, json

n, w = json.load(open("Local/M455/map.json"))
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


import struct

with open(
    "Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/NorthTraffic.bin", "rb"
) as f:
    assert f.read(4) == b"NT01"
    xx = []
    for k in range(1):
        r = np.fromfile(f, "<f4", 3 * struct.unpack("<I", f.read(4))[0]).reshape(-1, 3)
        j, x = project(r[:, [0, 2]])
        xx.append(np.interp(np.arange(11000), j, x))
from m4533_junction import terminal

main = np.c_[p[:, :2], p[:, 4]]
right = np.c_[p[:, 3], -p[:, 2], np.zeros(len(p))]
paths = []
rows = terminal(
    main,
    right,
    w,
    lambda ids: np.array([n[i] for i in ids]),
    project,
    np.zeros(len(p)),
    {},
    lambda path, *args, **kw: paths.append(path),
    lambda *a: None,
    0,
)
assert len(paths) == 2
for (x, a), path in zip(rows, paths):
    assert np.allclose(path[:, 2], main[a:10187, 2])
    gap = np.min(xx[0][a:10187] - x[a:10187])
    assert gap > 3.3, gap
    edge = abs(x[10051:10187] + 25.6) - 4.4
    assert np.allclose(edge, 1.75, atol=0.03)
    print("Nambu", a, "JK separation", gap, "platform edge", edge.min())
a = max(row[1] for row in rows)
assert np.min((rows[0][0] - rows[1][0])[a:10187]) > 3.5
from m4533_junction import RIVER, COVER

for key in RIVER | COVER:
    ids, t = w[key]
    j, x = project(np.array([n[i] for i in ids]))
    if key in RIVER:
        assert j.min() <= 7579 and j.max() >= 7705 and t.get("bridge") == "yes"
    else:
        assert j.min() <= 7948 and j.max() >= 8039 and t.get("tunnel") == "yes"

# Oblique approaches require a nearest-point check, not only a shared chainage.
gap = np.min(np.linalg.norm(paths[0][:, None, :2] - paths[1][None, :, :2], axis=2))
print("Nambu track separation", gap)
assert gap > 3.5
