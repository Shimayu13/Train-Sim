"""Compare cached OSM carriageways with packed A4 road and terrain triangles."""
import csv
from xml.etree import ElementTree as ET
import shapely as sh
from m46_apply import read,res,Path,np
from m46_spacing import Corridor

root=Path('Local/M453')
ways={}
for file in [root/f'b{i}.osm' for i in (0,1,2,9)]+[Path('Local/M46/Streets/gap.osm')]:
    osm=ET.parse(file)
    nodes={n.get('id'):((float(n.get('lon'))-139.531)*90900,
                        (float(n.get('lat'))-35.354)*110950) for n in osm.iter('node')}
    for w in osm.iter('way'):
        tags={n.get('k'):n.get('v') for n in w.iter('tag')}
        kind=tags.get('highway')
        if kind not in ('primary','secondary','tertiary','unclassified','residential','service','trunk','primary_link','secondary_link'):continue
        if any(tags.get(k,'no')!='no' for k in ('bridge','tunnel')):continue
        if tags.get('service') in ('parking_aisle','driveway'):continue
        ways[w.get('id')]=kind,sh.LineString([nodes[n.get('ref')] for n in w.findall('nd')])

c=Corridor()
axis=sh.LineString(c.p).buffer(61)
samples=[]
for key,(kind,line) in ways.items():
    if not line.intersects(axis):continue
    d=np.arange(1,line.length,2)
    if not len(d):continue
    xy=sh.get_coordinates(sh.line_interpolate_point(line,d))
    s,x=c.project(xy)
    delta=sh.get_coordinates(sh.line_interpolate_point(line,d+2))-sh.get_coordinates(sh.line_interpolate_point(line,np.maximum(0,d-2)))
    u=c.u[np.clip(np.rint(s).astype(int)-5350,0,len(c.u)-1)]
    ok=(s>=5350)&(s<9450)&(abs(x)<=60)&(abs((delta*u).sum(1))<=.423*np.linalg.norm(delta,axis=1))
    for j in np.flatnonzero(ok):samples.append((key,kind,d[j],s[j],x[j],*xy[j]))
p=np.array([v[-2:] for v in samples])
import os
_,data,idx=read(Path(os.getenv('A4_PACK_DIR',res))/'Yokohama.m3pack')
nearest=np.full(len(p),np.inf)
def height(code):
    z=np.full(len(p),-np.inf)
    for k in (0,1):
        raw=data[idx[k,52]:idx[k,97]].view('<u4').reshape(-1,3,4)
        ids=raw[:,0,3]
        use=ids>>24==code
        if code==29:use&=~np.isin(ids,[0x1dd9d7c6,0x1d565454])
        a=raw[use].view('<f4')[:,:,:3].astype(float)
        xy=a[:,:,[0,2]]
        tree=sh.STRtree(sh.polygons(xy))
        if code==29 and len(a):
            (ip,_),dist=tree.query_nearest(sh.points(p),return_distance=True,all_matches=False)
            np.minimum.at(nearest,ip,dist)
        i,j=tree.query(sh.points(p),predicate='intersects')
        v=xy[j]-p[i,None]
        b=np.roll(v,-1,axis=1)
        w=np.roll(v[:,:,0]*b[:,:,1]-v[:,:,1]*b[:,:,0],-1,axis=1)
        valid=abs(w.sum(1))>1e-8
        np.maximum.at(z,i[valid],(w[valid]*a[j[valid],:,1]).sum(1)/w[valid].sum(1))
    return z
road,ground=height(29),height(2)
state=np.select([~np.isfinite(road),~np.isfinite(ground),road<ground-.03],
                ['missing','unknown','buried'],'covered')
out=Path('Local/M46/Streets/parallel.csv')
with out.open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['osm_way','class','along','JT_m','right_m','east','north','road','terrain','nearest_m','result'])
    for row,a,b,dist,label in zip(samples,road,ground,nearest,state):w.writerow([*row,a,b,dist,label])
print('sample counts',dict(zip(*np.unique(state,return_counts=True))))
runs=[]
for i,(key,kind,d,s,x,*_) in enumerate(samples):
    if not i or key!=samples[i-1][0] or d!=samples[i-1][2]+2 or state[i]!=state[i-1]:runs.append([])
    runs[-1].append(i)
for run in sorted(runs,key=len,reverse=True):
    i=run[0]
    if len(run)<8 or state[i]=='covered':continue
    print(state[i],len(run)*2,*samples[i][:2],round(samples[i][3]),round(samples[run[-1]][3]),round(samples[i][4]),round(max(nearest[run]),1),round(min(road[run]-ground[run]),2) if state[i]=="buried" else "-")
