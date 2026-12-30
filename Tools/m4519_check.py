"""Verify the JO extension pack and check both train envelopes in metres."""

import struct
from pathlib import Path
import numpy as np

file = Path("Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/YokosukaTokyo.m3pack")
with file.open("rb") as f:
    magic, n, total, bins = struct.unpack("<4sIII", f.read(16))
    assert magic == b"JO01" and bins == (n + 99) // 100
    pose = np.fromfile(f, "<f", 8 * n).reshape(-1, 8).astype(float)
    ref = np.fromfile(f, "<f", n)
    offsets = np.fromfile(f, "<u4", bins + 1).astype(int)
    assert offsets[-1] == total and offsets[0] == 0 and np.all(np.diff(offsets) >= 0)
    assert file.stat().st_size == f.tell() + 16 * total
    assert np.all(np.isfinite(pose)) and np.all(np.abs(pose[:, 5]) < 0.06)
    # Validate the delivered connection against the actual northbound mesh path.
    with file.with_name("NorthTraffic.bin").open("rb") as traffic:
        assert traffic.read(4) == b"NT01"
        for _ in range(5):
            size = int.from_bytes(traffic.read(4), "little")
            shared = np.fromfile(traffic, "<f", size*3).reshape(-1,3)[:,[0,2,1]]
    split = size-1
    assert ref[split-1] >= 0 and ref[split] == -1
    assert np.max(abs(pose[split,[0,1,4]]-shared[-1])) < .001
    assert np.max(abs(pose[split:10501,5])) < .026
    assert pose[9400,4] - max(pose[split,4],pose[10500,4]) > 6
    s = np.arange(n)
    from m4521_stations import separation
    gap = separation(s)
    failures = 0
    counts = np.zeros(256, dtype=int)
    for tile, num in enumerate(np.diff(offsets)):
        data = np.fromfile(f, "<u4", 4 * num).reshape(-1, 3, 4)
        if tile < 81:
            continue
        vertices = data.view("<f4")[:, :, [0, 2, 1]].astype(float)
        assert np.isfinite(vertices).all()
        counts += np.bincount(data[:, 0, 3] >> 24, minlength=256)
        mid = vertices.mean(1)
        j = np.full(len(mid), tile * 100)
        for _ in range(3):
            delta = mid[:, :2] - pose[j, :2]
            j = np.clip(j + np.rint((delta * pose[j, 2:4]).sum(1)).astype(int), 0, n - 1)
        lat = (vertices[:, :, 0] - pose[j, None, 0]) * pose[j, None, 3] - (
            vertices[:, :, 1] - pose[j, None, 1]
        ) * pose[j, None, 2]
        z = vertices[:, :, 2] - pose[j, None, 4]
        for x in (0, gap[j]):
            clash = (lat.min(1) < x + 1.56) & (lat.max(1) > x - 1.56) & (z.max(1) > 0.13) & (z.min(1) < 4.3)
            if clash.any():
                print(
                    tile,
                    j[clash].min(),
                    j[clash].max(),
                    clash.sum(),
                    [hex(k) for k in np.unique(data[clash, 0, 3])[:4]],
                )
                failures += clash.sum()
    print("faces by material", counts[:25], "clashes", failures)
    assert all(counts[i] for i in (6, 10, 15, 16, 17, 18, 23, 24)) and not failures

# Check both passenger faces and the overlap of the paired elevated rails
# with the JO corridor south of Nishi-Oi, in the actual exported mesh.
from m4521_stations import PLATFORMS
with file.open("rb") as f:
    f.seek(16+36*n+4*(bins+1))
    mesh=np.memmap(file, "<u4", "r", offset=f.tell(), shape=(total,4))

def section(i,kind):
    tile=i//100
    raw=mesh[offsets[tile]:offsets[tile+1]]
    xyz=raw[raw[:,3]>>24==kind].view("<f4")[:,[0,2,1]].astype(float)
    delta=xyz-np.r_[pose[i,:2],pose[i,4]]
    x=delta[:,0]*pose[i,3]-delta[:,1]*pose[i,2]
    return x,delta[:,2],delta[:,:2]@pose[i,2:4]

for stop,platforms in PLATFORMS.items():
    for start,end,left,width,number in platforms:
        assert 321<=end-start<=341
        if number in (2,4):
            assert start<=stop-301 and end>=stop+5
        i=(start+end)//2
        x,y,d=section(i,11)
        surface=x[(abs(y-1.1)<.06)&(abs(d)<4)]
        for edge in (left,left+width):
            assert np.any(abs(surface-edge)<.09),(number,edge)
        print('JO platform',number,start+17690,end+17690)
for i in range(19550,20600,100):
    x,y,d=section(i,11)
    deck=x[(abs(d)<4)&(abs(y-10.13)<.1)]
    assert len(deck) and deck.min()<0 and deck.max()>gap[i],i
print('Shinkansen overhead span checked')

from m4522_shinagawa import ISLANDS
# Station structures are batched into the tile containing 24639.
i=24662
x,y,d=section(i,11)
surface=x[(abs(y-1.1)<.06)&(abs(d)<4)]
x,y,d=section(i,15)
rails=x[(abs(d)<4)&(abs(y)<.2)]
for start,end,left,right,numbers in ISLANDS:
    if 13 in numbers:
        assert start<=24784-301 and end>=24784+5
    for edge in (left,right):
        assert np.any(abs(surface-edge)<.09),(numbers,edge)
    for center in ([left-1.7,right+1.7] if len(numbers)==2 else [left-1.7]):
        half=.751 if numbers[0]>=21 else .567
        for rail in (center-half,center+half):
            assert np.any(abs(rails-rail)<.09),(numbers,rail)
    print('Shinagawa',numbers,start+17690,end+17690)
