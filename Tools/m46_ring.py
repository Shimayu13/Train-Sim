"""A2. DEM5A slope infill and Kanjo 3 details. Structural dimensions estimated."""
import math
import random
import numpy as np


def terrain(land,quad,emit,ground):
    # Preserve original boundary vertices, including shared edges with flat land.
    count=0
    def draw(a,b,c,d,color,kind):
        nonlocal count
        if kind==2 and 1620<=a[2]<=2350:
            x,y,z=np.mean((a,b,c,d),axis=0)
            offset=x-np.interp(z,land.line[:,1],land.line[:,0])
            if 43<offset<210 and y>4:
                delta=float(land.surface(x,z))-y
                if abs(delta)>.12:
                    # Bound the correction around buildings anchored to the old surface.
                    centre=(x,y+np.clip(delta,-.8,.8),z)
                    for u,v in ((a,b),(b,c),(c,d),(d,a)):
                        emit(ground,(u,v,centre),color,kind)
                    count+=1
                    return
        quad(ground,a,b,c,d,color,kind)
    land.draw(draw)
    print('A2 DEM cells',count)
    assert count>0


def understory(land,point,grove,mask):
    # Vary density by slope and position. Exclude the same mapped roads and
    # buildings as the upper canopy and avoid the lower residential strip.
    rng=random.Random(46032)
    count=0
    for t in range(1660,2340,9):
        for x in range(46,163,10):
            a,h,b=point(x+rng.uniform(-3,3),0,t+rng.uniform(-3,3))
            y=float(land.surface(a,b))
            if y-h<4 or rng.random()>.43+.21*math.sin(t*.035+x*.06):continue
            i,j=round(a+350),round(b-1450)
            if mask.crop((i-5,j-5,i+6,j+6)).getbbox():continue
            base=complex(a,b)
            r=rng.uniform(1.6,3.2)
            grove.crown(base,y+.55*r,r,1.1*r,rng.random()*math.pi,
                        rng.choice((0x485e36,0x58693c,0x607540)))
            count+=1
    print('A2 shrubs',count)


def ring_road(strip,path,w,piers):
    # Preserve bridge centreline and vehicle paths. The existing outer girder
    # bottom is -1.285 m relative to road level.
    for side in (-1,1):
        for x in (2.8,6.4,9.8):
            strip(side*x,-1.06,.17,.36,0x526977)
            strip(side*x,-1.25,.42,.06,0x465960)
        strip(side*(w/2+.03),-.50,.16,.16,0x727d80)
        strip(side*(w/2-.14),1.20,.055,.055,0x818e93)
        for j in range(0,len(path)-1,2):
            strip(side*(w/2-.14),1.10,.065,.23,0x818e93,j,j+1,post=True)
    for i in piers:
        strip(0,-1.83,8.4,.15,0x787c78,i,i+1)
        for side in (-1,1):
            strip(side*4.62,-2.65,.20,3.3,0x707777,i,i+1)
    strip(0,.30,.42,.60,0x999e9b)
    print('A2 ring',len(piers),'piers')
