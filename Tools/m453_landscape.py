"""Decorate actual E4 tree crowns and rectangular residential roof polygons."""
import numpy as np


def foliage(vertices, rng):
    # Each E4 tree consists of eight trunk vertices and four eight-point rings plus a separate cap.
    assert len(vertices)%48==0
    trees=vertices.reshape(-1,48,3)
    center=trees[:,8:16].mean(axis=1)
    height=trees[:,-1,2]-trees[:,0,2]-1
    # Break up regular octagonal silhouettes. Leave trunks where they were planted.
    crown=trees[:,8:40]
    radial=crown[:,:,:2]-center[:,None,:2]
    crown[:,:,:2]-=radial*rng.uniform(.07,.39,(*radial.shape[:2],1))
    crown[:,:,2]+=height[:,None]*rng.uniform(-.065,.065,crown.shape[:2])
    trees[:,40:]=crown[:,-8:]
    count=len(trees)
    cards=[]
    for j in range(5):
        angle=rng.uniform(-.35,.35,count)+j*2*np.pi/5
        size=height*rng.uniform(.34,.58,count)
        base=center.copy()
        base[:,0]+=.18*height*np.cos(angle)
        base[:,1]+=.18*height*np.sin(angle)
        base[:,2]+=height*rng.uniform(-.05,.29,count)
        turn=angle+rng.uniform(.8,2.3,count)
        side=np.stack([np.cos(turn),np.sin(turn),np.zeros(count)],axis=1)*size[:,None]*.5
        top=base+size[:,None]*[0,0,1]
        quad=np.empty((count,4,4),'<u4')
        quad.view('<f4')[:,:,:3]=np.stack([base-side,base+side,top+side,top-side],axis=1)[:,:,[0,2,1]]
        quad[:,:,3]=[0x1c000000,0x1cff0000,0x1cffff00,0x1c00ff00]
        cards.append(quad[:,[0,1,2,0,2,3]].reshape(-1,3,4))
    return np.concatenate(cards)


def rooflines(mesh,v,rng):
    triangles=[]
    for face in mesh.polygons:
        if len(face.vertices)!=4 or face.normal.z<.98:continue
        ids=np.array(face.vertices)
        p=v[ids]
        if ids.min()<4 or not np.allclose(v[ids-4,:2],p[:,:2]):continue
        if not 2.8<p[0,2]-v[ids[0]-4,2]<10.8:continue
        edges=np.roll(p,-1,axis=0)-p
        lengths=np.linalg.norm(edges,axis=1)
        if min(lengths)<3 or max(lengths)>19 or rng.random()<.18:continue
        if abs(edges[0]@edges[1])>.18*lengths[0]*lengths[1]:continue
        if np.linalg.norm(edges[0]+edges[2])>.65:continue
        p=np.roll(p,-int(lengths[1]>lengths[0]),axis=0)
        mid=p.mean(axis=0)
        p=mid+(p-mid)*1.045
        p[:,2]+=.04
        peak=mid+[0,0,min(2.35,min(lengths)*rng.uniform(.16,.26))]
        half=(p[1]-p[0])*rng.uniform(.24,.46)
        pts=np.vstack([p,peak-half,peak+half])
        roof=np.empty((6,3,4),'<u4')
        roof.view('<f4')[:,:,:3]=pts[[[0,1,5],[0,5,4],[1,2,5],[2,3,4],[2,4,5],[3,0,4]]][:,:,[0,2,1]]
        roof[:,:,3]=(27<<24)|int(rng.choice([0x555963,0x666462,0x79584d,0x505e6c,0x45494e]))
        triangles.append(roof)
    return np.concatenate(triangles) if triangles else None


def urban_trees(ctx,land):
    """Estimated planting on open DEM sites outside building and transport envelopes."""
    from mathutils.kdtree import KDTree
    data=ctx['data']
    tracks=np.vstack(list(data['tracks'].values()))
    index=KDTree(len(tracks))
    for i,(x,y,_) in enumerate(tracks):
        index.insert((x,y,0),i)
    index.balance()
    free=np.ones(land.shape[:2],bool)
    origin=land[0,0,:2]
    pitch=land[0,1,0]-origin[0]

    def exclude(points,pad):
        p=np.asarray(points)[:,:2]
        x,y=np.maximum(0,np.floor((p.min(0)-origin-pad)/pitch).astype(int))
        u,v=np.maximum(0,np.ceil((p.max(0)-origin+pad)/pitch).astype(int))
        free[y:v+1,x:u+1]=False

    for _,_,faces in data['buildings']:
        if faces:exclude(np.vstack(faces),3)
    for segment,width in data['street']:exclude(segment,width/2+3)
    rng=np.random.default_rng(4539)
    for x,y,z in land[free & (rng.random(free.shape)<.26)]:
        distance=index.find((x,y,0))[2]
        if not 14<distance<130:continue
        h=rng.uniform(3.2,8.2)
        ctx['box'](np.array([x,y,z-1]),.12,h*.58+1,'tan')
        rings=[]
        for t,radius in ((.24,.18),(.54,.34),(.84,.24),(1,.06)):
            rings.append([(x+h*radius*np.cos(a),y+h*radius*np.sin(a),z+h*t)
                          for a in np.linspace(0,2*np.pi,8)])
        ctx['rows'](np.array(rings),rng.choice(['leaf','tree']))
        ctx['add'](rings[-1],[tuple(range(8))],'leaf')
    ctx['finish']('Estimated vegetation')
