"""JT chainage in metres. OSM © contributors, smoothed to preserve clearances."""

import numpy as np
from m4527_corridor import ease, fair

A, B = 13969, 14180


def through(s, jk, jd):
    # Outer platform roads 731099899 / 731099895. Don't collapse the
    # inner faces where the north throat narrows.
    blend = ease((s - 13435) / 250) * ease((14680 - s) / 280)
    for line, ref in [
        (jk, [-18, -23, -27.7, -28.4, -27.8, -25.4, -20.3, -15, -14.6]),
        (jd, [-5.2, -4.8, -4.1, -4.5, -4.7, -4.5, -4.35, -5.6, -5.7]),
    ]:
        target = np.interp(
            s, [13600, 13790, 13952, 14006, 14043, 14099, 14180, 14284, 14400], ref
        )
        line += blend * (target - line)


def layout(routes):
    roads = {k: x for k, a, p, x in routes if k.startswith("JK") and a == 0}
    west, east = roads["JK+"], roads["JK-"]
    s = np.arange(len(west))
    # 456676903, 731099897, 731099896, 456676907
    mid = fair(
        np.interp(
            s,
            [13504, 13615, 13825, 13963, 14043, 14181, 14244, 14363, 14463, 14557],
            [-10, -11, -11.4, -15.6, -15.65, -11.7, -9.6, -9.8, -11, -8.9],
        ),
        18,
    )
    mid = west + (mid - west) * ease((s - 13504) / 132)
    # Second depot lead rejoins the common road immediately before the islands.
    lead = mid + (
        fair(
            np.interp(s, [13593, 13743, 13885, 13963], [-14.3, -19.2, -18.9, -15.6]), 16
        )
        - mid
    ) * ease((s - 13593) / 85) * ease((13963 - s) / 78)
    return west, lead, mid, east


def faces(roads, west):
    a, b = (roads[0], roads[2]) if west else (roads[2], roads[3])
    left = a[A : B + 1, None] + 1.76
    right = b[A : B + 1, None] - 1.76
    assert (right - left).min() > 2.8
    return (left + right) / 2, right - left


def sidings(main, right, roads, contacts, track):
    from north_geometry import block, strip, steel, rail, HALF_SPACING
    from m4527_corridor import turnout

    west, lead, mid, east = roads
    for x, a, b in [(mid, 13504, 14557), (lead, 13593, 13963)]:
        j = np.arange(a, b + 1)
        path = main[j] + right[j] * x[j, None]
        track(path, True, chainage=j)
        for k in j[j % 40 == 24]:
            contacts.setdefault(k, []).append(x[k])
        if b == 14557:
            block(path[-1], right[b], 2.1, 0.46, 1.05, steel)
    for a, b, source, dest in [
        (13825, 13920, east, mid),
        (13885, 13952, lead, west),
        (14187, 14251, mid, east),
        (14236, 14284, mid, west),
    ]:
        j = np.arange(a, b + 1)
        x = turnout(source, dest, a, b)
        p = main[j] + right[j] * x[:, None]
        # Only fill sleepers away from the parent trackbeds.
        for k in np.flatnonzero(np.minimum(abs(x - source[j]), abs(x - dest[j])) > 1.5):
            block(p[k] - [0, 0, 0.24], right[j[k]], 2.36, 0.23, 0.12, 0x13767368)
        for side in (-HALF_SPACING, HALF_SPACING):
            strip(p, side, 0.033, 0.002, rail, 0.143)


def bridge_axes(routes, down):
    west, _, _, east = layout(routes)
    for left, right in ((west, east), (np.zeros_like(down), down)):
        sl = slice(10740, 11181)
        half = (right[sl] - left[sl]) / 2
        assert half.min() > 1.6 and half.max() < 2.65, (half.min(), half.max())
        yield (left[sl] + right[sl]) / 2, half
