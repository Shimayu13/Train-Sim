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


from m4532_bridges import JK, JK_WAYS, yokohama
import struct

main = np.c_[p[:, :2], p[:, 4]].astype(float)
right = np.c_[p[:, 3], -p[:, 2], np.zeros(len(p))]
poly = lambda ids: np.array([n[i] for i in ids])
routes = []
with open(
    "Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/NorthTraffic.bin", "rb"
) as f:
    assert f.read(4) == b"NT01"
    for key, way in zip(JK, (136165717, 136165716)):
        path = np.fromfile(f, "<f4", 3 * struct.unpack("<I", f.read(4))[0]).reshape(
            -1, 3
        )[:, [0, 2, 1]]
        j, x = project(path[:, :2])
        a, b = JK_WAYS[key]
        k = project(poly(w[str(way)][0]))[0]
        assert max(abs(k.min() - a), abs(k.max() - b)) <= 2
        ix = (j >= a) & (j <= b)
        assert np.ptp(path[ix, 2]) < 0.08
        assert np.min(path[ix, 2] - main[j[ix], 2]) > 9
        assert x[ix].min() < 0 < x[ix].max()
        routes.append(
            (
                key,
                0,
                np.array([np.interp(np.arange(len(p)), j, c) for c in path.T]).T,
                x,
            )
        )
start,_,_,end = JK["JK+"]
pair = [r[2][start:end+1] for r in routes]
assert np.max(abs(pair[0][:,2]-pair[1][:,2])) < .025
print("JK paired height error", np.max(abs(pair[0][:,2]-pair[1][:,2])))
rows = []
yokohama(
    w,
    poly,
    project,
    main,
    right,
    routes,
    np.zeros(len(p)),
    {},
    [],
    lambda path, *args, **kw: rows.append(path),
)
assert len(rows) == 2
for path, route, start in zip(rows, routes, (1170, 1182)):
    assert np.allclose(path[0], route[2][start])
    j, x = project(path[:, :2])
    assert np.max(abs(path[(j>=1600)&(j<2160),2]-main[j[(j>=1600)&(j<2160)],2])) < .025
    crossing = (abs(x) < 3) & (j > 2600)
    assert crossing.any() and np.min(path[crossing, 2] - main[j[crossing], 2]) > 9
    grade = np.diff(path[:, 2]) / np.linalg.norm(np.diff(path[:, :2], axis=0), axis=1)
    assert np.max(abs(grade)) < 0.026, np.max(abs(grade))
    print(
        route[0], j[crossing].min(), j[crossing].max(), np.max(abs(np.diff(path[:, 2])))
    )

# Check the five crossover centre lines and both depot entries at their
# modelled endpoints, independently of the clipped background tracks.
from m4541_higashi import throat, yard_entry, LINKS
links=[]
throat([(project(row[:,:2])[0],row) for row in rows],routes[1][2],
       lambda path,*args,**kwargs:links.append(path))
assert len(links)==5
for path,(start,end,_,_) in zip(links,LINKS):
    assert len(path)==end-start+1
    assert np.isfinite(path).all()
    assert np.max(np.linalg.norm(np.diff(path,axis=0),axis=1))<1.2
for way,k,station in [('363169650',-1,1734),('363169642',0,1779)]:
    xy=poly(w[way][0])
    j,x=project(xy)
    aligned=yard_entry(xy,j,x,routes[1][2])
    assert np.linalg.norm(aligned[k]-routes[1][2][station,:2])<.001
    assert np.allclose(aligned[-1-k],xy[-1-k])
print("Higashi-Kanagawa: 5 links and 2 feeder points")
