"""Geometry shared by the JT and JO standalone pack generators."""

import struct
import numpy as np
from m453_sources import arc, interp

parts = []


def emit(x, color):
    a = np.empty((len(x), 3, 4), "<u4")
    a.view("<f4")[:, :, :3] = x[:, :, [0, 2, 1]]
    a[:, :, 3] = color
    parts.append(a)


def ribbon(a, b, c):
    emit(np.stack([a[:-1], b[:-1], b[1:], a[:-1], b[1:], a[1:]], 1).reshape(-1, 3, 3), c)


def side(p):
    v = np.gradient(p[:, :2], axis=0)
    return np.c_[v[:, 1], -v[:, 0], np.zeros(len(p))] / np.maximum(0.001, np.linalg.norm(v, axis=1))[:, None]


def strip(p, x, w, y, c, h=0):
    a = side(p)
    l = p + (x - w) * a + [0, 0, y]
    r = p + (x + w) * a + [0, 0, y]
    ribbon(l, r, c)
    if h:
        ribbon(l - [0, 0, h], l, c)
        ribbon(r, r - [0, 0, h], c)
        if c == cement and y == 1.1 and h >= 1.6:
            # Island and side platforms. Close both ends along the actual
            # skew of the slab, including variable-width Kawasaki platforms.
            for end in (np.stack([l[0],r[0]]), np.stack([r[-1],l[-1]])):
                ribbon(end, end-[0,0,.18], 0x0BDDDACF)
                ribbon(end-[0,0,.18], end-[0,0,.26], 0x13494C50)
                ribbon(end-[0,0,.26], end-[0,0,h], c)


def boxes(p, u, w, l, h, c):
    v = u[:, [1, 0, 2]] * [-1, 1, 0]
    base = np.stack(
        [p + u * (a * w / 2) + v * (b * l / 2) for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)]], 1
    )
    x = np.concatenate([base, base + [0, 0, h]], 1)
    faces = [[4, 5, 6, 7]] + [[j, (j + 1) % 4, (j + 1) % 4 + 4, j + 4] for j in range(4)]
    emit(x[:, np.array(faces)[:, [0, 1, 2, 0, 2, 3]]].reshape(-1, 3, 3), c)


def block(p, u, w, l, h, c):
    boxes(p[None], u[None], w, l, h, c)


from m3_track import bed_profile, HALF_SPACING, RAIL, RAIL_SURFACES

rail = 0x0FB7B9B7
steel = 0x137D8084
wire = 0x15292D31
cement = 0x0BB8B1A6


def track(p, main=False, *, standard=False, chainage=None, tie_origin=0):
    half = 0.751 if standard else HALF_SPACING
    wide = half - HALF_SPACING
    u = side(p)
    bed = [p + u * x + [0, 0, y] for x, y in bed_profile(wide)]
    for j in range(3):
        ribbon(bed[j], bed[j + 1], 0x0A867970 if j == 1 else 0x0A73675F)
    for x in (-half, half):
        if main:
            # Reuse the Ofuna rail section with fewer longitudinal samples.
            indexes = np.unique(np.r_[np.arange(0, len(p), 2), len(p) - 1])
            row = [p[indexes] + u[indexes] * (x + w) + [0, 0, h] for w, h in RAIL]
            for left, rightEdge, (color, kind) in zip(row, row[1:], RAIL_SURFACES):
                ribbon(left, rightEdge, (kind << 24) | color)
        else:
            strip(p, x, 0.033, 0, rail, 0.143)
    if main:
        d = arc(p)
        ties = interp(np.arange((0.13 - tie_origin) % 0.65, d[-1], 0.65), d, p)
        if len(ties) > 1:
            across = side(ties)
            boxes(ties - [0, 0, 0.2], across, 2.24 + 2 * wide, 0.22, 0.057, 0x119D978E)
            palette = np.array([0x119D978E, 0x11A59E93, 0x1199938A, 0x11ADA69A])
            parts[-1].reshape(-1, 10, 3, 4)[:, :2, :, 3] = palette[
                (np.arange(len(ties)) * 37 // 7) % 4, None, None
            ]
            for x in (-half, half):
                a = ties + x * across - [0, 0, 0.141]
                f = across[:, [1, 0, 2]] * [-1, 1, 0]
                plate = np.stack(
                    [
                        a + across * w + f * l
                        for w, l in [(-0.128, -0.095), (0.128, -0.095), (0.128, 0.095), (-0.128, 0.095)]
                    ],
                    1,
                )
                emit(plate[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 3), 0x124B4038)
    strip(p, 0, 0.014, 5.1, wire, 0.028)
    if chainage is None:
        strip(p, 0, 0.012, 5.95, wire)
        return
    # Use the portal chainage rather than track length on parallel curves.
    stations = np.asarray(chainage) if np.ndim(chainage) else chainage + np.arange(len(p))
    phase = ((stations - 24) % 40) / 40
    sag = 1.32 * phase * (1 - phase)
    messenger = p.copy()
    messenger[:, 2] += 5.95 - sag
    strip(messenger, 0, 0.011, 0, wire, 0.02)
    ix = np.flatnonzero((np.diff((stations - 24) // 5, prepend=(stations[0] - 24) // 5) != 0) & (phase > 0))
    bottom = p[ix] + [0, 0, 5.1]
    top = messenger[ix]
    for direction in (u[ix], u[ix][:, [1, 0, 2]] * [-1, 1, 0]):
        delta = direction * 0.008
        ends = np.stack([bottom - delta, bottom + delta, top + delta, top - delta], 1)
        emit(ends[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 3), wire)


def beam(a, b, width, depth, color):
    axis = b - a
    axis /= np.linalg.norm(axis)
    u = np.cross(axis, [0, 0, 1] if abs(axis[2]) < 0.99 else [1, 0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(axis, u) * depth / 2
    u *= width / 2
    rim = np.array([u + v, u - v, -u - v, -u + v, u + v])
    ribbon(a + rim, b + rim, color)


def tree(base, u, h, rng):
    from m3_grove import tree_mesh
    # Preserve the random sequence of the surrounding lots.
    angle=rng.uniform(0,2*np.pi,72)[0]
    parts.extend(tree_mesh(base,h,angle))


def gantry(main, right, j, group, left, end):
    span = end - left

    def portal(x, h):
        return main[j] + right[j] * x + [0, 0, h]

    for x in (left, end):
        block(portal(x, -0.61), right[j], 0.24, 0.24, 7.85, steel)
        block(portal(x, -0.61), right[j], 0.55, 0.58, 0.71, cement)
    for h in (6.35, 7.13):
        block(portal((left + end) / 2, h), right[j], span + 0.18, 0.19, 0.13, steel)
    n = max(4, round(span / 1.65))
    for k in range(n):
        beam(
            portal(left + k * span / n, 6.41 + 0.78 * (k % 2)),
            portal(left + (k + 1) * span / n, 7.19 - 0.78 * (k % 2)),
            0.078,
            0.081,
            steel,
        )
    for x in group:
        block(portal(x, 5.1), right[j], 0.06, 0.07, 1.25, wire)
        for h in (5.99, 6.09, 6.19):
            block(portal(x, h), right[j], 0.18, 0.18, 0.05, 0x14C0B6A4)
        reach = 0.86 if (j // 40) % 2 else -0.86
        beam(portal(x, 5.14), portal(x + reach, 5.43), 0.045, 0.045, steel)
        beam(portal(x + reach, 5.43), portal(x + reach, 6.4), 0.052, 0.05, steel)


from rail_passengers import waiting


def station(main, right, vec, a, b, x, w, number, offset=None):
    dst = bytearray()

    def person_point(dx, h, d):
        j = int(d)
        pt = main[j] + (main[j + 1] - main[j]) * (d - j) + right[j] * dx
        return pt[0], pt[2] + h, pt[1]

    def pack_person(buf, points, color, kind):
        buf.extend(struct.pack("<fffI", *points[0], color | (kind << 24)))

    def section(d):
        if offset is not None:
            return offset[int(d)] / 2, offset[int(d)] - 3.42
        return x, w

    facing = 1 if x < 0 else -1
    groups = [(facing, j, 2 + (j // 7) % 3) for j in range(a + 9, b - 7, 19)]
    waiting(person_point, pack_person, dst, section, groups, seed=int(a))
    parts.append(np.frombuffer(dst, "<u4").reshape(-1, 3, 4))
    if number is None:
        return
    # White platform numbers on suspended boards facing approaching trains.
    for j in range(a + 14, b - 6, 42):
        center, width = section(j)
        at = main[j] + right[j] * (center + facing * (width / 2 - 1.24))
        block(at + [0, 0, 4.21], right[j], 0.87, 0.12, 0.91, 0x14202B)
        block(at + [0, 0, 5.1], right[j], 0.055, 0.06, 0.45, steel)
        direction = np.r_[vec[j], 0]
        for seg in {1: "bc", 2: "abdeg", 3: "abcdg", 4: "bcfg", 6: "acdefg", 7: "abc"}[number]:
            dx, h = {
                "a": (0, 0.28),
                "b": (0.18, 0.14),
                "c": (0.18, -0.14),
                "d": (0, -0.28),
                "e": (-0.18, -0.14),
                "f": (-0.18, 0.14),
                "g": (0, 0),
            }[seg]
            height = 0.07 if dx == 0 else 0.29
            block(
                at - direction * 0.072 + right[j] * dx + [0, 0, 4.66 + h - height / 2],
                right[j],
                0.4 if dx == 0 else 0.07,
                0.024,
                height,
                0x08EEEEE8,
            )


def facade_kind(seed):
    # One style per building, stable across chunks and camera changes.
    return (24, 38, 39, 40)[((int(seed) * 2654435761) >> 30) & 3]


def city_facade(m, j, ground, base, photo_uv):
    ids = photo_uv[:, 0] != 0
    matched = int(ids.sum())
    if matched:
        emit(m[ids], photo_uv[ids])
        m = m[~ids]
    normals = np.cross(m[:, 1] - m[:, 0], m[:, 2] - m[:, 0])
    wall = np.abs(normals[:, 2]) < 0.35 * np.linalg.norm(normals, axis=1)
    emit(m[~wall], 0x13868582)
    if wall.any():
        faces = m[wall]
        u = np.where((abs(normals[wall, 0]) > abs(normals[wall, 1]))[:, None], faces[:, :, 1], faces[:, :, 0])
        v = faces[:, :, 2] - ground
        # Keep all three UVs on the same repeat interval. Per-vertex
        # modulo used to stretch windows across the 12-bit packing seam.
        tile = np.array([(11.5, 13, 14.5)[j % 3], (11.6, 12.4)[j % 2]])
        coords = np.stack([u, v], axis=2) / tile
        coords -= np.floor(coords.min(axis=1, keepdims=True))
        scale = np.maximum(1, coords.max(axis=1, keepdims=True) * 256 / 4095)
        uv = np.rint(coords * 256 / scale).astype("<i4")
        emit(faces, (facade_kind(base) << 24) | uv[:, :, 0] | (uv[:, :, 1] << 12))
    return matched
