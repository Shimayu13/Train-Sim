"""JO over JT. Estimated dimensions from both cab views, not survey measurements."""
import math

BLUE=0x88b6c4
RC=0xb1b0a7
RAIL=0xa4aeb0


def frame(beam,point,quad,emit,dst,x,h,s,tracks):
    # Locate each foot outside the lower loading gauges over its full depth.
    def seat(sign):
        for i in range(160):
            u=x+sign*(2.85+i*.25)
            if min(abs(u-v) for v in tracks)>2.48:
                return u
        raise ValueError(('JO portal',s))
    left,right=seat(-1),seat(1)
    bottom=h-2.18
    beam((left+right)/2,bottom+.43,s-.58,right-left+1.10,.86,s+.58,BLUE)
    for u,side in ((left,1),(right,-1)):
        beam(u,(bottom-.42)/2,s-.58,1.10,bottom+.42,s+.58,BLUE)
        beam(u,-.19,s-.73,1.42,.5,s+.73,0x777d7a)
        beam(u,.24,s-.61,1.14,.12,s+.61,0x638995)
        # Circular inside haunch, extruded across the depth of the frame.
        r=.96
        cx=u+side*.55
        def corner(a,z):
            return point(cx+side*r*(1-math.cos(a)),bottom-r*(1-math.sin(a)),s+z)
        for i in range(8):
            a,b=i*math.pi/16,(i+1)*math.pi/16
            quad(dst,corner(a,-.58),corner(a,.58),corner(b,.58),corner(b,-.58),0x587887)
            for z in (-.58,.58):
                emit(dst,(point(cx,bottom,s+z),corner(a,z),corner(b,z)),BLUE)
    for side in (-1,1):
        beam(x+side*.98,h-1.27,s-.33,.56,.14,s+.33,0x44535b)
    print('JO frame',s,round(left,2),round(right,2))


def deck(beam,path,height,s):
    a,b=height(s),height(s+4)
    x,u=path(s),path(s+4)
    def strip(dx,y,w,d,color):
        beam(x+dx,a+y,s,w,d,s+4,color,ex=u+dx,ey=b+y)
    strip(0,-.50,4.44,.38,0xa8a9a3)
    crossing=1880<=s<2040
    for side in (-1,1):
        strip(side*1.02,-.95,.44,.54,0x64828c if crossing else 0x989c98)
        strip(side*1.02,-1.19,.60,.085,0x59737b if crossing else 0x868a85)
        strip(side*2.12,-.24,.19,.25,0x858f91)
        strip(side*1.67,-.15,.46,.10,0x8c8980)
        for y in (.24,.62,1.02):
            strip(side*2.12,y,.052,.052,RAIL)
        for i in (0,2):
            z=s+i
            beam(path(z)+side*2.12,height(z)+.45,z,.065,1.19,z+.07,0x778586)
    if crossing:
        beam(x,a-.94,s,2.04,.39,s+.14,0x66777b)
    if 2040<=s<2216:
        strip(2.11,.66,.065,1.52,0x949f9e)
        strip(2.11,1.43,.12,.07,0x626d70)
        beam(x+2.11,a+.68,s,.13,1.59,s+.11,0x697678)
    # Close the low approach down to the formation before the first bent.
    if s<1548 or s>=2376:
        for side in (-1,1):
            for j in range(4):
                t=s+j
                v,w=height(t),height(t+1)
                beam(path(t)+side*1.86,v/2-.38,t,.18,max(.18,v+.16),t+1,0x93938a,
                     ex=path(t+1)+side*1.86,ey=w-v/2-.38)
        return
    if 1880<=s<=2040 or s%12:
        return
    top=a-1.2
    if top<.92:
        beam(x,(top-.4)/2,s-.52,3.3,top+.4,s+.52,RC)
        return
    for side in (-1,1):
        p=x+side*.98
        beam(p,(top-.90)/2,s-.48,.86,top-.10,s+.48,RC)
        for sign in (-1,1):
            beam(p,top-.52,s+sign*.44,.86,.55,s+sign*1.28,0xa4a59f,ey=top-.13)
    beam(x,top-.14,s-.56,3.82,.31,s+.56,RC)
    beam(x+1.51,(top-.55)/2,s-.08,.095,top+.30,s+.08,0x68777a)
