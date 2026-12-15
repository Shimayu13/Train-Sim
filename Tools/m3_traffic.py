"""Rigid rolling stock, road vehicles and metre-sampled paths for both renderers."""
import struct
import numpy as np


def vehicle(model):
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
        half=9.84
        box(0,.895,0,2.7,.34,half*2,0x373b41)
        box(0,.74,0,.31,.23,20.25,0x414345)
        for end in (-1,1):
            box(0,.49,end*6.8,2.46,.51,2.99,0x36383b)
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
                    box(side*1.265,2.84,z-.97,.028,.16,.68,0xdccfbd)
        else:
            cab=model in ('front','engine')
            engine=model=='engine'
            body=0x32548a if engine else 0xc0c5c6
            box(0,2.435,0,2.86,2.79,19.66,body)
            box(0,3.89,0,2.59,.17,19.55,0x919697)
            box(0,4.059,0,1.88,.22,5.56,0x777f82)
            box(0,.65,0,2.1,.57,8.38,0x56595d)
            for side in (-1,1):
                x=1.437*side
                if engine:
                    for j in range(-9,10):
                        box(x,2.71,j*.75,.042,1.07,.55,0x283a51)
                    box(x,1.84,0,.043,.18,19.6,0xd6dddf)
                else:
                    for dz in (-7.1,-2.4,2.4,7.1):
                        box(x,2.26,dz,.04,2.19,1.44,0x929a9d)
                        for shift in (-.33,.33):
                            box(x*1.018,2.72,dz+shift,.027,.86,.48,glass)
                    for dz in (-4.75,0,4.75):
                        box(x,2.74,dz,.044,1.02,2.98,glass)
                        box(x*1.019,2.74,dz,.02,1.02,.058,0xbcc1bb)
                    for h,c in [(1.98,0xe98a32),(1.83,0x419353),(3.57,0x479957)]:
                        box(x*1.021,h,0,.037,.135,19.65,c)
            if cab or model=='rear':
                direction=-1 if model=='rear' else 1
                box(0,2.94,direction*9.851,2.69,1.56,.09,glass)
                box(0,3.39,direction*9.907,1.44,.275,.027,0x0d161e)
                box(0,3.39,direction*9.929,.58,.058,.015,0xffb258,9)
                box(0,2.71,direction*9.91,.055,1.05,.025,0x10181e)
                box(0,2.21,direction*9.917,2.6,.094,.025,0x152331)
                box(0,1.22,direction*9.85,2.78,.125,.067,0x414950)
                for side in (-1,1):
                    box(side*.63,2.32,direction*9.925,.55,.027,.028,0x101317)
                    box(side*1.356,2.95,direction*9.85,.059,1.55,.14,0x252d31)
                    box(side*.955,.86,direction*9.94,.43,.07,.046,0x484e52)
                box(0,1.88,direction*9.854,2.86,.33,.084,0xf2e8cb if engine else 0xda7826)
                if not engine:
                    box(0,1.665,direction*9.854,2.86,.125,.084,0x358447)
                for side in (-1,1):
                    box(side*1.07,3.45,direction*9.91,.38,.16,.058,0xfff5db if cab else 0xdf3019,8)
                    box(side*.91,.87,direction*9.76,.83,.6,.32,0x74787a)
    return b''.join(struct.pack('<fffI',*v) for v in verts)


def export(file,point,lateral,down,west,bridges):
    paths=[]
    runs=[]
    models={}
    def add(path,model,start,speed,period,spacing=0):
        if model not in models:
            models[model]=vehicle(model)
        runs.append((path,list(models).index(model),start,speed,period,spacing))
    for road in (down,west):
        raw=np.array([point(lateral(road,t),0,t) for t in range(-35,5671)])
        arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(raw,axis=0),axis=1))]
        path=np.column_stack([np.interp(np.arange(0,arc[-1],1.),arc,p) for p in raw.T])
        assert np.max(abs(np.linalg.norm(np.diff(path,axis=0),axis=1)-1))<.001
        paths.append(path)
    for i in range(10):
        add(0,'front' if not i else 'rear' if i==9 else 'coach',5600,-23,6400,i*20)
    for i in range(9):
        add(1,'engine' if not i else 'freight'+str(i%3),0,17,6400,-i*20)
    for z,width,h in bridges:
        if width<10:
            continue
        for sign in (-1,1):
            t=z+width/2+sign*width*.23
            paths.append([point(x,h+.68,t) for x in range(-64,57)])
            for i in range(4):
                add(len(paths)-1,'car'+str((i+len(paths))%4),i*33,sign*11,132)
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
