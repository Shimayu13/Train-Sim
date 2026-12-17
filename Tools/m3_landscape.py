"""Reproducible scenic vegetation and wall mapping for the shared triangle stream."""
import math
import numpy as np

def wall_uv(tris,normals,ids,base,heights):
    # Use metres along each wall plane. Project from a common building origin
    # so adjacent triangles share the same phase and floors start at grade.
    origin=np.full((len(base),2),np.inf)
    np.minimum.at(origin,ids,tris[:,:,:2].min(axis=1))
    tangent=normals[:,[1,0]]*[1,-1]
    tangent/=np.maximum(1.e-6,np.linalg.norm(tangent,axis=1)[:,None])
    tangent*=np.where(tangent[:,0]+.37*tangent[:,1]<0,-1,1)[:,None]
    span=((tris[:,:,:2]-origin[ids,None])*tangent[:,None]).sum(axis=2)
    low=heights[ids]<10.8
    stories=np.maximum(1,np.rint(heights[ids]/np.where(low,2.93,3.22)))
    u=span/np.where(low[:,None],3.25,3.04)+((ids*7)%8)[:,None]
    v=(tris[:,:,2]-base[ids,None])*stories[:,None]/np.maximum(.1,heights[ids,None])
    # Two 12-bit coordinates, 8 x 4 bays per repeat. Never wrap within a face.
    a=np.rint(2048+u*32).clip(0,4095).astype(np.uint32)
    b=np.rint(v*64).clip(0,4095).astype(np.uint32)
    return (a|(b<<12)),np.where(low,23,24)

def verge(point,beam,emit,casters,ground,shade,boundary,right):
    rng=np.random.default_rng(235)
    rand=rng.uniform
    foliage=np.random.default_rng(362)
    def spray(x,y,z,w,h,t):
        # Ground draw list excludes transparent cards from the opaque shadow map.
        dx,dz=w*.5*math.cos(t),w*.5*math.sin(t)
        corners=[point(x+i*dx,y+j*h,z+i*dz) for i,j in ((-1,0),(1,0),(1,1),(-1,1))]
        for idx in (0,1,2,0,2,3):
            emit(ground,[corners[idx]],(0,0xff0000,0xffff00,0xff00)[idx],28)
    for z in range(80,4990,6):
        side=-1 if rng.random()<.5 else 1
        if side<0 and 320<z<2020:continue
        edge=boundary(z) if side<0 else right(z)
        x=edge+side*rand(4.7,6.4)
        h=rand(.9,2.1) if rng.random()<.47 else rand(2.5,5.8)
        col=int(rng.choice([0x526d38,0x64773a,0x435f3b,0x778044,0x536541]))
        beam(x,.21*h-.29,z,.075+.018*h,.52*h+.65,z+.13,0x624f3b)
        # Overlapping lobes with irregular skirts and fine sprays beyond the silhouette.
        for j in range(8):
            theta=2.4*j
            r=rand(.66,1.18)*min(1.13,.34*h)
            d=min(.24*h,1.02)*math.sqrt(j/7)
            a,b=x+d*math.cos(theta),z+d*math.sin(theta)
            y=h*(.86-.054*j)-.32
            top=point(a,y+.55*r,b)
            bottom=point(a,y-.55*r,b)
            ring=[]
            for i in range(7):
                t=i*math.tau/7+theta
                dx,dz=math.cos(t)*r,math.sin(t)*r
                k=rand(.37,.55)
                ring.append(point(a+k*dx,y+rand(-.33,.34)*r,b+k*dz))
            # Enclose the shadow mesh so no polygon corner crosses the leaf layer.
            for turn in range(4):
                t=theta+turn*math.pi/2
                spray(a+.58*r*math.cos(t),y-1.32*r,b+.58*r*math.sin(t),
                      2.72*r,2.86*r,t+math.pi/2)
            for i in range(7):
                emit(casters,[ring[i-1],ring[i],top],shade(col,rand(.87,1.23)),6)
                emit(casters,[ring[i],ring[i-1],bottom],shade(col,rand(.56,.85)),6)
        # Broken shrub patches beyond the fence, clear of the two station throats.
        if 2050<z<4680 and foliage.random()<.72:
            cx=edge+side*foliage.uniform(5.5,9.3)
            for _ in range(9):
                u=cx+foliage.uniform(-1,1)
                v=z+foliage.uniform(-5,5)
                size=foliage.uniform(1.1,2.65)
                t=foliage.uniform(0,math.pi)
                for turn in (t,t+math.pi/2):
                    spray(u,-.89,v,2*size,size,turn)
        for j in range(9):
            a=edge+side*rand(3.25,4.7)
            b=z+rand(-2.7,2.7)
            size=rand(.14,.62)
            for k in range(7):
                t=k*2.4
                dx,dz=math.cos(t),math.sin(t)
                w=rand(.035,.094)
                emit(ground,[point(a-w*dz,-.57,b+w*dx),point(a+w*dz,-.57,b-w*dx),
                    point(a+dx*size*.52,-.40+size*rand(.65,1.35),b+dz*size*.52)],
                    int(rng.choice([0x998956,0x7c8044,0x686d34,0xb3a370])),25)
