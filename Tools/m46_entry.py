"""Totsuka south approach. OSM 266066957, 189344165/166/167. Dimensions estimated."""
from random import Random


def overpass(way,strip,path,w,piers):
    road=way==266066957
    for side in (-1,1):
        for dx in ((1.25,3.9) if road else (.93,)):
            strip(side*dx,-1.04,.16,.32,0x617482)
            strip(side*dx,-1.21,.37,.055,0x465864)
        strip(side*(w/2+.04),-.48,.15,.15,0x7d878b)
        a=0 if road or side>0 else 2
        b=len(path)-1-(2 if not road and side>0 else 0)
        for y in (1.18,1.44):
            strip(side*(w/2-.14),y,.055,.055,0x849494,a,b)
        for i in range(a,b,2 if road else 1):
            strip(side*(w/2-.14),1.22,.075,.49,0x78878b,i,i+1,post=True)
    for i in piers:
        strip(0,-1.8,w*.69,.16,0x717877,i,i+1)
    if road:
        strip(-w*.39,.08,1.13,.14,0x9e9b91)
        strip(-w*.33,.10,.15,.20,0xc5c1b7)


def stairs(beam):
    # Descend south on the west side, north on the east side. Landings
    # interrupt the 48 risers twice. Keep outside the two trackside walls.
    for x,z,sign in ((-18.52,4452,-1),(14.44,4451,1)):
        start=z+sign*1.45
        for j in range(48):
            stop=start+sign*(1.4 if j in (15,31) else .29)
            a,b=sorted((start,stop))
            h=8-(j+1)*.176
            beam(x,h-.13,a,2.48,.26,b,0x9c9d97)
            for side in (-1,1):
                u=x+side*1.18
                beam(u,h-.26,a,.13,.4,b,0x627785)
                beam(u,h+1.08,start,.07,.065,stop,0x7a888d,ey=h+.904)
                if j%3==0 or j in (15,31,47):
                    beam(u,h+.51,a,.066,1.12,a+.06,0x7f8b91)
            if j in (15,31):
                beam(x,(h-.8)/2,a+.38,1.1,h+.28,a+.98,0x98978d)
            start=stop


def verge(beam,lateral,outer,poles):
    # Covered drainage and fence buttresses inside the eastern boundary.
    rng=Random(3790)
    for a,b in ((2912,3712),(3872,4416),(4488,4568),(4592,4872),(4904,5016)):
        for t in range(a,b,4):
            x,u=lateral(outer(t),t),lateral(outer(t),t+4)
            beam(x+2.19,-.20,t,.39,.22,t+4,0x797873,ex=u+2.19)
            beam(x+2.19,-.074,t,.44,.04,t+3.98,0xaaa89d,ex=u+2.19)
            if min(abs(t-p) for p in poles)<2 or abs(t-4640)<8:continue
            beam(x+2.99,.29,t,.22,1.46,t+.18,0x848683)
            if rng.random()<.22:
                for j in range(6):
                    beam(x+2.19,-.048,t+.05*j,.34,.012,t+.05*j+.028,0x454844)
            if t%24==0:
                beam(x+2.94,.68,t+.04,.075,.25,t+.15,0xeee9d8)


def river(beam,lateral,road,z):
    for t in range(-24,24,4):
        a=z+t
        x,u=lateral(road,a),lateral(road,a+4)
        for sign in (-1,1):
            for dx,y,w,h,col in ((1.88,.48,.22,.085,0x8ab0bd),
                                 (1.88,-.91,.24,.11,0x3e667f),
                                 (1.38,-1.48,.33,.12,0x4d5e64)):
                beam(x+dx*sign,y,a,w,h,a+4,col,ex=u+dx*sign)
            beam(x+sign*1.758,-.22,a,.09,1.34,a+.105,0x46728c)
    for t in (z-20,z+20):
        beam(lateral(road,t),-1.55,t-.2,3.92,.32,t+1.2,0x888b86)
