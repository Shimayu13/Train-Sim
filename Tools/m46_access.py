"""A4g. OSM approach alignments adjusted to the rendered DEM and bridge heads."""
import numpy as np

# Each pair runs outward from the existing deck. Coordinates in the local ENU frame.
# The flat portions retain the elevated path before the first flight.
paths={
 5375: ([(213.5,5301.1),(213,5330)],[(277,5337),(274,5355)]),
 5704: ([(230,5636)],[(266,5669)]),
 6529: ([(429,6460.5),(427,6449)],[(518.5,6412.5)]),
 7969: ([(1643,7269),(1650,7252)],[(1620,7305),(1635,7314),(1636,7310),(1626,7303)]),
 8825: ([(2186,7902),(2175,7918)],[(2242.3,7884.6)])}
ground={5375:(4.02,2.81),5704:(3.2,2.7),6529:(.3,.3),7969:(7.8,7.1),8825:(16,18.23)}

def approaches(landings):
    vertices=[]
    def slab(a,b,w,h,k,depth,paint,endwidth=None,normal=None):
        d=b-a
        side=d[::-1]*[1,-1]/np.linalg.norm(d)
        n=side if normal is None else normal
        r=endwidth if endwidth is not None else w
        p=[(x,z-dz,y,paint) for dz in (depth,0) for (x,y),z in
           ((a-n*w/2,h),(b-side*r/2,k),(b+side*r/2,k),(a+n*w/2,h))]
        for i,j,l,m in [(0,1,2,3),(7,6,5,4)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]:
            vertices.extend(p[q] for q in (i,j,l,i,l,m))
    def post(q,u,h,k,w=.065):
        slab(q-u*w/2,q+u*w/2,w,k,k,k-h,0x91989a)
    def flight(a,b,h,k,paint,stepped):
        length=np.linalg.norm(b-a)
        u=(b-a)/length
        v=u[::-1]*[1,-1]
        slab(a,b,2*half+.10,h-.03,k-.03,.32,paint)
        if stepped:
            count=int(np.ceil((h-k)/.175))
            for j in range(count):
                z=h-(h-k)*j/count
                slab(a+(b-a)*j/count,a+(b-a)*(j+1)/count,2*half,z,z,.23,0xb5b3aa)
        for sign in (-1,1):
            p,q=a+v*sign*half,b+v*sign*half
            for z in (.54,1.09):slab(p,q,.066,h+z,k+z,.07,0x92999b)
            for t in np.linspace(0,1,int(np.ceil(length/1.5))+1):
                z=h+(k-h)*t
                post(p+(q-p)*t,u,z-.09,z+1.06)
    assert landings.keys()==paths.keys()
    for m,(a,b,axis,top,paint) in landings.items():
        for i,start in enumerate((a,b)):
            u=axis*(2*i-1)
            # Turn on the deck itself beside the YD viaduct.
            tight=m==5704
            half=.70 if tight else 1.0
            points=np.array([start+u*(.78 if tight else 1.16),*paths[m][i]])
            bottom=ground[m][i]+.12
            lengths=np.linalg.norm(np.diff(points,axis=0),axis=1)
            runs=np.maximum(0,lengths-2.2)
            runs[lengths<6]=0
            if m==5375 or (m==8825 and i==0):runs[0]=0
            levels=top-(top-bottom)*np.r_[0,np.cumsum(runs)]/runs.sum()
            for j,(p,z) in enumerate(zip(points,levels)):
                # Square landing overlaps both adjoining stringers.
                if tight and j==0:
                    slab(start,start+u*1.56,2.32,z,z,.4,paint)
                else:
                    slab(p-u*1.16,p+u*1.16,2.32,z,z,.4 if j<len(points)-1 else 1.1,paint)
                if j and j<len(points)-1:post(p,u,bottom-3,z-.35,.56)
            # Continue the guard rails around turns, leaving the bottom exit open.
            incoming=u
            for j,(p,q) in enumerate(zip(points,points[1:])):
                outgoing=(q-p)/lengths[j]
                for sign in (-1,1):
                    left=incoming[::-1]*[1,-1]*sign
                    right=outgoing[::-1]*[1,-1]*sign*half
                    x=p-incoming*1.05+left
                    y=p+outgoing*1.05+right
                    corner=p+left+right
                    if incoming@outgoing>.8:corner=(x+y)/2
                    for z in (.54,1.09):
                        height=levels[j]+z
                        slab(x,corner,.066,height,height,.07,0x92999b)
                        slab(corner,y,.066,height,height,.07,0x92999b)
                    post(corner,u,levels[j]-.07,levels[j]+1.06)
                incoming=outgoing
            for j,(p,q) in enumerate(zip(points,points[1:])):
                h,k=levels[j:j+2]
                if lengths[j]<=2.2:continue
                direction=(q-p)/lengths[j]
                p,q=p+direction*1.05,q-direction*1.05
                if h-k<.01:
                    flight(p,q,h+.03,k+.03,paint,False)
                    continue
                count=int(np.ceil((h-k)/3.6))
                # Keep at least one metre of level pavement between flights.
                step=(np.linalg.norm(q-p)-(count-1)*1.05)/count
                assert step>0
                for r in range(count):
                    x=p+direction*r*(step+1.05)
                    y=x+direction*step
                    z=h-(h-k)*r/count
                    end=h-(h-k)*(r+1)/count
                    flight(x,y,z,end,paint,True)
                    if r+1<count:
                        flight(y,y+direction*1.05,end+.03,end+.03,paint,False)
                        post(y+.52*direction,direction,bottom-3,end-.32,.44)

    # Match the two end sections of m46_roads.crossing, then taper to the
    # existing 8 m OSM street. The eastern approach is elevated above the DEM.
    import json
    from m453_sources import cache
    floor=json.loads((cache/'corridor.json').read_text())['tracks']['TU'][1457][2]+8.74
    for previous,road in [
        ([601.7,6632.1],[(563,6633.4,floor-1.25,13.2),(544.8,6634.3,12.98,12),
                          (496.5,6636.1,12.737,8)]),
        ([760.2,6632.2],[(790.3,6638.9,floor-2.36,13.2),(838.798,6656.445,10.16,13.2),
                          (884.412,6671.734,9.38,11),(955.541,6698.762,9.8,9),(982.7,6708,9.93,8),(1012.9,6718.3,9.822,8)])]:
        n=np.array(road[0][:2])-previous
        n=n[::-1]*[1,-1]/np.linalg.norm(n)
        for (x,y,h,w),(X,Y,k,r) in zip(road,road[1:]):
            a,b=np.array([x,y]),np.array([X,Y])
            u=(b-a)/np.linalg.norm(b-a)
            v=u[::-1]*[1,-1]
            slab(a,b,w,h,k,3.4,0x1d666868,r,n)
            for sign in (-1,1):
                p,q=a+n*sign*(w/2-.18),b+v*sign*(r/2-.18)
                slab(p,q,.28,h+.22,k+.22,.3,0x989a98)
                slab(p,q,.12,h+.91,k+.91,.17,0xaeb4b7)
                for t in np.arange(0,1,2.8/np.linalg.norm(q-p)):
                    z=h+(k-h)*t
                    post(p+(q-p)*t,u,z+.2,z+.8,.09)
                slab(p-n*sign*.58,q-v*sign*.58,.12,h+.025,k+.025,.02,0xe1dfcf)
            for t in np.arange(0,.93,9/np.linalg.norm(b-a)):
                f=min(1,t+4/np.linalg.norm(b-a))
                slab(a+(b-a)*t,a+(b-a)*f,.12,h+(k-h)*t+.025,h+(k-h)*f+.025,.02,0xd7be76)
            n=v
    return vertices

if __name__=='__main__':
    from m453_extension import bridges,cache
    from m46_buildings import stage_pack
    from m46_spacing import Corridor
    from pathlib import Path
    t,y=[np.loadtxt(cache/(k+'.csv'),delimiter=',',skiprows=1) for k in ('tokaido','yokosuka')]
    old=bridges(t,y,access=False)
    new=bridges(t,y)
    assert np.array_equal(old,new[:len(old)])
    extra=new[len(old):].copy()
    v=extra.view('<f4').reshape(-1,4)
    xy=v[:,[0,2]].copy()
    Corridor().move(xy)
    v[:,[0,2]]=xy
    folder=Path('Local/M46/Access')
    folder.mkdir(exist_ok=True,parents=True)
    stage_pack(extra,folder)
