"""Street edge markings and recessed facade shading for the Metal packs."""
import numpy as np


def quad(points, color):
    packed=np.empty((len(points),4,4),'<u4')
    packed.view('<f4')[:,:,:3]=points[:,:,[0,2,1]]
    packed[:,:,3]=color
    return packed[:,[0,1,2,0,2,3]].reshape(-1,3,4)


def margins(pairs):
    # Match the original graded road mesh. Leave a narrow pedestrian margin.
    left,right=pairs[:,0],pairs[:,1]
    across=right-left
    width=np.maximum(.01,np.linalg.norm(across,axis=1))
    unit=across/width[:,None]
    for edge,u in ((left,unit),(right,-unit)):
        start=edge+[0,0,.024]
        for offset,w,color in ((.04,.13,0x0b888582),(.63,.10,0x1dd9d7c6)):
            a=start+u*offset
            b=a+w*u
            yield a,b,color


def graded_roads(mesh,v):
    # Blender rows share vertices within one road, not between separate ways.
    faces=np.empty(len(mesh.loops),'i')
    mesh.loops.foreach_get('vertex_index',faces)
    if len(faces)!=4*len(mesh.polygons):raise ValueError('Expected road strip quads')
    ix=faces.reshape(-1,4)
    pairs=v.reshape(-1,2,3)
    i=ix.min(axis=1)//2
    for a,b,color in margins(pairs):
        yield quad(np.stack([a[i],b[i],b[i+1],a[i+1]],axis=1),color)


def shrubs(v,rng):
    # Understorey stays within the footprint of existing planted trees.
    trees=v.reshape(-1,48,3)
    base=trees[:,0].copy()
    base[:,2]+=.82
    for angle in (0,2.1,4.2):
        theta=rng.uniform(-.5,.5,len(base))+angle
        radial=np.stack([np.cos(theta),np.sin(theta),np.zeros(len(base))],1)
        p=base+radial*rng.uniform(.4,1.12,(len(base),1))
        top=p+[0,0,1]*rng.uniform(1.1,2.15,(len(base),1))
        side=radial[:,[1,0,2]]*[1,-1,0]*.97
        yield quad(np.stack([p-side,p+side,top+side,top-side],1),
                   [0x1c000000,0x1cff0000,0x1cffff00,0x1c00ff00])


def infill(land,root,t):
    """Use the exported terrain elevations between Hodogaya and the Sotetsu approach."""
    import json
    data=json.loads((root/'D/city.json').read_text())
    routes=[np.asarray(r)[:,:2] for r in data['tracks'].values()]
    routes.extend(np.loadtxt(f,delimiter=',')[:,1:3] for f in (root/'E').glob('*.csv'))
    line=t[14400:16000:5,1:3]
    origin=np.floor(line.min(axis=0)-100)
    open_lot=np.ones(tuple(np.ceil(line.max(axis=0)+100-origin).astype(int)),bool)
    def exclude(pts,d):
        start=np.maximum(0,np.floor(pts.min(0)-origin-d).astype(int))
        end=np.maximum(0,np.ceil(pts.max(0)-origin+d).astype(int)+1)
        open_lot[start[0]:end[0],start[1]:end[1]]=False
    for r in routes:
        for i in range(0,len(r),8):exclude(r[i:i+9],10)
    for segment,w in data['street']:
        exclude(np.asarray(segment)[:,:2],w/2+2)
    for _,_,faces in data['buildings']:
        if faces:exclude(np.vstack(faces)[:,:2],3)
    nearby=np.zeros_like(open_lot)
    for x,y in (line-origin).astype(int):
        nearby[x-68:x+69,y-68:y+69]=True
    grid=np.rint(land[:,:2]-origin).astype(int)
    valid=((grid>=0)&(grid<open_lot.shape)).all(axis=1)
    points=land[valid][(nearby&open_lot)[tuple(grid[valid].T)]]
    rng=np.random.default_rng(45125)
    base=points[rng.random(len(points))<.37]-[0,0,.32]
    print('Hodogaya planted sites',len(base),flush=True)
    if not len(base):return
    h=rng.uniform(1.4,5.8,(len(base),1))
    for angle in (0,np.pi/2):
        side=np.array([np.cos(angle),np.sin(angle),0])*.09
        head=base+h*[0,0,.65]
        yield quad(np.stack([base-side,base+side,head+side,head-side],1),0x514236)
    # Closed, irregular crowns with textured leaves at the silhouette.
    theta=np.arange(7)*np.pi/3
    directions=np.stack([np.cos(theta),np.sin(theta),np.zeros(7)],1)
    for level,width,color in ((.34,.06,0),(.54,.31,0x06374b27),(.86,.27,0x06485b32),(1,.01,0x06657b3b)):
        radius=rng.uniform(.8,1.12,(len(base),7,1))*width
        radius[:,-1]=radius[:,0]
        ring=base[:,None]+h[:,None]*(directions*radius+[0,0,level])
        if color:
            yield quad(np.stack([last[:,:-1],last[:,1:],ring[:,1:],ring[:,:-1]],2).reshape(-1,4,3),color)
        last=ring
    for direction in directions[:3]:
        side=direction*h*.34
        foot=base+h*[0,0,.29]
        top=base+h*[0,0,1.06]
        yield quad(np.stack([foot-side,foot+side,top+side,top-side],1),
                   [0x1c000000,0x1cff0000,0x1cffff00,0x1c00ff00])
