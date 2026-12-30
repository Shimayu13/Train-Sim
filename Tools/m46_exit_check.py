"""Verify A2 triangle deltas in both shipped M3A4 files, independent of route bins."""
from collections import Counter
from m46_apply import read, res, root
import numpy as np

import argparse
parser=argparse.ArgumentParser()
parser.add_argument('--bridges',action='store_true')
parser.add_argument('--ring',action='store_true')
parser.add_argument('--entry',action='store_true')
args=parser.parse_args()
bridges=args.bridges
work=root.with_name('A2Bridges' if bridges else 'A2')
count=26 if bridges else 5
if args.ring:
    work=root.with_name('A2Ring')
    count=31
if args.entry:
    work=root.with_name('A2Entry')
    count=54
def faces(pack,k):
    _,data,bounds=pack
    return Counter(data[bounds[k,0]:bounds[k,count]].tolist())

old,new=[read(work/(name+'.m3pack')) for name in ('before','after')]
assert old[0]==new[0]
for k in range(2):
    a,b=faces(old,k),faces(new,k)
    removed,added=a-b,b-a
    assert added
    xyz=np.frombuffer(b''.join(added.elements()),'<f4').reshape(-1,3,4)[:,:,:3]
    assert np.isfinite(xyz).all()
    area=np.linalg.norm(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]),axis=1)
    assert area.min()>0
    for name in ('Ofuna','Yokohama'):
        actual=faces(read(res/(name+'.m3pack')),k)
        assert not (added-actual),name
        assert not (removed & actual),name
    print(k,removed.total(),added.total(),area.min())

if args.ring:
    # Measure actual lens and parapet coordinates on each driver's distance axis.
    for name,slot,side in [('Ofuna',4,1),('Yokohama',20,-1)]:
        route,data,table=read(res/(name+'.m3pack'))
        path=np.frombuffer(route,'<f4').reshape(2,-1,4)[0]
        if slot==20:
            path=np.fromfile(res/"YokosukaUp.bin","<f4",offset=16).reshape(-1,8)[:,:4]
        vertices=data[table[0,24]:table[0,30]].view('<u4').reshape(-1,4)
        tags=vertices[:,3]
        heads=vertices[(tags>>8)==(0x16fa00|slot)]
        relay=(heads[:,3]&32)!=0
        def locate(p):
            i=int(np.argmin(np.linalg.norm(path[:,:2]-p,axis=1)))
            x,z,e,n=path[i]
            return i-50,(p[0]-x)*n-(p[1]-z)*e
        main,offset=locate(heads[~relay].view('<f4')[:,[0,2]].mean(0,dtype=float))
        assert 2758<=main<=2764 and side*offset>1.8,(name,main,offset)
        if slot==20:
            repeat,x=locate(heads[relay].view('<f4')[:,[0,2]].mean(0,dtype=float))
            assert 2535<=repeat<=2546 and repeat<main and x<0
        edges=vertices[tags==0x818e93].view('<f4')[:,[0,2]]
        sites=[s for s,x in map(locate,edges) if abs(x)<3]
        assert sites and main<min(sites) and 2800<min(sites)<max(sites)<2870
        print(name,main,round(float(offset),2),min(sites),max(sites))

if args.entry:
    for name,base,side in [('Ofuna',0,1),('Yokohama',16,-1)]:
        route,data,table=read(res/(name+'.m3pack'))
        path=np.frombuffer(route,'<f4').reshape(2,-1,4)[0]
        if base:
            path=np.fromfile(res/'YokosukaUp.bin','<f4',offset=16).reshape(-1,8)[:,:4]
        v=data[table[0,36]:table[0,51]].view('<u4').reshape(-1,4)
        tag=v[:,3]
        def project(p):
            i=np.argmin(np.linalg.norm(path[:,:2]-p,axis=1))
            x,z,e,n=path[i]
            return int(i)-50,float((p[0]-x)*n-(p[1]-z)*e)
        def lamp(slot,relay=False):
            rows=v[((tag>>8)==(0x16fa00|slot))&(((tag&32)!=0)==relay)]
            assert len(rows)>0
            return project(rows.view('<f4')[:,[0,2]].mean(0,dtype=float))
        block,x=lamp(base+5)
        assert 3788<=block<=3793 and side*x>1.8
        bridge=[project(p) for p in v[tag==0x849494].view('<f4')[:,[0,2]]]
        spans=[s for s,x in bridge if abs(x)<3]
        first=lamp(base+6)[0]
        second=lamp(base+7)[0]
        assert block<min(spans)<3855<4400<max(spans)<first<4772<4958<second
        jo,jx=lamp(23,True)
        jt,tx=lamp(7,True)
        assert first<jo<second and abs(jo-jt)<=1 and 1<tx-jx<1.3
        print(name,block,min(spans),max(spans),first,jo,jt,second)

if args.entry:
    # Sample the shipped contact wire against the OSM-derived siding centre.
    from m3_alignment import alignment,yard
    raw=read(res/'Ofuna.m3pack')[0]
    line,profile=np.frombuffer(raw,'<f4').reshape(2,-1,4)
    offsets,_,_=alignment(line[:,:2],stations=True)
    for name in ('Ofuna','Yokohama'):
        _,data,table=read(res/(name+'.m3pack'))
        region=data[table[0,44]:table[0,51]].view('<u4').reshape(-1,3,4)
        wire=region[region[:,0,3]==0x15393530].view('<f4')[:,:,:3]
        for t in range(4581,4888):
            x,z,e,n=line[t+50]
            target=np.array([x+n*offsets[yard][t+50],5.36+profile[t+50,0],z-e*offsets[yard][t+50]])
            d=wire-target
            longitudinal=d[:,:,0]*e+d[:,:,2]*n
            keep=(longitudinal.min(1)<=0)&(longitudinal.max(1)>=0)
            rows=d[keep]
            u=longitudinal[keep]
            i=np.arange(len(rows))
            lo,hi=u.argmin(1),u.argmax(1)
            fraction=-u[i,lo]/np.maximum(1e-8,u[i,hi]-u[i,lo])
            hit=rows[i,lo]+fraction[:,None]*(rows[i,hi]-rows[i,lo])
            assert np.any((abs(hit[:,1])<.08)&(abs(hit[:,0]*n-hit[:,2]*e)<.4)),(name,t)
        print(name,'307 siding wire sections')
