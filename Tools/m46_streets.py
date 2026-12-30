"""A4h roadside furniture. Prepare with Shapely, replay in Blender with NumPy."""
import json,struct
from pathlib import Path
import numpy as np
from m3_grove import Grove

plan=Path(__file__).with_suffix('.json')

def prepare():
    import shapely as sh
    from m46_apply import read,res
    from m46_access import paths
    from m46_spacing import Corridor
    from m46_a4 import transition
    from m4520_alignment import smooth
    c=Corridor()
    d=json.loads(Path('Local/M453/corridor.json').read_text())
    _,data,idx=read(res/'Yokohama.m3pack')
    raw=data[idx[1,53]:idx[1,95]].view('<u4').reshape(-1,3,4)
    tri=raw[raw[:,0,3]>>24==2].view('<f4')[:,:,:3]
    xy=tri[:,:,[0,2]].astype(float)
    dem=sh.STRtree(sh.polygons(xy))
    def ground(p):
        ix=dem.query(sh.Point(p),predicate='intersects')
        if not len(ix):return None
        v=xy[ix]-p
        b=np.roll(v,-1,axis=1)
        w=np.roll(v[:,:,0]*b[:,:,1]-v[:,:,1]*b[:,:,0],-1,axis=1)
        return float(np.max((w*tri[ix,:,1]).sum(1)/w.sum(1)))
    rails=[]
    for k,r in d['tracks'].items():
        p=smooth(k,np.array(r))
        if k=='YD':p=transition(p)
        c.move(p[:,:2])
        rails.append(sh.LineString(p[:,:2]).simplify(.06).buffer(8))
    blocks=rails+[sh.Polygon(p).buffer(.35) for p,*_ in d['building']+json.loads(plan.with_name('m46_buildings.json').read_text())]
    blocks.extend(sh.Polygon(p).buffer(.35) for p,*_ in json.loads(Path('Local/M453/C/scene.json').read_text())['building'] if min(y for x,y in p)<8650)
    blocks.extend(sh.LineString(p).buffer(w/2+1) for p,w in d['river'])
    blocks.extend(sh.LineString([ends[0][0],*ends[0][1:],*ends[0][-2::-1],*ends[1]]).buffer(5) for ends in paths.values())
    trunk=sh.LineString([(496,6636),(727,6629),(790,6639),(884,6672),(1013,6718)])
    blocks.append(trunk.buffer(9))
    protected=sh.STRtree(blocks)
    streets=[(np.array(p),w/2) for p,w in d['street']]
    def clear(tree,geom,r):
        return not tree.query(geom,predicate='dwithin',distance=r).size
    # The earlier OSM rectangles left a slit between 139.551E and 35.425N.
    from xml.etree import ElementTree as ET
    osm=ET.parse('Local/M46/Streets/gap.osm')
    nodes={n.get('id'):np.array([(float(n.get('lon'))-139.531)*90900,
                                 (float(n.get('lat'))-35.354)*110950]) for n in osm.iter('node')}
    existing=sh.STRtree([sh.LineString(p[:,:2]) for p,r in streets])
    more=[]
    for way in osm.iter('way'):
        tags={n.get('k'):n.get('v') for n in way.iter('tag')}
        if tags.get('highway') not in ('residential','unclassified','tertiary','secondary','primary','service'):continue
        if 'bridge' in tags or 'tunnel' in tags:continue
        points=[nodes[n.get('ref')] for n in way.findall('nd')]
        width=4 if tags['highway'] in ('residential','service','unclassified') else 8
        for a,b in zip(points,points[1:]):
            mid=(a+b)/2
            if mid[0]<1810 or mid[1]>7890 or np.linalg.norm(mid-[2059,7596])>430:continue
            if not clear(existing,sh.Point(mid),.75):continue
            line=sh.LineString([a,b])
            if line.length<.3 or not clear(protected,line,width*.45):continue
            path=[]
            for q in np.linspace(a,b,1+int(np.ceil(line.length/7))):
                z=ground(q)
                if z is None:break
                path.append([*q,z+.14])
            for x,y in zip(path,path[1:]):
                if abs(x[2]-y[2])>np.linalg.norm(np.subtract(x[:2],y[:2]))*.28:continue
                segment=np.round([x,y],3)
                more.append([segment.tolist(),width])
                streets.append((segment,width/2))
    print('added streets',len(more))
    road=sh.STRtree([sh.LineString(p[:,:2]).buffer(r) for p,r in streets])
    old=sh.STRtree(sh.points(np.array(d['trees'])[:,:2]))
    def inside(q):
        n=q@[.65,1]
        return c.p[0]@[.65,1]+16<n<c.p[4100]@[.65,1]-16
    poles=[]; edges=[]; plants=[]; spans=[]
    rng=np.random.default_rng(4608)
    candidates=[]
    for i,(p,r) in enumerate(streets):
        a,b=p[:,:2]
        length=np.linalg.norm(b-a)
        if length<2 or not inside(a) or not inside(b):continue
        line=sh.LineString([a,b])
        if line.distance(trunk)<8 or abs(p[1,2]-p[0,2])>.16*length:continue
        u=(b-a)/length
        v=u[::-1]*[-1,1]
        for sign in (-1,1):
            side=v*sign
            edge=sh.LineString([a+side*(r+.68),b+side*(r+.68)])
            if not clear(protected,edge,.72):continue
            # Stop raised kerbs at junctions, including unmapped T junctions.
            cut=edge
            for j in road.query(edge,predicate='intersects'):
                if j!=i:cut=cut.difference(road.geometries[j].buffer(.4))
            for seg in sh.get_parts(cut):
                if seg.length<2:continue
                lo,hi=sorted(edge.project(sh.Point(q)) for q in (seg.coords[0],seg.coords[-1]))
                edges.append([i,sign,round(lo,2),round(hi,2)])
                for dist in np.arange((hi+lo)%9+lo,hi,10):
                    q=a+u*dist+side*(r+(.85 if r==2 else .73))
                    point=sh.Point(q)
                    if not clear(road,point,.4) or not clear(old,point,1.5):continue
                    z=ground(q)
                    h=p[0,2]+dist/length*(p[1,2]-p[0,2])
                    if z is None or abs(z-h)>.9:continue
                    candidates.append([*q,min(h,z),*u,sign])
    for row in candidates:
        if poles and np.min(np.linalg.norm(np.array(poles)[:,:2]-row[:2],axis=1))<21:continue
        poles.append(row)
    for i,row in enumerate(poles):
        a=np.array(row[:2])
        for j in np.argsort(np.linalg.norm(np.array(poles)[:,:2]-a,axis=1))[1:7]:
            b=np.array(poles[j][:2])
            if j>=i or np.linalg.norm(b-a)>43 or abs(row[2]-poles[j][2])>3:continue
            if any(abs((b-a)@(np.array(s[3:5])[::-1]*[-1,1]))>5 for s in (row,poles[j])):continue
            if clear(protected,sh.LineString([a,b]),1):
                spans.append([i,int(j)])
                break
    wire=sh.STRtree([sh.LineString([poles[i][:2],poles[j][:2]]) for i,j in spans]+[sh.Point(p[:2]) for p in poles])
    # Concentrate understory and secondary crowns around existing tree stands.
    for x,y,z in d['trees']:
        if rng.random()>.53:continue
        for j in range(3):
            q=np.array([x,y])+rng.uniform(-8,8,2)
            if not inside(q):continue
            pt=sh.Point(q)
            h=rng.uniform(3.8,8.2) if j==0 else rng.uniform(1.1,2.6)
            r=h*(.46 if j==0 else .62)
            if not all(clear(t,pt,dist) for t,dist in [(road,r+1.4),(protected,r),(wire,r+1),(old,r+.8)]):continue
            if plants and np.min(np.linalg.norm(np.array(plants)[:,:2]-q,axis=1))<r+.75:continue
            z=ground(q)
            if z is None:continue
            plants.append([*q,z,h,rng.random()*6.28])
    # Group plants on the far side of the six-track formation, keeping the
    # station throats, river, elevated approaches and road accesses open.
    verge=[]
    planted=sh.STRtree(sh.points(np.array(plants)[:,:2]))
    for sign in (-1,1):
        for j in range(550,3880,21):
            if 1090<j<1520 or 2550<j<2670 or 3420<j<3530:continue
            if rng.random()<.32:continue
            offsets=c.old[j]+c.delta[j]
            outer=offsets.min() if sign<0 else offsets.max()
            width=rng.uniform(11.5,22)
            for k in range(rng.integers(5,12)):
                at=j+rng.integers(-9,10)
                dist=width+rng.uniform(-3,3)
                q=c.p[at]+c.u[at]*(outer+sign*dist)
                h=rng.uniform(3.2,6.5) if k<2 and dist>13 else rng.uniform(.75,2.3)
                pt=sh.Point(q)
                r=h*.58
                if not all(clear(t,pt,margin) for t,margin in [(protected,r),(road,r+1.4),
                            (old,r+.8),(wire,r+1),(planted,r+.6)]):continue
                if any(np.linalg.norm(q-p[:2])<r+.4 for p in verge[-18:]):continue
                z=ground(q)
                if z is None or not np.isfinite(z):continue
                verge.append([*q,z,h,rng.random()*6.28])
    print('verge',len(verge))
    print('edges, poles, spans, plants',len(edges),len(poles),len(spans),len(plants))
    plan.write_text(json.dumps([more,edges,np.round(poles,4).tolist(),spans,np.round(plants,3).tolist(),np.round(verge,3).tolist()],separators=(',',':')))

def geometry():
    more,edges,poles,spans,plants,verge=json.loads(plan.read_text())
    streets=json.loads(Path('Local/M453/corridor.json').read_text())['street']
    streets.extend(more)
    class Site:
        streams=[bytearray(),bytearray()]
        pack=staticmethod(struct.Struct('<fffI').pack)
    grove=Grove(Site)
    for x,y,z,h,t in verge:
        grove.plant(complex(x,y),z,h,h*.43,'shrub' if h<3 else 'broad',t)
    grove=Grove(Site)
    for x,y,z,h,t in plants:
        form='shrub' if h<3 else 'broad' if t>2 else 'upright'
        grove.plant(complex(x,y),z,h,h*(.52 if h<3 else .36),form,t)
    def quad(a,b,c,d,color,k=0):
        for p in (a,b,c,a,c,d):Site.streams[k].extend(Site.pack(p[0],p[2],p[1],color))
    def block(q,u,w,l,h,color,scale=1):
        v=u[::-1]*[-1,1]
        ring=np.array([w*x*u+l*y*v for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]])*.5
        lo=q+np.c_[ring,np.zeros(4)]
        hi=q+np.c_[ring*scale,np.full(4,h)]
        quad(*hi,color,1)
        for j in range(4):quad(lo[j-1],lo[j],hi[j],hi[j-1],color,1)
    for i,(x,y,z,dx,dy,sign) in enumerate(poles):
        p=np.array([x,y,z])
        u=np.array([dx,dy])
        v=np.array([-dy,dx,0])
        block(p-[0,0,.25],u,.224,.224,8.1,0x1e8b8980,.64)
        block(p+[0,0,7.31],u,.105,1.65,.091,0x1e494d4d)
        for a in (-.65,0,.65):block(p+v*a+[0,0,7.4],u,.087,.087,.16,0x1ec4c6bd)
        if i%3==0:
            block(p-v*.57*sign+[0,0,5.51],u,.075,1.18,.09,0x1e727775)
            block(p-v*1.14*sign+[0,0,5.42],u,.21,.55,.13,0x1ed6d8cb)
    for i,j in spans:
        p,q=np.array(poles)[[i,j]]
        if p[3:5]@q[3:5]<0:q[3:5]*=-1
        for a in (-.65,0,.65):
            for t in np.linspace(0,1,7):
                x,y,z,u,v,_=p+(q-p)*t
                b=np.array([x-a*v,y+a*u,z+7.56-1.75*t*(1-t)])
                if t:quad(prev,b,b-[0,0,.032],prev-[0,0,.032],0x1e323537)
                prev=b
    for path,w in more:
        a,b=np.array(path)
        v=(b-a)[[1,0,2]]*[1,-1,0]
        v*=w/(2*np.linalg.norm(v))
        quad(a-v,b-v,b+v,a+v,0x1d55575a)
        for sign in (-1,1):
            p,q=a+v*sign,b+v*sign
            quad(p,q,q-[0,0,.65],p-[0,0,.65],0x1e565454)
    for i,sign,lo,hi in edges:
        p,w=streets[i]
        a,b=np.array(p)
        u=(b-a)/np.linalg.norm((b-a)[:2])
        v=np.array([-u[1],u[0],0])*sign
        def pt(s,d,z):return a+u*s+v*(w/2+d)+[0,0,z]
        def strip(d,e,z,color):
            quad(pt(lo,d,z),pt(hi,d,z),pt(hi,e,z),pt(lo,e,z),color)
        def skirt(d,z,k,color):
            quad(pt(lo,d,z),pt(hi,d,z),pt(hi,d,k),pt(lo,d,k),color)
        width=1.35 if w>4 else .43
        strip(0,width,.105,0x1e979593)
        strip(0,.14,.13,0x1ecac6ba)
        skirt(0,.13,-.5,0x1eb9b7ae)
        skirt(width,.105,-.68,0x1e827f78)
        strip(-.22,-.05,.025,0x1d565454)
        if i>=len(streets)-len(more):
            strip(-.36,-.26,.018,0x1edcdace)
        if w>4 and sign==1:
            for s in np.arange(lo,hi-2,8):
                end=min(s+3.6,hi)
                quad(pt(s,-4.06,.035),pt(end,-4.06,.035),pt(end,-3.94,.035),pt(s,-3.94,.035),0x1ee7e3d3)
    return tuple(np.frombuffer(b,'<u4').reshape(-1,3,4) for b in reversed(Site.streams))

if __name__=='__main__':
    from m46_buildings import stage_pack
    prepare()
    stage_pack(geometry(),Path('Local/M46/Streets'))
