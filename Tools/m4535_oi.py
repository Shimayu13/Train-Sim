"""Oimachi and Tokyo General Rolling Stock Center, OSM © contributors."""

from pathlib import Path
import struct
import numpy as np
from m4527_corridor import ease, fair

A, B = 19134, 19349
ROOT = Path("Packages/TrainSimKit/Sources/TrainSimGraphics/Resources")


def approach(s, jk, jd):
    # Fair isolated lateral jumps without changing the island at Omori.
    weight = (
        ease((s - 14580) / 150)
        * ease((21260 - s) / 200)
        * ease((abs(s - 17200) - 170) / 150)
    )
    for x in (jk, jd):
        x += weight * (fair(x, 55) - x)
    # 1001877921 narrows towards Kamata. Leave a usable end behind the coping.
    blend = ease((s - 18890) / 145) * ease((19585 - s) / 145)
    for x, values in [
        (jk, [-8.2, -10, -12.6, -16.9, -17.5, -16.8, -14.4, -8.5]),
        (jd, [-4.2, -4.1, -3.95, -4.05, -4.1, -4.1, -4.2, -4.25]),
    ]:
        x += blend * (
            np.interp(s, [19000, 19070, A, 19253, 19290, B, 19390, 19500], values) - x
        )


def island(routes):
    roads = {k: x[A : B + 1, None] for k, a, p, x in routes if k.startswith("JK")}
    l, r = roads["JK+"] + 1.76, roads["JK-"] - 1.76
    assert (r - l).min() > 4
    return (l + r) / 2, r - l


def depot(ways, poly, project, main, right, lo, track):
    from north_geometry import strip, block, steel, gantry, cement
    from m453_sources import arc, interp

    parked = []
    spans = {}
    segments = []
    for key, (nodes, tags) in ways.items():
        if tags.get("service") != "yard" or tags.get("railway") != "rail":
            continue
        xy = poly(nodes)
        j, x = project(xy)
        if j.max() < 19450 or j.min() > 20150 or x.min() > -18 or x.max() < -180:
            continue
        d = arc(xy)
        if d[-1] < 2:
            continue
        xy = interp(np.linspace(0, d[-1], int(d[-1]) + 2), d, xy)
        j, x = project(xy)
        ok = np.flatnonzero((x >= -180) & (x < -18) & (j >= 19450) & (j <= 20150))
        if len(ok) < 3:
            continue
        assert np.diff(ok).max() == 1, key
        xy, j, x = xy[ok], j[ok], x[ok]
        if j[-1] < j[0]:
            xy, j, x = xy[::-1], j[::-1], x[::-1]
        # Preserve common switch nodes in world space, soften polyline corners.
        t = np.minimum(np.arange(len(j)), np.arange(len(j))[::-1])
        xy += (np.stack([fair(c, 10) for c in xy.T], 1) - xy) * ease(t / 12)[:, None]
        j, x = project(xy)
        s = j + ((xy - main[j, :2]) * np.gradient(main[:, :2], axis=0)[j]).sum(1)
        p = np.c_[xy, np.interp(s, np.arange(len(main)), main[:, 2])]
        segments.append((int(key), p))
        track(p, False, chainage=j)
        np.minimum.at(lo, j, x - 3.4)
        if j[0] < 19500:
            block(p[0], right[j[0]], 2.06, 0.37, 0.92, steel)
        if int(key) in (174323987, 174324054, 174324047, 174324031, 174324045):
            dist = arc(p)
            assert dist[-1] > 227
            parked.append(interp(np.arange(221) + 5, dist, p))
        for pos in range(19484, 20150, 40):
            if j.min() <= pos <= j.max():
                spans.setdefault(pos, []).append(float(x[np.argmin(abs(j - pos))]))
    assert len(parked) == 5
    for pos, xs in spans.items():
        # Portal legs only in wide gaps between groups of sidings.
        x = np.sort(xs)
        for group in np.split(x, np.flatnonzero(np.diff(x) > 6.2) + 1):
            gantry(main, right, pos, group, group[0] - 2.8, group[-1] + 2.8)
    for x in (-16.7, -15.9):
        strip(main[19468:19716], x, 0.07, 0.62, steel, 1.16)
    for j in range(19472, 19710, 24):
        block(
            main[j] + right[j] * -16.3 - [0, 0, 0.55],
            right[j],
            0.63,
            0.88,
            1.96,
            cement,
        )
    # Two shed roofs with open end bays above the western service tracks.
    shift = np.linspace(0, 2.3, 166)
    for west, east in [(-131.55, -112.3), (-112.3, -93.0)]:
        width = east - west
        row = main[19483:19649] + right[19483:19649] * (
            (west + east) / 2 + shift[:, None]
        )
        strip(row, 0, width / 2, 8.47, 0x1391989B, 0.42)
        for sign in (-1, 1):
            strip(row, sign * (width / 2 - 0.15), 0.145, 8.1, 0x13505A63, 0.89)
            strip(row, sign * 3.2, 0.8, 8.55, 0x1385A6B4, 0.08)
        for k in range(0, len(row), 12):
            u = right[19483 + k]
            block(row[k] + [0, 0, 7.35], u, width, 0.32, 0.73, steel)
            # Columns follow the measured gaps between pairs of tracks.
            for sign in ((-1, 1) if east == -93.0 else (-1,)):
                block(
                    row[k] + u * (sign * width / 2) - [0, 0, 0.55],
                    u,
                    0.38,
                    0.46,
                    7.94,
                    cement,
                )
    print("Oi depot", len(segments), "ways", len(parked), "trains")
    return segments, np.array(parked)


def export(parked):
    with (ROOT / "OiYard.bin").open("wb") as f:
        f.write(struct.pack("<4sI", b"OY01", len(parked)))
        parked[:, :, [0, 2, 1]].astype("<f4").tofile(f)
