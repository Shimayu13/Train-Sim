"""Prepare the parallel-road patch once against the unpatched A4i corridor."""
from m46_parallel_check import *
from m46_a4 import transition
from m4520_alignment import smooth
import json

if not np.any(state=="buried") or np.count_nonzero(state=="missing")<400:
    raise RuntimeError("Prepare from the original A4i pack, before parallel road additions")
scene=json.loads((root/'corridor.json').read_text())
rails=[]
for key,path in scene['tracks'].items():
    v=smooth(key,np.array(path))
    if key=='YD':v=transition(v)
    c.move(v[:,:2])
    rails.append(sh.LineString(v[:,:2]))
tracks=sh.union_all(rails)
buildings=sh.STRtree([sh.Polygon(q) for q,*_ in scene['building']+
    json.loads(Path('Tools/m46_buildings.json').read_text())])
old=np.array(json.loads(Path('Tools/m46_streets.json').read_text())[2])[:,:2]
raw=data[idx[1,52]:idx[1,97]].view('I').reshape(-1,3,4)
g=raw[raw[:,0,3]>>24==2].view('f')[:,:,:3].astype(float)
xy=g[:,:,[0,2]]
tree=sh.STRtree(sh.polygons(xy))
# Lower shared DEM vertices on both sides of each triangle edge. Keep the rail bed.
cuts={}
for i in np.where(state=='buried')[0]:
    for j in tree.query(sh.Point(p[i]),predicate='intersects'):
        for x,y in xy[j]:
            if tracks.distance(sh.Point(x,y))<4:continue
            dz=ground[i]-road[i]+.085
            cuts[x,y]=max(dz,cuts.get((x,y),0))
paths=[]
for run in runs:
    if state[run[0]]!='missing':continue
    key,kind,d,station,x,*_=samples[run[0]]
    line=ways[key][1]
    a=max(0,d-1.6)
    b=min(line.length,samples[run[-1]][2]+1.6)
    coords=sh.get_coordinates(sh.line_interpolate_point(line,np.linspace(a,b,len(run)+2)))
    ok=sh.distance(tracks,sh.points(coords))
    w=3.25 if kind in ('primary','secondary','tertiary','trunk') else 1.85
    # Reconcile OSM with the final six-track spacing; keep a usable carriageway.
    near=sh.get_coordinates(sh.shortest_line(sh.points(coords),tracks))[1::2]
    outward=(coords-near)/ok[:,None]
    shift=np.maximum(0,3.65+min(w,2.55)-ok)
    for step in (1,-1):
        for j in (range(1,len(shift)) if step==1 else range(len(shift)-2,-1,-1)):
            shift[j]=max(shift[j],shift[j-step]-.18)
    coords+=outward*shift[:,None]
    ok=sh.distance(tracks,sh.points(coords))
    width=np.minimum(w,ok-3.55)
    elev=[]
    for q in coords:
        j=tree.query(sh.Point(q),predicate='intersects')
        if not len(j):
            elev.append(np.nan)
            continue
        v=xy[j]-q
        u=np.roll(v,-1,axis=1)
        weights=np.roll(v[:,:,0]*u[:,:,1]-v[:,:,1]*u[:,:,0],-1,axis=1)
        elev.append(max((weights*g[j,:,1]).sum(1)/weights.sum(1))+.105)
    valid=np.flatnonzero(np.isfinite(elev)&(width>1.1))
    for ix in np.split(valid,np.where(np.diff(valid)>1)[0]+1):
        if len(ix)<2:continue
        r=coords[ix]
        z=np.array(elev)[ix]
        # Smooth the running surface without hiding it below DEM peaks.
        for order in (range(1,len(z)),range(len(z)-2,-1,-1)):
            for j in order:
                k=j-order.step
                z[j]=max(z[j],z[k]-.12*np.linalg.norm(r[j]-r[k]))
        tangent=np.gradient(r,axis=0)
        normal=tangent[:,::-1]*[-1,1]/np.linalg.norm(tangent,axis=1)[:,None]
        side=np.sign((c.p[int(np.clip(station-5350,0,len(c.p)-1))]-r[0])@normal[0])
        width2=width[ix]
        space=np.minimum(1.28 if w>2 else .65,ok[ix]-width2-2.85)
        # Limit the outside footprint where houses front directly onto the road.
        rays=sh.linestrings(np.stack([r,r-side*normal*6],axis=1))
        ii,jj=buildings.query(rays,predicate='intersects')
        limit=np.full(len(r),6.)
        np.minimum.at(limit,ii,sh.distance(sh.points(r[ii]),sh.intersection(rays[ii],buildings.geometries[jj])))
        limit=np.minimum.reduce([limit,np.r_[limit[1:],6],np.r_[6,limit[:-1]]])-.19
        segments=sh.linestrings(np.stack((r[:-1],r[1:]),axis=1))
        u,v=buildings.query(segments,predicate='dwithin',distance=5)
        dist=sh.distance(segments[u],buildings.geometries[v])-.10
        for j in (u,u+1):np.minimum.at(limit,j,dist)
        outside=np.minimum(width2,limit-.28)
        walk=np.minimum(np.where(width2>2.4,1.25,.83),limit-outside)
        assert outside.min()>.7
        poles=[]
        for j in range(4,len(r)-2,16):
            foot=r[j]-side*normal[j]*(outside[j]+.36)
            if (walk[j]>.5 and tracks.distance(sh.Point(foot))>6 and not buildings.query(sh.Point(foot),predicate='dwithin',distance=.8).size
                and np.linalg.norm(old-foot,axis=1).min()>12):
                poles.append(j)
                old=np.vstack((old,foot))
        paths.append([key,int(side),np.column_stack((r,z,width2,space,outside,walk)).round(4).tolist(),poles])
print('paths, poles, terrain',len(paths),sum(len(v[-1]) for v in paths),len(cuts))
Path('Tools/m46_parallel.json').write_text(json.dumps([paths,[[x,y,h] for (x,y),h in cuts.items()]],separators=(',',':'),allow_nan=False))
