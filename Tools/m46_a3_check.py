"""Inspect A3 platform edges, canopy continuity, stair openings and departure bridge."""
import argparse
import csv
import numpy as np
from m46_apply import read,res,root
from m3_alignment import alignment,roads,up,platform_gap
from m4_stations import wells
from m46_totsuka import UP_WELLS,LIFTS

parser=argparse.ArgumentParser()
parser.add_argument('--staged',action='store_true')
work=root.with_name('A3')
folder=work if parser.parse_args().staged else res
line,height=np.frombuffer(read(folder/'Ofuna.m3pack')[0],'<f4').reshape(2,-1,4)
offsets,_,_=alignment(line[:,:2])
assert np.ptp(line[5097:5289,2])<.0001
assert np.ptp(line[5290:5409,2])>.001
assert 5350-301.128>=5047+.5 and 5350+8.5<=5359-.5


def inspect(name):
    route,data,bins=read(folder/(name+'.m3pack'))
    assert route==read(res/(name+'.m3pack'))[0]
    xyz=np.concatenate([data[a:b] for a,b in bins[:,[49,55]]]).view('<f4').reshape(-1,3,4)[:,:,:3]
    # Intersect each triangle's projected edges with a transverse section.
    def section(t):
        i=int(t)+50
        a,b,e,n=line[i]
        near=xyz[np.abs(xyz[:,0,2]-b)<45]
        u=near[:,:,0]-a
        v=near[:,:,2]-b
        d=u*e+v*n-(t-int(t))
        other=np.roll(d,1,axis=1)
        rows,j=np.where((d>=0)!=(other>=0))
        f=d[rows,j]/(d[rows,j]-other[rows,j])
        def sample(p):
            return p[rows,j]*(1-f)+p[rows,j-1]*f
        return sample(u*n-v*e),sample(near[:,:,1])-height[i,0]
    # Check both rails and the bed at the pack join, in driving coordinates.
    objects=data[bins[1,52]:bins[1,55]].view('<f4').reshape(-1,3,4)
    kinds=objects[:,0,3].view('<u4')>>24
    for kind in (15,10):
        faces=objects[kinds==kind]
        for t in range(5320,5366):
            a,b,e,n=line[t+50]
            u=faces[:,:,0]-a
            v=faces[:,:,2]-b
            d=u*e+v*n-.25
            i,j=np.where((d>=0)!=(np.roll(d,1,axis=1)>=0))
            f=d[i,j]/(d[i,j]-d[i,j-1])
            dx=u*n-v*e
            hit=dx[i,j]*(1-f)+dx[i,j-1]*f
            for road in (up,0,roads[2],roads[7]):
                centre=offsets[road][t+50]
                if name=='Yokohama' and t>=5350 and road==roads[7]:
                    centre=offsets[road][5400]
                for sign in (-1,1):
                    target=centre+sign*(.567 if kind==15 else 1.23)
                    assert np.min(abs(hit-target))<.09,(name,kind,t,road,sign)
    records=[]
    for index,left,right,start,end,openings in ((5,up,0,5047,5359,UP_WELLS),(6,roads[2],roads[7],5039,5364,wells)):
        for t in sorted(set(range(start,end,5))|{end-1,5172,5190,LIFTS[index],5350}):
            x,y=section(t+.12)
            a=offsets[left][t+50]+platform_gap
            b=offsets[right][t+50]-platform_gap
            if name=='Yokohama' and index==6 and t>=5350:
                b=offsets[right][5400]-platform_gap
            deck=x[abs(y-1.09)<.012]
            roof=x[(y>4.8)&(y<6.1)]
            for edge in (a,b):
                assert np.min(abs(deck-edge))<.04,(name,index,t,edge)
                assert np.min(abs(roof-edge))<.25,(name,index,t,'roof')
            records.append([index,t,round(float(b-a),3)])
        for a,b,d in openings:
            t=(a+b)//2
            x,y=section(t+.1)
            mid=(offsets[left][t+50]+offsets[right][t+50])/2
            for sign in (-1,1):
                assert np.any((abs(x-mid-1.3*sign)<.09)&(abs(y-1.09)<.02))
            assert not np.any((abs(x-mid)<1.1)&(abs(y-1.09)<.01)),(name,index,t)
    x,y=section(5375.1)
    assert np.any((abs(x)<5)&(y>7.3)&(y<11)),name
    print(name,len(records),'platform sections, 4 wells and pedestrian bridge')
    return records


rows=inspect('Ofuna')
extended=inspect('Yokohama')
assert [r for r in extended if r[1]<5350]==[r for r in rows if r[1]<5350]
with (work/'platforms.csv').open('w') as f:
    writer=csv.writer(f)
    writer.writerow(['island','m','width_m'])
    writer.writerows(extended)
