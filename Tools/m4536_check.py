import numpy as np, struct
from pathlib import Path
from m4536_tamachi import BRIDGE, LINKS, links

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
    for key in ("JK+", "JK-", "JY+", "JY-"):
        r = np.fromfile(f, "<f4", 3 * struct.unpack("<I", f.read(4))[0]).reshape(-1, 3)
        j, x = project(r[:, [0, 2]])
        routes.append((key, 0, r, np.interp(np.arange(len(p)), j, x)))
import json

n, w = json.load(open("Local/M455/map.json"))


def bounds(way):
    j, _ = project(np.array([n[i] for i in w[str(way)][0]]))
    return int(j.min()), int(j.max())


assert bounds(695796251) == BRIDGE
lines = {k: x for k, _, _, x in routes}
for way, (a, b, x), (_, _, src, dst) in zip(
    (1159843861, 211240816, 211240821), links(routes), LINKS, strict=True
):
    assert bounds(way) == (a, b)
    assert np.allclose(x[[0, -1]], [lines[src][a], lines[dst][b]])
    print(way, a, b, src, dst)
jk = np.fromfile(root / "KeihinUp.bin", "<f4", offset=16).reshape(-1, 8)
for stop, a, b, center in [
    (39370, 21600, 21835, -15.8),
    (40190, 22420, 22655, -16.26),
    (41559, 23765, 24000, -28.26),
]:
    j, x = project(jk[stop - 17111 - 200 : stop - 17111 + 1, :2])
    print(stop, j.min(), j.max(), np.max(abs(x - center)))
    assert j.min() >= a and j.max() <= b and np.max(abs(x - center)) < 0.1
from m4524_shinagawa import roads

down = np.fromfile(
    root / "Kawasaki.m3pack", "<f4", len(p) * 3, offset=16 + 32 * len(p)
).reshape(-1, 3)
fan = roads(((down[:, [0, 2]] - p[:, :2]) * p[:, [3, 2]] * [1, -1]).sum(1))
for k, way in enumerate([168949021, 601848632, 502698983, 601848633], 7):
    j, x = project(np.array([n[i] for i in w[str(way)][0]]))
    order = j.argsort()
    gap = abs(fan[k][21920] - np.interp(21920, j[order], x[order]))
    print(k, "north end map difference", gap)
    assert gap < 0.45
