"""A3. Approximate 15-car door landmarks, measured from Ofuna in metres."""
UP_WELLS=((5202,5216,1),(5250,5264,-1))
LIFTS={5:5221,6:5206}


def opening(island,s):
    return 5172<=s<5190 or LIFTS[island]-.5<=s<LIFTS[island]+3


def fitout(beam,section,index,wells):
    # Metal skirting, glazing bars and door jambs. Both lifts share the
    # upper landing on platform 1/2. The second door faces Yokohama.
    t=LIFTS[index]
    x=section(t)[0]
    for side in (-1,1):
        beam(x+side*1.15,4.21,t,.065,6.22,t+2.4,0x526269)
        beam(x+side*.84,2.27,t-.09,.11,2.33,t,0x6c787b)
        for y in (1.24,3.42,4.75,6.12):
            beam(x+side*1.19,y,t,.035,.074,t+2.4,0xbcc7c7)
    if index==5:
        beam(x,2.46,t+2.4,2.28,2.74,t+4.8,0x77868a)
        for side in (-1,1):
            beam(x+side*.394,2.21,t+4.8,.765,2.21,t+4.86,0xc4ccca)
        beam(x,3.55,t+4.8,.63,.19,t+4.88,0x313e40)
    # Edge of the moving stair, with a separate balustrade and belt.
    # Reserve part of the existing stepped run rather than widening the core.
    for a,b,y,end in ((5172,5190,1.1,7.5),(*wells[0][:2],1.09,-4.51)):
        for t in range(a,b):
            h=y+(end-y)*(t-a)/(b-a)
            k=h+(end-y)/(b-a)
            u=section(t)[0]+.16 if a==5172 else section((a+b)/2)[0]
            v=section(t+1)[0]+.16 if a==5172 else u
            for dx in (.27,1.17):
                beam(u+dx,h+.53,t,.072,.98,t+1,0x687e83,ex=v+dx,ey=k+.53)
                beam(u+dx,h+1.05,t,.105,.075,t+1,0x292f31,ex=v+dx,ey=k+1.05)
    for a,b,d in wells:
        u=section((a+b)/2)[0]
        foot=a if d>0 else b
        for side in (-1,1):
            beam(u+side*1.3,1.64,foot-.065,.15,1.12,foot+.065,0xc4c4b8)
            beam(u+side*1.3,1.98,foot-.073,.16,.13,foot+.073,0xe3ac3b)
            for t in range(a+1,b,2):
                beam(u+side*1.37,1.65,t,.045,1.04,t+.054,0x697375)
        for t in (foot-d*.45,foot-d*.77):
            beam(u,1.105,t,2.55,.026,t+.265,0xe5ad2a)
    # Bridge stair enclosure above the folded canopy.
    for side in (-1,1):
        beam(section(5182)[0]+side*1.35,6.37,5182,.10,2.47,5190,0x829299,
             ex=section(5190)[0]+side*1.35)
    beam(section(5182)[0],7.66,5182,2.84,.13,5190,0xb7beba,ex=section(5190)[0])


def fascia(beam,section,t):
    x,w=section(t)
    for side in (-1,1):
        beam(x+side*w*.25,5.04+.115*w*.25,t,w*.5,.19,t+.09,0xa5aba7)
        for dx in (.3,.72):
            beam(x+side*(w/2-dx),.54,t,.21,.63,t+.16,0x777a76)
    beam(x,.87,t,w-.24,.12,t+.15,0x7c807d)


def ballast_join(source,existing,route):
    """Clip only missing final ballast faces to the extension start plane."""
    import numpy as np
    x,z,e,n=np.frombuffer(route,'<f4').reshape(2,-1,4)[0,5400]
    faces=source.view('<f4').reshape(-1,3,4)
    faces=faces[faces[:,0,3].view('<u4')>>24==10]
    t=(faces[:,:,0]-x)*e+(faces[:,:,2]-z)*n
    for face,d in zip(faces,t):
        if d.min()>=0 or d.max()<=0 or existing[face.tobytes()]:
            continue
        if not (-2.3<d.min()<-1.7 and 1.7<d.max()<2.3):
            continue
        polygon=[]
        for i,b in enumerate(face):
            a=face[i-1]
            if (d[i-1]<0)!=(d[i]<0):
                p=a.copy()
                p[:3]+=(b[:3]-a[:3])*d[i-1]/(d[i-1]-d[i])
                polygon.append(p)
            if d[i]<0:
                polygon.append(b)
        for j in range(1,len(polygon)-1):
            yield np.stack((polygon[0],polygon[j],polygon[j+1])).tobytes()


def fit_extension(groups,island,route):
    """Fit restored outer platform face to the extended down road after 5350."""
    import numpy as np
    from m3_alignment import alignment,roads
    line=np.frombuffer(route,'<f4').reshape(2,-1,4)[0]
    offsets=alignment(line[:,:2])[0][roads[7]]
    for i in (53,54):
        ids=[j for j,f in enumerate(groups[i]) if f in island]
        if not ids:continue
        faces=np.frombuffer(b''.join(groups[i][j] for j in ids),'<f4').copy().reshape(-1,3,4)
        vertices=faces.reshape(-1,4)
        # Project to the curved main line, not a constant world X plane.
        k=np.full(len(vertices),5400)
        for _ in range(3):
            x,z,e,n=line[k].T
            ds=(vertices[:,0]-x)*e+(vertices[:,2]-z)*n
            k=np.clip(k+np.rint(ds).astype(int),5050,5420)
        x,z,e,n=line[k].T
        dx=(vertices[:,0]-x)*n-(vertices[:,2]-z)*e
        ds=(vertices[:,0]-x)*e+(vertices[:,2]-z)*n
        s=k+ds
        original=np.interp(s,np.arange(len(offsets)),offsets)
        shift=np.where(s>5400,offsets[5400]-original,0)
        shift*=np.clip((dx-6.05)/(original-7.7),0,1)
        vertices[:,0]+=shift*n
        vertices[:,2]-=shift*e
        for j,face in zip(ids,faces):
            groups[i][j]=face.tobytes()
