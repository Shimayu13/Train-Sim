"""Shinagawa–Tamachi, JT metres. Plan from © OpenStreetMap contributors."""

import numpy as np
from m4527_corridor import ease, turnout

# The approaches continue beyond the OSM bridge (way 695796251).
BRIDGE = (22766, 23275)


# Offsets sampled every 50 m from 695796249/250/251/254 and their continuations.
def flyover(s, jk, jd, jy, yd):
    samples = np.arange(22700, 23451, 50)
    blend = ease((s - 22676) / 105) * ease((23505 - s) / 120)
    for x, y in [
        (
            jk,
            [
                -14.4,
                -12.5,
                -12.1,
                -12.5,
                -12.4,
                -12.8,
                -15.5,
                -18.5,
                -20.2,
                -21.6,
                -22.9,
                -24.2,
                -24.4,
                -23.3,
                -21.4,
                -20.2,
            ],
        ),
        (
            jd,
            [
                -5.5,
                -5.5,
                -5.3,
                -5.8,
                -5.5,
                -4.7,
                -4.3,
                -4.7,
                -4.8,
                -4.9,
                -5.7,
                -7.1,
                -8.1,
                -6.9,
                -5.5,
                -5.4,
            ],
        ),
        (
            jy,
            [
                -28.4,
                -25,
                -24,
                -25.5,
                -27.1,
                -27.5,
                -25.1,
                -20.6,
                -16.1,
                -14.3,
                -15.1,
                -16.7,
                -17.6,
                -16.3,
                -14.5,
                -14,
            ],
        ),
        (
            yd,
            [
                -20.6,
                -19.5,
                -19.5,
                -21.4,
                -22.7,
                -21.1,
                -18,
                -14.9,
                -10.8,
                -10.5,
                -11.6,
                -12.7,
                -13.4,
                -11.4,
                -10,
                -9,
            ],
        ),
    ]:
        x += blend * (np.interp(s, samples, y) - x)


def deck(path):
    from north_geometry import strip, block, side, steel, cement

    a, b = BRIDGE
    row = path[a : b + 1]
    u = side(row)
    for sign in (-1, 1):
        strip(row, sign * 1.86, 0.085, 0.34, cement, 0.91)
        strip(row, sign * 1.86, 0.045, 1.22, steel, 0.075)
        strip(row, sign * 1.86, 0.035, 0.78, steel, 0.055)
        strip(row, sign * 1.81, 0.12, -1.38, steel, 0.2)
        for i in range(0, len(row), 3):
            block(
                row[i] + u[i] * sign * 1.86 + [0, 0, 0.33],
                u[i],
                0.09,
                0.09,
                0.91,
                steel,
            )
    for i in range(a + 8, b - 8, 24):
        strip(path[i : i + 2], 0, 1.78, -1.51, steel, 0.12)


# OSM 1159843861, 211240816, 211240821. Order is increasing JT chainage.
LINKS = (
    (23662, 23721, "JY+", "JY-"),
    (24041, 24112, "JK+", "JY+"),
    (24042, 24112, "JY+", "JK+"),
)


def links(routes):
    for a, b, origin, target in LINKS:

        def get(key):
            start, x = next((start, x) for k, start, _, x in routes if k == key)
            return x[a - start : b - start + 1]

        yield a, b, turnout(get(origin), get(target), 0, b - a)


def switches(main, right, routes):
    from north_geometry import block, strip, rail, HALF_SPACING, wire

    for a, b, x in links(routes):
        p = main[a : b + 1] + right[a : b + 1] * x[:, None]
        for sign in (-1, 1):
            strip(p, sign * HALF_SPACING, 0.033, 0.002, rail, 0.143)
            strip(p[3:11], sign * (HALF_SPACING - 0.12), 0.02, -0.009, rail, 0.11)
            strip(p[-11:-3], sign * (HALF_SPACING - 0.12), 0.02, -0.009, rail, 0.11)
        strip(p, 0, 0.014, 5.11, wire, 0.028)
        for i in range(13, len(p) - 13):
            block(p[i] - [0, 0, 0.235], right[a + i], 2.25, 0.23, 0.075, 0x119D978E)
