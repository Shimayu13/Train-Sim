"""Additional Metal geometry and metre-sampled down roads."""
import json,struct
import numpy as np
from m453_sources import arc,interp,cache

def down_roads(out):
    with (out/'DownRoads.bin').open('wb') as f:
        for key in ('TD','YD'):
            path=None
            for folder in ('','C','D'):
                r=np.loadtxt(cache/folder/(key+'.csv'),delimiter=',')[:,1:]
                from m4520_alignment import smooth
                r=smooth(key,r)
                if not folder and key=='YD':
                    from m46_a4 import transition
                    r=transition(r)
                if path is None:
                    path=r
                    continue
                from route_sections import splice
                path=splice(path,r)
            d=arc(path)
            q=interp(np.arange(0,d[-1]),d,path)
            f.write(struct.pack('<I',len(q)))
            q[:,[0,2,1]].astype('<f4').tofile(f)

def bridges(t,y,refine=True,local_spans=True,access=True):
    vertices=[]
    landings={}
    def beam(a,b,width,base,height,color):
        u=b-a
        length=np.linalg.norm(u)
        if length<.01:return
        v=u[[1,0]]*[1,-1]*width/(2*length)
        p=[(x,z,n,color) for z in (base,base+height) for x,n in (a-v,b-v,b+v,a+v)]
        for i,j,k,l in [(0,1,2,3),(7,6,5,4)]+[(h,(h+1)%4,(h+1)%4+4,h+4) for h in range(4)]:
            vertices.extend(p[h] for h in (i,j,k,i,k,l))
    from m4513_geometry import crossings
    seen=[]
    roads=json.loads((cache/'roads.json').read_text()).values()
    for m,kind,over,points in sorted(roads,key=lambda r:r[1] in ('footway','pedestrian')):
        if not over or over=='no':continue
        hits=list(crossings(t[:,1:3],np.asarray(points),m-70,m+170))
        if not hits:continue
        station,center,u=min(hits,key=lambda hit:abs(hit[0]-50-m))
        m=station-50
        if 10205<m<10425 or m<5350 or m>17541:continue
        walk=kind in ('footway','pedestrian')
        width=3 if walk else 9
        ref=t[round(station)]
        v=u[[1,0]]*[1,-1]
        if abs(v@ref[3:5])<.32:continue
        # Mapped sidewalks often share a deck with a road carriageway.
        if any(abs((center-c)@v)<(w+width)/2+.8 and abs(u@axis)>.96 and abs(m-at)<24
               for at,c,w,axis in seen):continue
        seen.append((m,center,width,u))
        print('Road crossing',kind,round(m,1),flush=True)
        j=np.linalg.norm(y[:,1:3]-center,axis=1).argmin()
        base=max(ref[5],y[j,5])+9.6
        if 5350<m<5800:
            down=np.loadtxt(cache/'YD.csv',delimiter=',')[:,1:]
            nearby=down[np.abs((down[:,:2]-center)@v)<width/2+4,2]
            base=max(ref[5],y[j,5],nearby.max(initial=-100))+7.95
        # The Yokosuka route enters a separate valley near Higashi-Totsuka.
        # Do not stretch one artificial viaduct between the two corridors.
        gap=np.linalg.norm(y[j,1:3]-center)
        extent=max(35,min(60,gap+18) if gap<48 else 35)
        if gap>=48:base=ref[5]+9.6
        a,b=center-u*extent,center+u*extent
        paint=0x626971
        if refine and walk and 5680<m<5730:paint=0x709b52
        if refine and walk and 6500<m<6550:paint=0xc4c6bc
        if refine and 7130<m<7160:paint=0x7798af
        if local_spans and walk and 5350<m<9000:
            # Along-way distances from the TU intersection to each landing.
            # OSM 525291166, 255359227, 209108619, 165604301, 162064552.
            spans={5375:(-25,24,8.02,4.8),5704:(-18.9,9.5,7.28,2.65),
                   6529:(-29,26.3,7.56,2.9),7969:(-11.9,22,7.45,2.8),
                   8825:(-23,12.6,8.24,2.8)}
            if round(m) in spans:
                lo,hi,h,width=spans[round(m)]
                base=max(ref[5],y[j,5])+h
                a,b=center+lo*u,center+hi*u
                landings[round(m)]=(a,b,u,base+.63,paint)
                beam(a,b,width,base,.63,paint)
                for side in (-1,1):
                    lip=v*side*(width/2-.05)
                    beam(a+lip,b+lip,.16,base-.04,.13,paint)
                    beam(a+lip,b+lip,.12,base+.56,.28,paint)
                    beam(a+lip,b+lip,.075,base+1.84,.08,0x90999c)
                    beam(a+lip,b+lip,.045,base+1.31,.045,0x90999c)
                    for x in np.linspace(lo,hi,int((hi-lo)/1.4)+1):
                        q=center+x*u+lip
                        beam(q,q+u*.064,.07,base+.63,1.23,0x90999c)
                for foot in (a,b):
                    beam(foot-u*.51,foot+u*.51,width*.62,ref[5]-2,base-ref[5]+2,0x999895)
                    beam(foot-u*.72,foot+u*.72,width,base-.38,.38,0xbab5a8)
                continue
        beam(a,b,width,base,1,paint)
        if paint!=0x626971:
            for side in (-1,1):
                lip=v*side*width/2
                beam(a+lip,b+lip,.19,base,.11,paint)
                for r in np.arange(-extent,extent,3):
                    p=center+u*r+lip
                    beam(p,p+u*.1,.16,base,.96,paint)
        for side in (-1,1):
            offset=v*side*(width/2-.1)
            beam(a+offset,b+offset,.2,base,1.6,0xaab0af)
            beam(a+offset,b+offset,.09,base+2,.09,0x90999c)
            for r in np.arange(-extent,extent,2.5):
                c=center+u*r+offset
                beam(c,c+u*.09,.09,base+1.6,.4,0x90999c)
            c=center+side*u*(extent-2)
            beam(c-u,c+u,width*.65,ref[5]-4,base-ref[5]+4,0x999895)
    if local_spans and access:
        from m46_access import approaches
        vertices.extend(approaches(landings))
    return np.frombuffer(b''.join(struct.pack('<fffI',*p) for p in vertices),'<u4').reshape(-1,3,4)
