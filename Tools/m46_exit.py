"""Ofuna north throat. OSM 295938188, GSI bank edges. Heights estimated."""
import numpy as np


def crossing(beam):
    # Steel fascia and cross girders below the slab (soffit 8.41).
    for z in (231.85,237.01):
        for y,h in ((8.49,.13),(9.46,.12),(8.98,.85)):
            beam(7,y,z,78,h,z+(.14 if h<.2 else .08),0x738d92)
        for x in range(-31,46,4):
            beam(x,8.98,z-.04,.095,.88,z+.17,0x5b737c)
        for y in (9.82,10.13,10.45):
            beam(7,y,z+.12 if z<235 else z-.1,78,.04,z+.17 if z<235 else z-.05,0x748688)
    for x in range(-31,46,4):
        beam(x,8.30,232,.21,.22,237,0x677b83)
    for x in (-31,45):
        beam(x,8.05,232.25,1.68,.5,236.75,0x918f89)
        for side in (-1,1):
            for i in range(30):
                z=216.5-2*i
                u=x+side*1.92
                y=5.98-i*.2
                beam(u,y+.74,z,.075,1.1,z-.09,0x79898c)
                for h in (.73,1.28):
                    beam(u,y+h,z,.075,.07,z-2,0x94a5a7,ey=y+h-.2)
    # Drain pipes on the outer face, outside the track fan.
    for x in (-31.7,45.7):
        beam(x,3.92,234,.15,8.2,234.15,0x697675)


def banks(land,line,quad,dst):
    # Match the very same vertices used by Land.draw, in world coordinates.
    def bar(a,b,w,h,c):
        u=np.array([w/2,0,0])
        v=np.array([0,0,h/2] if a[2]==b[2] else [0,h/2,0])
        corners=(u+v,u-v,-u-v,-u+v)
        for i,d in enumerate(corners):
            e=corners[i-1]
            quad(dst,a+d,b+d,b+e,a+e,c)
    for edge,sign in ((land.left,-1),(land.right,1)):
        prev=None
        for n,x in zip(land.n,edge):
            if not line[50,1]<=n<=line[450,1]: continue
            y=np.interp(n,line[:,1],land.height)-.55
            p=np.array([x+sign*5.18,y,n])
            if prev is not None:
                for level,w,h,col in ((.08,.32,.16,0x99998f),(.61,.046,.05,0x687272),(1.17,.065,.07,0x737e7c)):
                    dy=[0,level,0]
                    bar(prev+dy,p+dy,w,h,col)
                for j in range(4):
                    a=prev+(p-prev)*j/4
                    bar(a+[0,.12,0],a+[0,1.18,0],.065,.065,0x676f6d)
            prev=p
