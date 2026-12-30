import numpy as np
from pathlib import Path
import struct, tempfile, shutil
from rail_equipment import Signal, build
from m4524_profile import (R, n, w, p, s, v, h, smooth, ease, tsurumi, shared_end, stops, river,
    mouth, profile, ref, P, U, gap, D, express, lift, deck, fast)
from m4521_stations import PLATFORMS, side_platforms, shinagawa_tiles
import m4522_shinagawa as shinagawa_station
import m4523_tokyo as tokyo_station
from north_geometry import (facade_kind,
    parts,
    emit,
    ribbon,
    side,
    strip,
    boxes,
    block,
    tree,
    gantry,
    station,
    city_facade,
    steel,
    cement,
)
from north_geometry import track

# Right-side island platforms. Keep a continuous second road for traffic.
sections = [
    [
        17624,
        18700,
        19800,
        20900,
        22000,
        23100,
        24200,
        25300,
        26400,
        27500,
        28600,
        29350,
        29770,
        30700,
        31800,
        32425,
        33300,
        34400,
        35500,
        36600,
        37700,
        38400,
        38876,
    ],
    [38876, 39900, 41000, 42000, 42504, 43500, 44600, 45700, 46700, 47241, 48100, 48700, 49163],
]


def markers(lo, hi):
    dst = bytearray()

    def emit(buf, points, color, kind=0):
        for pt in points:
            buf.extend(struct.pack("<fffI", *pt, color | (kind << 24)))

    def beam(x, h, s, w, height, end, col, kind=0):
        v = [
            point(x + dx * w, h + dh * height, z)
            for z in (s, end)
            for dx, dh in [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
        ]
        for a, b, c, d in [(0, 1, 2, 3), (7, 6, 5, 4)] + [
            (i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)
        ]:
            emit(dst, [v[a], v[b], v[c], v[a], v[c], v[d]], col, kind)

    for section in sections:
        for slot, m in enumerate(section):
            i = m - 17690
            if not lo <= i < hi or not slot:
                continue
            x, north, dx, dn, z = profile[i, :5]

            def point(u, h, s):
                return x + dn * u + dx * s, z + h, north - dx * u + dn * s

            sig = Signal(
                "T",
                "TU",
                0,
                -1,
                "four",
                0,
                plate="出" if i - 30 in stops else "1",
                slot=71 if slot == 20 else (112 if section is sections[1] else 48) + slot,
                centre=4.38,
            )
            build(
                beam,
                point,
                emit,
                dst,
                lambda *_: 0,
                lambda *_: 0,
                [],
                lambda _: ["TU"],
                {("T", "TU"): "TU"},
                [sig],
            )
            if i - 30 in stops:
                x, north, dx, dn, z = profile[i - 30, :5]
                build(beam, point, emit, dst, None, None, [], None, {}, [], stop=(0, -2.12 if i-30==stops[2] else 2.12, 1.1))
    if dst:
        parts.append(np.frombuffer(dst, "<u4").reshape(-1, 3, 4))


# Group OSM building envelopes by closest 100 m tile.
from collections import defaultdict

lots = defaultdict(list)
grid = defaultdict(list)
for i in range(8300, mouth, 25):
    grid[tuple((p[i] // 100).astype(int))].append(i)
for ids, tags in w.values():
    if "building" not in tags or len(ids) < 4 or ids[0] not in n:
        continue
    x, y = np.floor_divide(n[ids[0]], 100)
    near = [i for j in range(-1, 2) for k in range(-1, 2) for i in grid.get((x + j, y + k), ())]
    if not near:
        continue
    xy = np.array([n[i] for i in ids if i in n])
    c = xy.mean(0)
    i = near[np.argmin(np.linalg.norm(p[near] - c, axis=1))]
    u = U[i, :2]
    span, length = np.ptp(xy @ np.stack([u, v[i]], 1), axis=0) * 0.82
    offset = (c - p[i]) @ u
    if (
        not 3 < span < 48
        or not 3 < length < 50
        or not -130 < offset < 130
        or -13 - span / 2 < offset < 25 + span / 2
    ):
        continue
    levels = tags.get("building:levels", "")
    ht = min(95, 3 * int(levels)) if levels.isdigit() else (7 if span < 10 else 19)
    lots[i // 100].append((np.r_[c, h[i] - 5], U[i], span, length, ht + 4))
from m453_sources import arc

rng = np.random.default_rng(4519)
freight = smooth(
    np.interp(
        s,
        [shared_end, 8400, 8900, 9450, 9900, 10500, 11000, 11800, 12600, 13200, 13700],
        [-46, -10, -14, -9, -9, -24, -28, -9, -10, -20, -85],
    ),
    150,
)


from m4539_ground import relief
ground_delta = relief(s, ease, smooth)
clearance = tsurumi - ground_delta
assert clearance.min() >= 0
goods = deck(freight, -clearance)
edges = np.maximum(5.5, -np.where(s < 13700, freight, express) + 5.4)
edges = np.minimum(edges, 36)
from m4520_north import depot
yard_width = 48 * ease((s-9760)/1150) * ease((12840-s)/1150)
edges = np.maximum(edges, np.where(yard_width>0, -freight+5.4+yard_width, 0))
outer = np.maximum(gap + 5, np.where(s > 22600, np.minimum(express + 6, 36), 0))
edges = np.maximum(edges, 12*ease((s-20400)/350)*ease((21600-s)/350))
outer = np.maximum(outer, 23*ease((s-13900)/400)*ease((15100-s)/400))
outer = np.maximum(outer, 16*ease((s-20400)/350)*ease((21600-s)/350))
outer[24200:25101]=65
crossings = [
    (8836, 18),
    (9427, 14),
    (9771, 4),
    (10850, 9),
    (11905, 12),
    (13046, 10),
    (13350, 18),
    (16621, 19),
    (16906, 8),
    (18446, 4),
    (19502, 21),
    (20495, 9),
    (20664, 7),
    (24132, 11),
]

# Use the same PLATEAU geometry and photographic atlas as JT near Shinagawa.
city_tiles = defaultdict(list)
covered = set()


def city_models():
    import m4529_surfaces as appearance
    with appearance.city as data:
        faces = data["faces"]
        start = 0
        for end in data["ends"]:
            m = faces[start:end]
            base, start = start, end
            xy = m[:, :, :2].reshape(-1, 2)
            c = xy.mean(0)
            if not p[shared_end, 1] - 300 < c[1] < p[mouth, 1] + 260:
                continue
            j = shared_end + 10 * np.argmin(np.linalg.norm(p[shared_end:mouth:10] - c, axis=1))
            if np.linalg.norm(c - p[j]) > 320:
                continue
            x = (xy - p[j]) @ U[j, :2]
            if 24200<=j<25100 and -142<x.mean()<-5:continue
            m[:, :, 2] += street[j, 2] - 2.6 - m[:, :, 2].min()
            left = 45 if j>=22200 else edges[j]+6
            right = 66 if 24200<=j<25100 else max(outer[j], express[j]+7)+6
            selected = appearance.surfaces(m,base,-left-x,x-right,h[j],'jo')
            if selected is None: continue
            m, photo = selected
            low = np.floor(xy.min(0) / 10).astype(int)
            high = np.floor(xy.max(0) / 10).astype(int)
            covered.update((i, k) for i in range(low[0], high[0] + 1) for k in range(low[1], high[1] + 1))
            city_tiles[j // 100].append((m, j, h[j], base, photo))
    appearance.finish("jo")


def building(c, u, b, d, height):
    block(c, u, b, d, height, steel)
    uv = parts[-1][2:, :, 3].reshape(4, 6)
    kind = facade_kind(round(c[0]*10+c[1])) if height > 16 else 23
    for k, width in enumerate((b, d, b, d)):
        x = min(4095, round(max(1, width / 11) * 256))
        y = min(4095, round(height / 12 * 256)) << 12
        uv[k] = (kind << 24) | np.array([0, x, x + y, 0, x + y, y])
    block(c + [0, 0, height], u, b + 0.24, d + 0.24, 0.32, steel)
    if height > 16:
        block(c + [0, 0, height], u, b * 0.34, d * 0.22, 2.8, cement)


def platform(stop):
    if stop==stops[5]:
        tokyo_station.platforms(P,U,v)
        return
    if stop==stops[3]:
        shinagawa_station.platforms(P,U,v)
        return
    if stop in PLATFORMS:
        side_platforms(stop,P,U,v)
        return
    a, b = stop - 310, stop + 20
    row = P[a : b + 1]
    station(P, U, v, a, b, 6.5, 9.64, None)
    strip(row, 6.5, 4.82, 1.1, cement, 1.65)
    strip(row, 6.5, 4.86, 5.76, 0x13898883, 0.26)
    strip(row, 6.5, 0.34, 5.49, steel, 0.24)
    for i in (a, b):
        block(P[i] + 6.5 * U[i] - [0, 0, 0.52], U[i], 9.64, 0.12, 1.61, cement)
    for sign in (-1, 1):
        for dx, width, z, col, depth in [
            (4.67, 0.14, 1.112, 0x0BDDD7C7, 0.07),
            (4.28, 0.14, 1.115, 0xD8AF46, 0),
            (3.9, 0.022, 1.12, 0xEEE6D9, 0),
            (4.83, 0.04, 0.9, steel, 0.12),
            (4.84, 0.05, 5.58, 0x194A81, 0.19),
            (3.2, 0.08, 5.48, steel, 0.14),
        ]:
            strip(row, 6.5 + sign * dx, width, z, col, depth)
        for j in range(a + 4, b, 6):
            block(P[j] + U[j] * (6.5 + sign * 3.2) + [0, 0, 5.22], U[j], 0.19, 2.55, 0.095, 0x08FFF1CB)
    for j in range(a + 5, b, 12):
        c = P[j] + U[j] * 6.5
        if not 35 < ((j - a) % 108) < 49:
            block(c + [0, 0, 1.1], U[j], 0.47, 0.48, 4.38, cement)
            block(c + [0, 0, 1.11], U[j], 0.54, 0.55, 0.93, 0x1342668A)
        block(c + [0, 0, 5.19], U[j], 9.24, 0.28, 0.3, steel)
        if (j - a) % 36 == 5:
            board = c - U[j] * 2.65
            block(board + [0, 0, 4.02], U[j], 1.72, 0.15, 0.78, 0x102133)
            block(board + [0, 0, 4.8], U[j], 0.06, 0.07, 0.44, steel)
            for k in range(2):
                block(
                    board - np.r_[v[j], 0] * 0.08 + [0, 0, 4.2 + k * 0.31],
                    U[j],
                    1.42,
                    0.025,
                    0.055,
                    0x08EBB267,
                )
    for j in range(a + 36, b - 20, 108):
        for k in range(24):
            pt = P[j] + np.r_[v[j], 0] * k * 0.32 + U[j] * 6.5 + [0, 0, 1.1]
            block(pt, U[j], 2.56, 0.33, 0.18 * (k + 1), cement)
            for sign in (-1, 1):
                block(pt + U[j] * sign * 1.32, U[j], 0.12, 0.33, 1 + 0.18 * k, 0x0B969791)
        c = P[j + 18] + U[j + 18] * 6.5
        block(c + [0, 0, 1.1], U[j + 18], 1.1, 3, 0.44, steel)
        block(c + [0, 0, 1.54], U[j + 18], 0.13, 3, 0.55, 0x234978)
    if stop < mouth:
        j = a + 146
        block(P[j] + U[j] * 6.5 + [0, 0, 7.65], U[j], 36, 17, 4.8, cement)
        for x in (-5, 18):
            block(P[j] + U[j] * x - [0, 0, 0.5], U[j], 1.3, 13, 8.2, cement)
        block(P[j] + U[j] * 6.5 - np.r_[v[j], 0] * 8.54 + [0, 0, 9], U[j], 34, 0.12, 2, 0x314353)


# Follow JT through the cut under the south end of Shinagawa. Leave the
# running profiles unchanged and lower the street mesh under the bridge.
jt = np.fromfile(R / "Kawasaki.m3pack", "<f", count=28701 * 8, offset=16).reshape(-1, 8)
js = np.arange(23000, 25101, 10)
lat = []
jt_elevations = []
for i in js:
    delta = jt[:, :2] - p[i]
    j = np.argmin((delta * delta).sum(1))
    lat.append(delta[j] @ U[i, :2])
    jt_elevations.append(jt[j,4])
jtOffset = smooth(np.interp(s, js, lat), 65)
jt_height = np.interp(s,js,jt_elevations)
jt_tiles = shinagawa_tiles(R / "Kawasaki.m3pack", P, U)
cut = ease((s - 22900) / 420) * (1 - ease((s - 24000) / 520))
street = P.copy()
street[:, 2] -= 9.85 * cut + clearance
city_models()
print("PLATEAU", sum(map(len, city_tiles.values())))


# Carry the lower lines into the station fan on the west side.
def shinagawa(l, r, idx):
    base = street[idx]
    parts.extend(jt_tiles.get(l//100,[]))
    if 24200<=l<25100:shinagawa_station.fan(P,U,gap,fast,l,r)
    if l<24200:
        for shift in (0,4.3):
            line=base+U[idx]*(jtOffset[idx,None]+shift)
            line[:,2]+=(jt_height[idx]-line[:,2])*ease((idx-23800)/390)
            track(line,True,chainage=idx)
    if 23300 <= l < 24200:
        strip(P[idx], gap[idx, None] / 2, gap[idx, None] / 2 + 2.85, -0.46, cement, 1.04)
        strip(P[idx], gap[idx, None] / 2, gap[idx, None] / 2 + 2.85, -1.5, 0x13464C51)
        for x in (-2.76, gap[idx, None] + 2.76):
            strip(P[idx], x, 0.1, 0.85, steel, 2.35)
        for i in range(l + 20, r, 40):
            if -11 < jtOffset[i] < 11:
                continue
            block(street[i] + 2 * U[i] - [0, 0, 0.6], U[i], 3.5, 1.5, max(0.1, 9.85 * cut[i] - 0.8), cement)
def urban(l, r, idx):
    line = P[idx]
    bridge = 15600 <= l < 16100
    if l >= 23000:
        shinagawa(l, r, idx)
    if bridge:
        strip(line, 0, 350, -8, 0x527482)
        for bank in (15600, 16100):
            if not l <= bank <= r:
                continue
            along = np.r_[v[bank], 0] * (1 if bank == 15600 else -1)
            shore = P[bank] + np.array([-305, 305])[:, None] * U[bank]
            ribbon(shore - [0, 0, 0.74], shore + along * 19 - [0, 0, 8.1], 0x02615F3A)
            for sign in (-1, 1):
                for dx in range(20, 265, 15):
                    tree(
                        P[bank] + U[bank] * sign * dx - along * 3 - [0, 0, 1.1],
                        U[bank],
                        4 + dx % 5,
                        np.random.default_rng(bank + dx),
                    )

        strip(line, 2.15, 5.12, -0.46, cement, 1.2)
        for x in (-2.72, 7.02):
            strip(line, x, 0.12, 0.32, 0x13566769, 2.33)
            for z in (0.84, 1.29):
                strip(line, x, 0.043, z, steel, 0.07)
            posts = line[::2]
            boxes(posts + side(posts) * x - [0, 0, 1.9], side(posts), 0.17, 0.17, 3.2, steel)
        for i in range(l + 20, r, 50):
            block(P[i] + 2 * U[i] - [0, 0, 8], U[i], 10, 2, 6.5, cement)
    else:
        if 24000<=l<25100:
            # The JO approach used to bury the lower JT tracks under grass.
            boundary=street[idx]-U[idx]*2.1
            lower=boundary.copy()
            lower[:,2]+=ease((idx-24000)/195)*(jt_height[idx]-boundary[:,2]-.48)
            ribbon(lower-145*U[idx],lower,0x0A786E63)
            ribbon(lower-145*U[idx],street[idx]-320*U[idx]-[0,0,.74],0x02818B60)
            ribbon(lower,boundary-[0,0,.74],cement)
            ribbon(boundary-[0,0,.74],street[idx]+320*U[idx]-[0,0,.74],0x02818B60)
        else:
            strip(street[idx], 0, 320, -0.74, 0x02818B60)
        # Gentle earth shoulders beyond the service roads.
        if l < 22900:
            for sign, extent in ((-1,edges),(1,outer)):
                verge = street[idx]+U[idx]*sign*(extent[idx,None]+8)-[0,0,.73]
                ridge = verge + U[idx]*sign*7
                ridge[:,2] += (.45+.32*np.cos(idx/72))*(1-ease((idx-22600)/300))
                ribbon(verge,ridge,0x02778352)
                ribbon(ridge,verge+U[idx]*sign*18,0x028B945B)
        if 22900 <= l < 24200:
            for x in ((-47, 56) if l<24000 else (56,)):
                edge = street[idx] + U[idx] * x
                ribbon(edge - [0, 0, 0.75], edge + np.sign(x) * U[idx] * 17 + [0, 0, 2.7], 0x02615F3A)
                strip(edge, 0, 0.18, 0.5, cement, 1.4)
        # Keep the elevated JO ballast off the lower track 12 approach.
        left = np.full((len(idx),1),-2.1) if 24200<=l<25100 else -edges[idx, None]
        right = outer[idx, None]
        if shared_end <= l < 10500:
            base = street[idx]
            ribbon(base + U[idx]*left - [0,0,.49], base + U[idx]*right - [0,0,.49], 0x0A786E63)
            mid = gap[idx,None]/2
            strip(line, mid, mid+2.9, -.46, 0x0A786E63, .22)
            strip(line, mid, mid+2.94, -.69, cement, 1.1)
            for edge in (-2.9, gap[idx,None]+2.9):
                strip(line, edge, .09, .46, cement, 1.36)
                strip(line, edge, .11, .51, steel, .06)
            # Retained approaches below the first and last free-standing span.
            for mask in (idx <= 8400, idx >= 10300):
                ids = idx[mask]
                if len(ids) < 2:
                    continue
                for offset in (-2.75, gap[ids,None]+2.75):
                    top = P[ids]+U[ids]*offset-[0,0,.72]
                    toe = street[ids]+U[ids]*offset-[0,0,.76]
                    ribbon(top,toe,cement)
                for end in (8400,10300):
                    if l <= end < r and end in ids:
                        block(street[end]+U[end]*gap[end]/2-[0,0,.74],U[end],
                              gap[end]+5.5,1.4,clearance[end],cement)
            for i in range(l+(-l)%25, r, 25):
                if i <= 8400 or i >= 10300:
                    continue
                height = clearance[i]-1.05
                if height <= 0 or any(abs(i-j)<width/2+4 for j,width in crossings):
                    continue
                foot = street[i]+U[i]*gap[i]/2-[0,0,.74]
                block(foot,U[i],3.4,2,height,cement)
                block(foot+[0,0,height-.66],U[i],gap[i]+4,2.3,.68,cement)
        elif 23300 <= l < 24200:
            start=-4.85 if l>=24000 else -52
            ribbon(street[idx]+U[idx]*start-[0,0,.46],street[idx]+U[idx]*32-[0,0,.46],0x0A786E63)
        else:
            ribbon(line + U[idx] * left - [0, 0, 0.46], line + U[idx] * right - [0, 0, 0.46], 0x0A786E63)
        for sign, bound in ((-1, left), (1, right)):
            if 24200<=l<25100:continue
            if l >= 23000 and sign < 0:
                continue
            if 23300 <= l < 24200:
                continue
            verge = street[idx] + U[idx] * bound
            strip(verge, 0, 0.13, 0.53, cement, 1.31)
            strip(verge, 0, 0.15, 0.58, steel, 0.09)
            strip(verge, sign * 4.6, 3.15, -0.62, 0x134E5052)
            strip(verge, sign * 4.6, 0.065, -0.605, 0xD2CEBF)
            for i in range(l + 7, r, 18):
                x = -edges[i] if sign < 0 else outer[i]
                if rng.random() < 0.38 or abs(x - express[i]) < 9 or abs(x - freight[i]) < 8:
                    continue
                if any(abs(i - j) < d for j, d in crossings):
                    continue
                tree(
                    street[i] + U[i] * (x + sign * rng.uniform(1.8, 2.6)) - [0, 0, 0.8],
                    U[i],
                    rng.uniform(3, 7),
                    rng,
                )
        for model in city_tiles[l // 100]:
            city_facade(*model)
        for c, u, b, d, height in lots[l // 100]:
            if l >= 23000 and (c - P[l]) @ U[l] > -50 and (c - P[l]) @ U[l] < 50:
                continue
            if 24200<=l<25100 and -142<(c-P[l])@U[l]<-5:continue
            if tuple(c[:2] // 10) in covered:
                continue
            x = (c - P[l]) @ U[l]
            if -max(edges[l:r]) - b / 2 - 6 < x < max(outer[l:r]) + b / 2 + 6:
                continue
            if min(abs(express[l:r] - x)) < b / 2 + 6 or min(abs(freight[l:r] - x)) < b / 2 + 6:
                continue
            building(c - [0, 0, 9.85 * cut[l] + clearance[l]], u, b, d, height)
        if 10000 <= l < 12600:
            depot(goods, U, idx)
        for i in range(l + 10, r, 45):
            for sign in (-1, 1):
                x = sign * rng.uniform(98, 148)
                ht = rng.uniform(23, 78 if i > 22900 or abs(i - 14400) < 600 else 39)
                if 24200<=l<25100:continue
                if tuple((P[i] + U[i] * x)[:2] // 10) in covered:
                    continue
                building(street[i] + U[i] * x - [0, 0, 6], U[i], rng.uniform(14, 28), rng.uniform(18, 31), ht)
        for j, width in crossings:
            if not l <= j < r:
                continue
            if clearance[j] > 6:
                # Local access beneath JO, ending before the freight pair.
                start = freight[j]+5.2
                block(street[j]+U[j]*(65+start)/2-[0,0,.72],U[j],65-start,width,.30,0x134E5052)
                continue
            c = P[j].copy()
            if 18300<=j<23000:c[2]+=lift[j]
            u = U[j]
            block(c + [0, 0, 8], u, 196, width, 1.25, cement)
            for sign in (-1, 1):
                block(c + np.r_[v[j], 0] * sign * width / 2 + [0, 0, 8], u, 196, 0.25, 2.25, steel)
                block(c + u * sign * (max(43,edges[j]+3) if sign<0 else 43) - [0, 0, 1], u, 1.8, width * 0.68, 9, cement)


def adjacent(l, r):
    for path, start, end, standard in [(goods, shared_end, 13700, False), (fast, 13400, 24200, True)]:
        a, b = max(l, start), min(r, end)
        if b <= a:
            continue
        ids = np.r_[np.arange(a, b, 2), b]
        row = path[ids]
        u = side(row)
        half = 2.2 if standard else 2.13
        for sign in (-1, 1):
            road = row + u * sign * half
            track(road, False, standard=standard, chainage=ids)
            ties = np.arange(0, len(row) - 1, 1 / 3)
            i = ties.astype(int)
            c = road[i] + (road[i + 1] - road[i]) * (ties - i)[:, None] - [0, 0, 0.143]
            across = u[i] * (1.31 if standard else 1.12)
            along = u[i][:, [1, 0, 2]] * [-0.11, 0.11, 0]
            emit(
                np.stack(
                    [
                        c - across - along,
                        c + across - along,
                        c + across + along,
                        c - across - along,
                        c + across + along,
                        c - across + along,
                    ],
                    1,
                ).reshape(-1, 3, 3),
                0x119D978E,
            )
        strip(row, 0, 4.93, -0.47, cement, 1.1)
        strip(row, 0, 4.93, -1.57, 0x13464C51)
        for sign in (-1, 1):
            strip(row, sign * 4.81, 0.11, 0.5, cement, 2.15)
        for j in range(a + (24 - a) % 40, b, 40):
            gantry(path, U, j, [-half, half], -4.65, 4.65)
            if standard:
                if abs(express[j] - jtOffset[j] - 2.15) < 6 and j > 23000:
                    continue
                x = express[j]
                if 20815<=j<=21200:
                    low,high=-14.,15.
                elif -7.6 < x < gap[j] + 7.6:
                    low,high=min(x-6,-6),max(x+6,gap[j]+6)
                else:
                    low=high=None
                if low is not None:
                    block(
                        P[j] + U[j] * (low + high) / 2 + [0, 0, lift[j] - 2.66],
                        U[j],
                        high - low + 1,
                        1.45,
                        1.15,
                        cement,
                    )
                    supports = [low, high]
                else:
                    supports = [x]
                floor = -8 if 15600 <= j < 16100 else -1 - 9.85 * cut[j]
                for dx in supports:
                    block(
                        P[j] + U[j] * dx + [0, 0, floor],
                        U[j],
                        1.7,
                        1.44,
                        lift[j] - floor - (2.6 if len(supports) > 1 else 1.52),
                        cement,
                    )


def tunnel(a, b):
    idx = np.r_[np.arange(a, b, 2), b]
    row = P[idx]
    left = row - U[idx] * 3.8
    right = D[idx] + U[idx] * 3.8
    for wall, sign in [(left, 1), (right, -1)]:
        ribbon(wall - [0, 0, 0.5], wall + [0, 0, 6.75], 0x0B666468)
        for z in (1.24, 1.51, 2.22, 4.95):
            strip(wall, sign * 0.115, 0.08, z, steel, 0.09)
        for j in range(a + 4, b, 5):
            c = P[j] - 3.71 * U[j] if sign == 1 else D[j] + 3.71 * U[j]
            block(c - [0, 0, 0.49], U[j], 0.18, 0.14, 7.2, 0x134A5155)
            if j % 20 == 4:
                block(c + U[j] * sign * 0.22 + [0, 0, 3.42], U[j], 0.24, 2.4, 0.17, 0x08FFF2CD)
                block(c + U[j] * sign * 0.22 + [0, 0, 2.09], U[j], 0.33, 0.65, 0.82, steel)
    ribbon(left + [0, 0, 6.7], right + [0, 0, 6.7], 0x34343A)
    strip(row, -3, 0.6, 0.32, cement, 0.8)
    strip(row, -2.44, 0.038, 0.33, 0xCAB883)
    for j in range(a + (4 - a) % 10, b, 10):
        block(P[j] + U[j] * gap[j] / 2 + [0, 0, 6.11], U[j], gap[j] + 7.6, 0.18, 0.48, steel)
        for x in (0, gap[j]):
            block(P[j] + U[j] * x + [0, 0, 5.1], U[j], 0.055, 0.06, 1.02, steel)
    if a == mouth:
        for path,sign in ((P,-1),(D,1)):
            approach=path[mouth-190:mouth+1]
            strip(approach, sign*3.8, .24, 4.4, cement, 5)
            strip(approach, sign*3.8, .29, 4.55, steel, .15)
        block(P[a] + np.r_[v[a], 0] * 100 + [0, 0, 6.9], U[a], 310, 200, 1.2, 0x02615F3A)
        block(P[a] + 2.15 * U[a] + [0, 0, 6.65], U[a], 22, 2, 2, cement)
        for x in (-6.8, 11.1):
            block(P[a] + x * U[a] - [0, 0, 0.5], U[a], 6, 2, 7.2, cement)


offsets = [0]
tmp = tempfile.TemporaryFile()
lengths = [arc(P), arc(D)]
for tile, l in enumerate(range(0, len(s), 100)):
    r = min(len(s) - 1, l + 100)
    parts.clear()
    markers(l, r)
    l = max(l, shared_end)
    if l < r:
        for path, distance in zip((P, D), lengths):
            track(path[l : r + 1], True, chainage=l, tie_origin=distance[l])
        idx = np.r_[np.arange(l, r, 2), r]
        strip(P[idx], -1.68, 0.12, -0.26, 0x0B929088, 0.32)
        strip(P[idx], -1.68, 0.082, -0.254, 0x13595A57)
        if l < mouth:
            urban(l, r, idx)
            adjacent(l, r)
            for i in range(l + (24 - l) % 40, min(r, mouth), 40):
                if 24200<=i<25100:continue
                if 20840<=i<=21180 or 14340<=i<=14730:
                    gantry(P,U,i,[0,gap[i]],-9.6 if i>20000 else -2.55,14 if i>20000 else 21)
                else:
                    gantry(P, U, i, [0, gap[i]], -2.55, gap[i] + 2.55)
        if r > mouth:
            tokyo_station.throat(P,U,gap,l,r)
            strip(P[idx], gap[idx,None]/2, gap[idx,None]/2+4, -0.46, 0x0A736962)
            tunnel(max(l, mouth), r)
        for stop in stops:
            if l <= stop - 145 < r:
                platform(stop)
    if parts:
        data = np.concatenate(parts)
        data.tofile(tmp)
    offsets.append(tmp.tell() // 16)
output = R / "YokosukaTokyo.m3pack"
stage = output.with_suffix(".tmp")
with stage.open("wb") as out:
    out.write(struct.pack("<4sIII", b"JO01", len(s), offsets[-1], len(offsets) - 1))
    profile.tofile(out)
    ref.tofile(out)
    np.array(offsets, "<u4").tofile(out)
    tmp.seek(0)
    shutil.copyfileobj(tmp, out)
tmp.close()
stage.replace(output)
print(output.stat().st_size)
