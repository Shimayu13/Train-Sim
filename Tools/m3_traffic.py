"""Rigid rolling stock, road vehicles and metre-sampled paths for both renderers."""
import struct
from pathlib import Path
from functools import lru_cache
import numpy as np


@lru_cache(None)
def imported(model):
    with np.load(Path(__file__).with_name("passing_stock.npz")) as lib:
        series,role=model.split(':')
        if role=='10tail':
            rear=lib[series+':15']
            return lib[series+':10'].tobytes()+rear[rear[:,3]>>24==8].tobytes()
        body=lib[model].tobytes()
    return body

@lru_cache(None)
def furnished(series,role):
    from m3_commuter import PROFILES,mesh
    model=series+':'+role
    body=mesh(model) if series in PROFILES else imported(model)
    tris=np.frombuffer(body,'<u4').reshape(-1,3,4)
    from m3_stock_finish import open_cab_windows
    tris=open_cab_windows(tris)
    x=tris.view('<f4')[:,:,0].mean(1)
    panes=(tris[:,0,3]==0x0e324a4e)&(abs(x)>1.25)
    # M3V1 suffix consumed by RouteTraffic: seats, fittings, left and right glass.
    with np.load(Path(__file__).with_name(f'interior_{series}.npz')) as stock:
        seats=stock[role[:2]+'-0']
        details=stock[role[:2]+'-1']
    assert len(seats) and panes.any()
    # Low two blue bits flag close detail and the double-deck lighting profile.
    double=int(role[:2]) in ((8,9) if series=='235-1000' else (4,5)) and series not in ('233-1000','233-6000')
    for layer in (seats,details):
        layer[:,3]&=0xfffffffc
        if double:layer[:,3]|=2
    details[:,3]|=1
    return b''.join(a.tobytes() for a in (tris[~panes],seats,details,
                                         tris[panes&(x<0)],tris[panes&(x>0)]))

def vehicle(model):
    from m3_stock import IMPORTED
    series,_,role=model.partition(':')
    if series == '261' and role.isdecimal():
        from m3_saphir import mesh
        return mesh(role)
    from m3_commuter import PROFILES
    if series in PROFILES:
        role={'front':'01','coach':'02','motor':'03','green':'08',
              'rear':f'{len(PROFILES[series][0]):02}'}.get(role,role)
        return furnished(series,role)
    if series in IMPORTED:
        role={'front':'01','rear':'10','green':'04','coach':'02','motor':'03'}.get(role,role)
        return furnished(series,role)
    verts=[]
    def box(x,y,z,w,h,d,color,kind=0):
        corners=[(x+i*w/2,y+j*h/2,z+k*d/2) for k in (-1,1) for j in (-1,1) for i in (-1,1)]
        for face,light in [((0,1,3,2),.88),((4,6,7,5),.93),((0,2,6,4),.82),
                           ((1,5,7,3),.97),((2,3,7,6),1),((0,4,5,1),.58)]:
            shade=sum(int(((color>>k)&255)*light)<<k for k in (0,8,16))
            for a in (0,1,2,0,2,3):
                verts.append((*corners[face[a]],shade|(kind<<24)))
    def wheel(x,y,z,r,depth,color):
        a=np.arange(14)*np.pi/7
        for i in range(len(a)):
            def rim(j,side):
                return (x+side*depth,y+r*np.cos(a[j]),z+r*np.sin(a[j]),color)
            for side in (-1,1):
                verts.extend([(x+side*depth,y,z,color),rim(i,side),rim(i-1,side)])
            verts.extend([rim(i,1),rim(i,-1),rim(i-1,-1),rim(i,1),rim(i-1,-1),rim(i-1,1)])
    glass=0x243845
    if model.startswith('car'):
        paint=[0xd5dada,0x34475b,0x8a3833,0xa6aba9][int(model[-1])]
        box(0,.61,0,1.77,.73,4.28,paint)
        box(0,1.19,-.16,1.56,.55,2.56,glass)
        box(0,1.49,-.16,1.58,.09,2.57,paint)
        for side in (-1,1):
            for post in (-1.39,1.076):
                box(side*.778,1.2,post,.072,.55,.085,paint)
            box(side*.911,1.048,.83,.2,.13,.18,paint)
            box(side*.78,1.2,-.14,.055,.54,.105,paint)
            box(side*.64,.7,2.15,.36,.15,.04,0xfff3c7,9)
            box(side*.64,.7,-2.15,.34,.16,.04,0xc32919)
            for dz in (-1.35,1.35):
                wheel(side*.817,.305,dz,.305,.12,0x212224)
                wheel(side*.94,.305,dz,.168,.009,0x929696)
    else:
        freight=model.startswith('freight')
        half=9.75 if model.startswith(("231:","233-","235-")) else 9.84
        box(0,.895,0,2.7,.34,half*2,0x373b41)
        box(0,.74,0,.31,.23,20.0,0x414345)
        for end in (-1,1):
            box(0,.49,end*6.8,2.46,.51,2.99,0x36383b)
            for side in (-1,1):
                box(side*1.24,.51,end*6.8,.16,.26,2.68,0x25292d)
                for axle in (-1,1):
                    wheel(side*1.32,.46,end*6.8+axle,.165,.055,0x515457)
                box(side*1.31,.68,end*6.8,.115,.24,.69,0x171b1e)
            for dz in (-1,1):
                for side in (-1,1):
                    wheel(side*.565,.385,end*6.8+dz,.385,.066,0x212527)
        if freight:
            for i in range(5):
                c=[0x73263c,0x96354b,0x68364a,0x414f64,0x793346][(i+int(model[-1]))%5]
                z=(i-2)*3.91
                box(0,2.31,z,2.48,2.49,3.79,c)
                for side in (-1,1):
                    for dz in (-1.75,-.89,0,.89,1.75):
                        box(side*1.253,2.28,z+dz,.042,2.41,.042,0x59313c)
                    for dz in (-1.57,-.15,.15,1.57):
                        box(side*1.282,2.23,z+dz,.025,2.09,.033,0x999391)
                    for dz in (-1.79,1.79):
                        box(side*1.281,1.19,z+dz,.026,.09,.15,0xd8b851)
                    box(side*1.265,2.84,z-.97,.028,.16,.68,0xdccfbd)
        else:
            from m3_stock import body
            body(model,box,verts)
    return b''.join(struct.pack('<fffI',*v) for v in verts)


def export(file,point,lateral,down,west,yokosuka,negishi,bridges):
    paths=[]
    runs=[]
    models={}
    def add(path,model,start,speed,period,spacing=0):
        if model not in models:
            models[model]=vehicle(model)
        runs.append((path,list(models).index(model),start,speed,period,spacing))
    from m3_stock import consist,spacing
    def path_for(raw):
        arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(raw,axis=0),axis=1))]
        path=np.column_stack([np.interp(np.arange(0,arc[-1],1.),arc,p) for p in raw.T])
        assert np.max(abs(np.linalg.norm(np.diff(path,axis=0),axis=1)-1))<.002
        paths.append(path)
    for road in (down,west,yokosuka,negishi):
        path_for(np.array([point(lateral(road,t),0,t) for t in range(-35,1320 if road==negishi else 5671)]))
    def rotate(track,start,speed,cycle,variants):
        for slot,(family,n) in enumerate(variants):
            train=list(consist(family,n))
            assert len(train)==n
            for i,model in enumerate(train):
                add(track,model,start+slot*cycle,speed,cycle*len(variants),spacing(family,i))
    rotate(0,5600,-23,6400,[('233-3000',10),('231',15),('257-2000',9),('261',8),
                             ('233-3000',15),('231',10),('257-2000',14)])
    rotate(2,3220,-21,6400,[('235-1000',11),('259',6),('235-1000',15),('259',12)])
    rotate(3,1220,-15,1900,[('233-1000',10),('233-6000',8)])
    for i in range(9):
        add(1,'engine' if not i else 'freight'+str(i%3),0,17,6400,-i*20)
    for raw,sign in bridges:
        path_for(raw)
        period=len(paths[-1])+10
        for i in range(4):
            add(len(paths)-1,'car'+str((i+len(paths))%4),i*period/4,sign*11,period)
    with file.open('wb') as f:
        f.write(struct.pack('<4sIII',b'M3V1',len(paths),len(models),len(runs)))
        for path in paths:
            f.write(struct.pack('<I',len(path)))
            f.write(np.asarray(path,dtype='<f4').tobytes())
        for mesh in models.values():
            f.write(struct.pack('<I',len(mesh)//16))
            f.write(mesh)
        for run in runs:
            f.write(struct.pack('<II4f',*run))
    print('TRAFFIC',len(paths),len(runs),file.stat().st_size)


def snapshot(file,time):
    """Place the same local meshes in the Blender inspection scene."""
    chunks=[]
    with file.open('rb') as f:
        tag,npth,nmesh,nruns=struct.unpack('<4sIII',f.read(16))
        assert tag==b'M3V1'
        def size():
            return struct.unpack('<I',f.read(4))[0]
        paths=[np.fromfile(f,'<f4',size()*3).reshape(-1,3) for _ in range(npth)]
        meshes=[np.fromfile(f,'<u4',size()*4).reshape(-1,4) for _ in range(nmesh)]
        for _ in range(nruns):
            idx,m,start,speed,period,offset=struct.unpack('<II4f',f.read(24))
            d=(start+time*speed+offset)%period
            path=paths[idx]
            if d>len(path)-1:
                continue
            def sample(t):
                return np.array([np.interp(t,np.arange(len(path)),p) for p in path.T])
            h=6.8 if len(path)>1000 else 1.35
            a,b=sample(d-h),sample(d+h)
            center=sample(d) if d<h or d>len(path)-1-h else (a+b)/2
            forward=(b-a)*np.sign(speed)/np.linalg.norm(b-a)
            right=np.cross([0,1,0],forward)
            right/=np.linalg.norm(right)
            mesh=meshes[m].copy()
            xyz=mesh.view('<f4')[:,:3]
            xyz[:]=center+xyz@np.array([right,np.cross(forward,right),forward])
            chunks.append(mesh.reshape(-1,3,4))
    return np.concatenate(chunks)
