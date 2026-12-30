"""Validate both platform edges against smoothed rails and the JK driving path."""
from pathlib import Path
import json
import numpy as np
from m4520_alignment import smooth
from m4531_yokohama import platform, distance, ROADS

root=Path("Local/M453")
resources=Path("Packages/TrainSimKit/Sources/TrainSimGraphics/Resources")
ext=json.loads((root/"E/station.json").read_text())
raw=json.loads((root/"D/city.json").read_text())["tracks"]
raw.update(ext["routes"])
tracks={key:smooth(key,np.array(raw[key])) for pair in ROADS.values() for key in pair}

def clearance(points,line):
    segment=np.diff(line,axis=0)
    lengths=(segment**2).sum(1)
    result=[]
    for point in points:
        gap=point-line[:-1]
        t=np.clip((gap*segment).sum(1)/lengths,0,1)
        result.append(np.linalg.norm(gap-t[:,None]*segment,axis=1).min())
    return np.array(result)

for name,pair in ROADS.items():
    g=platform(name,np.array(ext["platforms"][name]),tracks)
    for side,key in enumerate(pair):
        edge=g[:,side,:2]
        line=tracks[key][:,:2]
        gap=clearance(edge,line)
        size=distance(edge)[-1]
        assert (210<=size<=220 if name=='3-4' else 321<=size<=341)
        assert np.max(abs(gap-1.765))<.012
        print(key,round(size,2),gap.min().round(3),gap.max().round(3))
        if key=="JK4":
            run=np.fromfile(resources/"KeihinUp.bin","<f4",430*8,offset=16).reshape(-1,8)
            assert np.max(abs(clearance(edge,run[:,:2])-1.765))<.015
            # The last 200 m behind the departure marker must fit the island.
            assert np.linalg.norm(run[283,:2]-edge[-1])<20
            assert np.linalg.norm(run[83,:2]-edge[0])<20

from m4524_shinagawa import roads,YARD
p=np.fromfile(resources/"Kawasaki.m3pack","<f4",28701*11,offset=16)
a=p[:28701*8].reshape(-1,8)
down=p[28701*8:].reshape(-1,3)
x=((down[:,[0,2]]-a[:,:2])*a[:,[3,2]]*[1,-1]).sum(1)
fan=roads(x)
for k,parent,start in [(10,11,21582),(11,12,21503),(9,8,21485)]:
    assert abs(fan[k][start]-fan[parent][start])<.001
for k in range(7,11):
    assert abs(fan[k][21920]-YARD[k-7])<.001
for label in (7,9):
    for k in (label,label+1):
        xy=a[:,:2]+fan[k][:,None]*a[:,[3,2]]*[1,-1]
        length=distance(xy[21590:21921])[-1]
        print(k,round(length,2))
        assert 321<=length<=341
