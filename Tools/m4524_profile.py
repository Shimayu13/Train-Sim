import json, numpy as np
from pathlib import Path

R = Path("Packages/TrainSimKit/Sources/TrainSimGraphics/Resources")
f = open(R / "NorthTraffic.bin", "rb")
f.read(4)
for _ in range(5):
    t = (
        np.fromfile(f, "<f", int.from_bytes(f.read(4), "little") * 3)
        .reshape(-1, 3)[:, [0, 2, 1]]
        .astype(float)
    )
down = np.fromfile(f, "<f", int.from_bytes(f.read(4),"little")*3).reshape(-1,3)[:,[0,2,1]].astype(float)
f.close()
a = np.fromfile(R / "YokohamaUp.bin", "<f", offset=16).reshape(-1, 8)[-1]

import gzip

with gzip.open(Path(__file__).with_name("m4518_osm.json.gz"), "rt") as source:
    n, w = json.load(source)
# Yokohama–Tokyo northbound, © OpenStreetMap contributors (ODbL).


ways = {
    k: b
    for k, (b, g) in w.items()
    if g.get("railway") == "rail"
    and not g.get("service")
    and any(i in g.get("name", "") for i in ["横須賀", "品鶴", "総武"])
}
k = "136165369"
raw = []
while True:
    b = ways[k]
    raw.extend(n[i] for i in b)
    if k == "759432998":
        break
    (k,) = [j for j, y in ways.items() if y[0] == b[-1]] or [{"796875396": "152855021"}[k]]


def sample(x):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(x, axis=0), axis=1))]
    return np.column_stack([np.interp(np.arange(int(d[-1])), d, y) for y in np.asarray(x).T])


def smooth(x, r):
    win = np.hanning(2 * r + 1)
    return np.convolve(np.pad(x, r, mode="reflect", reflect_type="odd"), win / win.sum(), "valid")


def ease(x):
    z = np.clip(x, 0, 1)
    return z * z * (3 - 2 * z)


shared_end = len(t)-1
q = sample(raw)
j = np.argmin(np.linalg.norm(q - t[-1, :2], axis=1))
print("join", j, q[j] - t[-1, :2], q[j + 30] - q[j], t[-1] - t[-31])
# NorthTraffic now starts exactly at the final YokohamaUp vertex.
assert np.linalg.norm(t[0]-np.r_[a[:2],a[4]])<.002
p = np.vstack([t[:, :2], q[j + 1 :]])
s = np.arange(len(p))
mix = ease((s - 7850) / 210)
p += mix[:, None] * (np.column_stack([smooth(x, 115) for x in p.T]) - p)
p[:45] = np.column_stack([smooth(x, 13) for x in p[:45].T])
p = sample(p)
s = np.arange(len(p))


# Preserve the actual shared mesh. Decay position and tangent errors
# over the independent approach without shifting downstream station indices.
def join(path, source):
    i = shared_end
    u = np.clip((s[i:] - i) / 150, 0, 1)[:,None]
    slope = source[-1] - source[-2] - (path[i+1] - path[i])
    path[i:] += (source[-1]-path[i])*(1-ease(u)) + 150*slope*u*(1-u)**2
    path[i] = source[-1]

join(p,t[:,:2])
p[:shared_end] = t[:-1,:2]

def at(lon, lat):
    return np.argmin(np.linalg.norm(p - [(lon - 139.531) * 90900, (lat - 35.354) * 110950], axis=1))


stops = np.array(
    [
        at(*pt) + 145
        for pt in [
            (139.6715, 35.5517),
            (139.6637, 35.5733),
            (139.7216, 35.6016),
            (139.74, 35.6285),
            (139.759, 35.6658),
            (139.7655, 35.6819),
        ]
    ]
)
from m4521_stations import PLATFORMS, separation
stops[1:3] = list(PLATFORMS)
stops[3] = 24784

river = at(139.673, 35.5819)
mouth = at(139.74104, 35.63323)
print(stops, stops + 17690, river, mouth, len(s))
h = np.interp(
    s,
    [
        shared_end,
        stops[0],
        stops[1],
        river,
        river + 500,
        stops[2],
        stops[3] - 900,
        stops[3] - 550,
        stops[3] - 200,
        stops[3],
        mouth,
        mouth + 1200,
        stops[4],
        stops[5],
    ],
    [t[-1, 2], -5, 1, 3, 3, -1, 1, 1, -6, -6, -10, -30, -31, -32],
)
h[: len(t)] = t[:, 2]
# Meet the JT deck before the first platform and keep the station level.
h[24000:25124]=np.interp(s[24000:25124],[24000,24415,24900,25123],[h[24000],-7.4,-7.4,-10])
h = smooth(h, 25)
h[:len(t)] = t[:,2]
# Provisional relative deck height, not surveyed rail elevations.
tsurumi = 7.6 * ease((s-shared_end)/(8768-shared_end)) * ease((10500-s)/598)
h += tsurumi
v = np.gradient(p, axis=0)
v /= np.linalg.norm(v, axis=1)[:, None]
curv = np.gradient(np.unwrap(np.arctan2(v[:, 1], v[:, 0])))
print("grade/curv", np.max(abs(np.gradient(h))), np.max(abs(curv)), np.argmax(abs(curv)))
profile = np.c_[p, v, h, np.gradient(h), s * 0, curv].astype("<f")
profile[0] = a
assert max(abs(curv)) < 0.05 and max(abs(np.gradient(h))) < 0.06
ref = np.where(s < shared_end, 17541 + s * 8130 / shared_end, -1).astype("<f")
P = np.c_[p, h]
U = np.c_[v[:, 1], -v[:, 0], s * 0]
gap = separation(s)
D = P + U * gap[:, None]
join(D,down)
for road, source in ((P,t),(D,down)):
    assert np.linalg.norm(road[shared_end]-source[-1]) < .001
    steps = np.diff(road[shared_end:shared_end+155],axis=0)
    assert np.max(abs(steps[0]-(source[-1]-source[-2]))) < .012
    assert np.max(abs(np.linalg.norm(steps,axis=1)-1)) < .08
# Approximate lateral controls sampled from the local OSM extract, in JO metres.
# Keep the Shinkansen deck clear of both roads throughout the side change.
express = smooth(
    np.interp(
        s,
        [
            13400,
            13900,
            14400,
            14900,
            15400,
            16000,
            18000,
            18961, 19446, 19534, 20286, 20668, 20948,
            21800,
            22300,
            22700,
            22900,
            23900,
            24400,
            25000,
            25200,
        ],
        [-98, -57, -18, -11, -14, -9, -8, -9, 1.55, 1.5, 2.1, 1.4, -6.1, -7, -10, 4, 15, 17, 24, 53, 105],
    ),
    140,
)
lift = 1.7 + 8.9 * ease((s - 18300) / 610) * (1 - ease((s - 23000) / 650))
assert min(lift[(express > -7.6) & (express < gap + 7.6) & (s > 19000)]) > 9
def deck(x, z):
    return P + U * x[:, None] + np.c_[0 * s, 0 * s, z]


fast = deck(express, lift)
