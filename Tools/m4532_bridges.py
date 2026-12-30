"""OSM (© contributors) offsets in metres from the Yokohama JT seam.
Bridge abutments are projected nodes. Grade limits and deck levels are estimates.
"""

import numpy as np
from m4520_north import ramp

# 136165717 and 136165716 have staggered abutments.
JK_WAYS = {"JK+": (4755,4839), "JK-": (4784,4841)}
# Both tracks share the same vertical alignment over the union of mapped spans.
JK_DECK = 4493  # Yokohama North Route, OSM 352724043/044
JK_SPAN = (4340,4755,4841,5422)
JK = dict.fromkeys(JK_WAYS,JK_SPAN)
JH = (
    (741807143, 136088525, 136088508, 136088509, 136088491, 136088444),
    (741807144, 136088541, 136088511, 136088531, 136088449, 136088438),
)
JH_KEYS = {str(k) for row in JH for k in row}


def elevation(main, span, level):
    # Interpolate between the approach levels, avoiding DEM bumps on the deck.
    start, a, b, end = span
    s = np.arange(len(main))
    z = main[:, 2]
    rise = ramp(s, start, a, b, end, 1.0)
    target = max(z[a : b + 1]) + level
    return rise * (target - z)


def join_map(keys, ways, poly, project):
    from m453_sources import arc, interp

    line = []
    for key in keys:
        points = poly(ways[str(key)][0])
        if not line:
            if project(points)[0][0] > project(points)[0][-1]:
                points = points[::-1]
        else:
            if np.linalg.norm(line[-1] - points[-1]) < 0.01:
                points = points[::-1]
            assert np.linalg.norm(line[-1] - points[0]) < 0.01
            points = points[1:]
        line.extend(points)
    line = np.array(line)
    d = arc(line)
    return interp(np.arange(0, d[-1], 1), d, line)


def yokohama(ways, poly, project, main, right, routes, hi, contacts, piers, track):
    from north_geometry import strip, side, cement, block, steel, beam

    jk = {k: p for k, _, p, _ in routes if k.startswith("JK")}
    paired=[]
    for index, keys in enumerate(JH):
        xy = join_map(keys, ways, poly, project)
        j, x = project(xy)
        last = np.flatnonzero(x < -78)[0]
        xy, j, x = xy[:last], j[:last], x[:last]
        # Outer JK rails feed the inner Yokohama Line platform faces.
        anchor = jk["JK-" if index else "JK+"]
        start = 1182 if index else 1170
        target = 24.24 if index else 19.66
        s = np.arange(start, 1671)
        blend = np.clip(np.maximum(1295 - s, s - 1510) / 155, 0, 1)
        off = target + (np.interp(s, j, x) - target) * blend * blend * (3 - 2 * blend)
        w = np.clip((s - start) / (1295 - start), 0, 1)
        on = (main[s] + right[s] * off[:, None])[:, :2]
        on = anchor[s, :2] + (on - anchor[s, :2]) * (w * w * (3 - 2 * w))[:, None]
        xy = np.vstack([on, xy[j > 1670]])
        # Fair in map coordinates so the near-perpendicular crossing stays smooth.
        kernel = np.hanning(35)
        fair = np.stack(
            [
                np.convolve(np.pad(c, 17, mode="edge"), kernel / kernel.sum(), "valid")
                for c in xy.T
            ],
            1,
        )
        weight = np.clip(
            np.minimum(np.arange(len(xy)), np.arange(len(xy))[::-1]) / 24, 0, 1
        )
        weight[: len(s)] *= np.clip(np.maximum(1295 - s, s - 1510) / 16, 0, 1)
        xy += (fair - xy) * weight[:, None]
        j, x = project(xy)
        end = 2809 if index else 2797
        # The far end leaves the corridor still above the ground tracks.
        lift = elevation(main, (2162, 2670, 2883, 3480), 10.3)
        tangent = np.gradient(main[:, :2], axis=0)
        station = j + np.sum((xy - main[j, :2]) * tangent[j], axis=1)
        path = np.c_[xy, np.interp(station, np.arange(len(main)), main[:, 2] + lift)]
        path[0] = anchor[start]
        paired.append((station,path))
        track(path, True, chainage=j)
        np.maximum.at(hi, j, x + 2.4)
        for pos in range(1304, 2163, 40):
            contacts.setdefault(pos, []).append(float(np.interp(pos, j, x)))
        a = np.searchsorted(j, 2162)
        u = side(path)
        from m4541_higashi import abutment
        abutment(path,a)
        strip(path[a:], 0, 1.88, -0.46, cement, 1.08)
        for sign in (-1, 1):
            strip(path[a:], sign * 1.83, 0.05, -0.13, steel, 0.35)
        for left, stop in ((2162, 2634), (end, 2883 if index else 2882)):
            span = path[(j >= left) & (j <= stop)]
            for sign in (-1, 1):
                strip(span, sign * 1.89, 0.08, -0.49, steel, 1.26)
        for i in range(a + 15, len(path), 25):
            if lift[j[i]] > 2:
                piers.append((path[i], u[i], lift[j[i]], j[i], x[i]))
        for i in range(a + 16, len(path), 40):
            direction = 1 if index else -1
            foot = path[i] + direction * u[i] * 2.16
            block(foot - [0, 0, 0.5], u[i], 0.19, 0.19, 6.91, steel)
            beam(foot + [0, 0, 6.28], path[i] + [0, 0, 6.28], 0.11, 0.11, steel)
            block(path[i] + [0, 0, 5.1], u[i], 0.06, 0.06, 1.18, steel)
        print("JH", index, start, "bridge", 2162, 2634, end, 2883, "exit", j[-1])

    return paired


def tsurumi_terminal(main, right, ways, poly, project):
    from north_geometry import strip, block, steel, cement

    for key, label, sign in [(819808981, 3, 1), (1584581202, 4, -1)]:
        j, x = project(poly(ways[str(key)][0]))
        a, b = j.min(), j.max()
        s = np.arange(a, b + 1)
        road = (
            (1593642886, 865532599, 1593642884)
            if label == 3
            else (1593642885, 865532598, 1593642883)
        )
        pts = np.concatenate([poly(ways[str(k)][0]) for k in road])
        i, u = project(pts)
        order = i.argsort()
        edge = np.interp(s, i[order], u[order]) + sign * 1.76
        back = x.max() if sign > 0 else x.min()
        width = np.abs(edge - back)
        assert width.min() > 2.2
        row = main[s] + [0, 0, 10.25]
        center = (edge + back) / 2
        strip(row, center[:, None], width[:, None] / 2, 1.1, cement, 1.65)
        strip(row, (edge + sign * 0.5)[:, None], 0.14, 1.12, 0xE2B747)
        strip(row, center[:, None], width[:, None] / 2, 5.37, steel, 0.25)
        strip(row, back, 0.075, 2.21, steel, 1.11)
        for k in range(3, len(s), 10):
            block(
                row[k] + right[s[k]] * (back - sign * 0.32) + [0, 0, 1.1],
                right[s[k]],
                0.24,
                0.26,
                4.02,
                steel,
            )
            block(
                row[k] + right[s[k]] * center[k] - [0, 0, 11.1],
                right[s[k]],
                0.9,
                1,
                10.55,
                cement,
            )
        stop = 6897
        block(
            main[stop]
            + right[stop] * np.interp(stop, i[order], u[order])
            + [0, 0, 10.28],
            right[stop],
            1.98,
            0.44,
            1.05,
            steel,
        )


def map_jk(routes, ways, poly, project, main, right, down):
    """Fit each JK approach to its own OSM centreline, preserving station controls."""
    for key, ids in (("JK+", (136165719,136165717)), ("JK-", (1167529313,136165716))):
        _,_,path,x = next(row for row in routes if row[0]==key)
        xy = join_map(ids,ways,poly,project)
        j,off = project(xy)
        along = j + ((xy-main[j,:2])*right[j,:2][:,::-1]*[-1,1]).sum(1)
        order = np.argsort(along)
        s = np.arange(3800,4930)
        target = np.interp(s,along[order],off[order])
        win = np.hanning(75)
        target = np.convolve(np.pad(target,37,mode="edge"),win/win.sum(),"valid")
        u = np.clip(np.minimum((s-3800)/190,(along.max()-s)/105),0,1)
        if key=="JK+":
            target=np.where(s<4500,np.maximum(target,down[s]+3.95),target)
        else:
            target=np.minimum(target,x[s])
        x[s] += (target-x[s])*u*u*(3-2*u)
        path[s,:2] = main[s,:2]+right[s,:2]*x[s,None]
    a,b = [row[3] for row in routes if row[0].startswith("JK")]
    assert np.min((b-a)[3800:4930]) > 3.5


def approach_edges(path, main, key):
    from north_geometry import strip,ribbon,cement,steel,side
    a,_,_,b = JK[key]
    sign = -1 if key=="JK+" else 1
    row = path[a:b+1]
    u = side(row)*sign
    edge = row+u*1.89
    strip(edge,0,.105,-.42,steel,1.19)
    strip(edge,0,.09,.38,cement,.81)
    strip(edge,0,.11,.43,steel,.055)
    strip(row,sign*1.65,.092,-.25,0x13575B5E,.18)
    for start,end in ((a,JK_DECK),(b-132,b)):
        idx=np.arange(start,end+1)
        foot=edge[idx-a].copy()
        foot[:,2]=main[idx,2]-.61
        ribbon(edge[idx-a]-[0,0,.46],foot,cement)
