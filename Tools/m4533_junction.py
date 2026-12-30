"""OSM © contributors. Distances along the JT pack, heights approximate."""

import numpy as np

NAMBU = {
    str(k)
    for k in (
        136161645,
        136161646,
        136161641,
        136161644,
        24398906,
        136161638,
        1455051583,
        1455051584,
        687983339,
        1357896781,
        136161647,
        136161649,
        136161643,
        863772504,
        1453095385,
        136161639,
    )
}
RIVER = {str(k) for k in (136165976, 170886001, 136165977, 225291327)}
COVER = {"170885999", "225291326"}


def terminal(main, right, ways, poly, project, lo, contacts, track, block, steel):
    # Keep OSM's curved approach to the road bridge, then ease into the island.
    from m4532_bridges import join_map

    rows = []
    for index, keys in enumerate(
        (
            (136161646, 136161644, 24398906, 1455051583, 136161649),
            (136161645, 136161641, 136161638, 1455051584, 136161647),
        )
    ):
        xy = join_map(keys, ways, poly, project)
        j, x = project(xy)
        keep = np.flatnonzero(x > -80)
        a = int(j[keep[0]])
        s = np.arange(a, 10187)
        off = np.interp(s, j[keep], x[keep])
        blend = np.clip((s - 9860) / 190, 0, 1)
        target = (-19.45, -31.75)[index]
        off += (target - off) * blend**2 * (3 - 2 * blend)
        kernel = np.hanning(41)
        off = np.convolve(np.pad(off, 20, mode="edge"), kernel / kernel.sum(), "valid")
        if index:
            # Maintain perpendicular spacing even on the oblique approach.
            first = rows[0][0][s]
            limit = first - 3.75 * np.hypot(1, np.gradient(first))
            off = .5 * (off + limit - np.hypot(off - limit, .15))
        path = main[s] + right[s] * off[:, None]
        track(path, True, chainage=s)
        lo[s] = np.minimum(lo[s], off - 2.4)
        for pos in s[(s % 40 == 24) & (s < 10051)]:
            contacts.setdefault(pos, []).append(float(off[pos - a]))
        block(path[-1], right[s[-1]], 2.08, 0.45, 1.05, steel)
        rows.append((np.interp(np.arange(len(main)), s, off), a))
    for i in (0, 1):
        s = np.arange(9909, 9962)
        t = (s - s[0]) / (s[-1] - s[0])
        x = rows[i][0][s]
        off = x + (rows[1 - i][0][s] - x) * t * t * (3 - 2 * t)
        # Rails only, so the crossing does not double the sleeper bed.
        from north_geometry import strip

        for side in (-0.5335, 0.5335):
            strip(main[s] + right[s] * off[:, None], side, 0.033, 0.002, steel, 0.143)
    return rows
