"""A4i. Detail at the Kashio crossing and the approach to Higashi-Totsuka."""
from pathlib import Path
import json
import numpy as np
from m4513_geometry import crossings
from m4520_alignment import smooth

def fixtures(t,y):
    root=Path('Local/M453')
    tracks=json.loads((root/'corridor.json').read_text())['tracks']
    faces=[]
    def bar(a,b,w,h,color):
        a,b=np.asarray(a),np.asarray(b)
        f=b-a
        f=f/np.linalg.norm(f)
        n=np.array([f[1],-f[0],0])
        n=n/np.linalg.norm(n) if np.linalg.norm(n)>1e-6 else np.array([1.,0,0])
        z=np.cross(n,f)
        ring=np.array([w*n*i+h*z*j for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]])*.5
        corners=np.vstack((ring+a,ring+b))
        faces.append((corners,color))
    up=np.array([0,0,1.])
    # Use the very same OSM segment and rail datum as m453_extension.bridges.
    roads=json.loads((root/'roads.json').read_text())
    for key,m,lo,hi,rise,width,paint in [
            ('209108619',6529,-29,26.3,7.56,2.9,0xb9c7b6),
            ('162064552',8825,-23,12.6,8.24,2.8,0xbaa893)]:
        station,center,u=min(crossings(t[:,1:3],np.array(roads[key][3]),m-70,m+170),
                             key=lambda hit:abs(hit[0]-50-m))
        assert round(station)-50==m
        floor=max(t[round(station),5],y[np.linalg.norm(y[:,1:3]-center,axis=1).argmin(),5])+rise
        for side in (-1,1):
            def at(x,z,d=0):
                return np.r_[center+u*x+side*u[::-1]*[1,-1]*(width/2+d),floor+z]
            bar(at(lo,.30,.04),at(hi,.30,.04),.08,.67,paint)
            for z in (.07,.63,1.03,1.81):
                bar(at(lo,z,.09),at(hi,z,.09),.075,.06,paint)
            for i,x in enumerate(np.arange(lo+.12,hi-.15,.28)):
                bar(at(x,.63,.085),at(x,1.82,.085),.026,.025,paint)
                if i%10==0:
                    bar(at(x,.04,.105),at(x,.65,.105),.10,.095,0x909486)
                    bar(at(x+.055,.08,.085),at(x+.055,.28+.04*(i%7),.085),.025,.04,0x936952)
    # Portal bracing over the road. Keep the existing main chords.
    floor=tracks['TU'][1457][2]+8.74
    def truss(i,side,z):
        return np.array([601.7+5.82*i,6632.1-.19*i+side*6.85,floor+z])
    for i in range(11):
        bar(truss(i,-1,4.94),truss(i,1,4.94),.24,.27,0x849e9a)
        if i<10:
            sign=(-1)**i
            bar(truss(i,sign,4.98),truss(i+1,-sign,4.98),.13,.12,0x849e9a)
        for side in (-1,1):
            for z in (0,4.58):
                bar(truss(i,side,z-.36),truss(i,side,z+.36),.68,.61,0x78938f)
    # Dark ribs and a narrow ledge along the six steel river girders.
    for key in tracks:
        r=smooth(key,np.array(tracks[key]))
        start,end=np.searchsorted(r[:1700,0],[604,651])
        for side in (-1,1):
            def edge(j,h):
                v=r[j+1,:2]-r[j,:2]
                return r[j]+np.r_[side*v[::-1]*[1,-1]*1.616/np.linalg.norm(v),h]
            for j in range(start,end-1,3):
                k=min(j+3,end-1)
                bar(edge(j,.39),edge(k,.39),.055,.064,0x687b7b)
                bar(edge(j,.27),edge(j,.73),.076,.089,0x425958)
    # Retaining wall and white railing rising along the outside of FU.
    r=smooth('FU',np.asarray(tracks['FU']))
    for start,end in [(6220,6485),(6555,6680),(8030,8540),(8540,8790)]:
        def pt(s,z):
            j=s-5350
            v=r[j+1,:2]-r[j,:2]
            height=np.interp(s,[8540,8600,8660,8710,8760,8790],[0,.6,2.35,2.8,1.65,.45])
            return r[j]+np.r_[v[::-1]*[-1,1]*3.55/np.linalg.norm(v),height+z]
        for s in range(start,end,3):
            k=min(s+3,end)
            bar(pt(s,-2.38),pt(k,-2.38),.35,4.3,0x656661 if s%5 else 0x696964)
            bar(pt(s,-.2),pt(k,-.2),.44,.115,0xabaeab)
            bar(pt(s,-.17),pt(s,.94),.075,.075,0xc7cdcd)
            for z in (.29,.9):
                bar(pt(s,z),pt(k,z),.067,.062,0xc4cdcf)
            if s>=8570:
                bar(pt(s,.47),pt(k,.47),.09,.30,0xc0ccce)
                bar(pt(s,.78),pt(k,.78),.09,.14,0xd0d6d4)
    ix=[]
    for i,j,k,l in [(0,1,2,3),(7,6,5,4)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]:
        ix.extend([[i,j,k],[i,k,l]])
    out=np.empty((len(faces),12,3,4),'<u4')
    out.view('<f4')[:,:,:,:3]=np.array([v for v,_ in faces])[:,ix][:,:,:,[0,2,1]]
    out[:,:,:,3]=np.array([c for _,c in faces],'<u4')[:,None,None]
    assert np.isfinite(out.view('<f4')[:,:,:,:3]).all()
    return out.reshape(-1,3,4)

if __name__=='__main__':
    from m46_buildings import stage_pack
    from m46_spacing import Corridor
    t,y=[np.loadtxt('Local/M453/'+name+'.csv',delimiter=',',skiprows=1) for name in ('tokaido','yokosuka')]
    a=fixtures(t,y)
    v=a.view('<f4').reshape(-1,4)
    xy=v[:,[0,2]].copy()
    Corridor().move(xy)
    v[:,[0,2]]=xy
    stage_pack(a,Path('Local/M46/Video'))
