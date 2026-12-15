"""Deterministic platform extras. Units are metres above platform paving."""
import math
from random import Random


def waiting(point,emit,dst,section,groups,seed=41):
    rng=Random(seed)
    count=0
    ranks=[0]*16
    for side,t,n in groups:
        for j in range(n):
            z=t+j*.92+rng.uniform(-.09,.09)
            centre,width=section(z)
            inset=rng.uniform(1.41,1.67)
            if width/2-inset<.93:
                continue
            x=centre+side*(width/2-inset)
            scale=rng.uniform(.91,1.09)
            angle=rng.uniform(-.53,.53)
            ca,sa=math.cos(angle)*side,math.sin(angle)*side
            def xyz(a,b,h):
                return point(x+scale*(ca*b-sa*a),1.09+scale*h,z+scale*(sa*b+ca*a))
            rank=(count*7+count//16*3)%16
            ranks[rank]+=1
            base_y=xyz(0,0,0)[1]
            def paint(vertices,color):
                # Six bend weights in the upper byte, shared by both render passes.
                for v in vertices:
                    weight=max(0,min(5,round((v[1]-base_y)/scale*3.05)))
                    emit(dst,[v],color,32+rank+weight*16)
            def shape(color,*sections,sides=8):
                prev=None
                for a,b,h,w,d in sections:
                    ring=[xyz(a+w*math.cos(i*math.tau/sides),b+d*math.sin(i*math.tau/sides),h)
                          for i in range(sides)]
                    if prev:
                        for i in range(sides):
                            light=.85+.14*math.cos(i*math.tau/sides)
                            tint=sum(int(((color>>k)&255)*light)<<k for k in (0,8,16))
                            paint([prev[i-1],prev[i],ring[i],prev[i-1],ring[i],ring[i-1]],tint)
                    else:
                        base=ring
                    prev=ring
                for cap in (base,ring):
                    for i in range(1,sides-1):
                        paint([cap[0],cap[i],cap[i+1]],color)
            coat=rng.choice((0x343d50,0xede9dc,0x4b5862,0x997766,0x263048,0x879fa9,0x936462,0xbab9af))
            pants=rng.choice((0x293045,0x43434a,0x48536a,0x9b8e79))
            skin=rng.choice((0xe3b094,0xc98f74,0xf2c2a4))
            hair=rng.choice((0x231f21,0x47342b,0x342928,0x605451))
            phone=rng.random()<.46
            for s in (-1,1):
                step=s*rng.uniform(.015,.095)
                shape(0x272730,(s*.108,step+.046,.005,.064,.139),(s*.108,step+.03,.088,.058,.105),sides=5)
                shape(pants,(s*.108,step,.072,.06,.078),(s*.103,.028,.48,.08,.094),
                      (s*.089,0,.925,.103,.119),sides=6)
                raised=phone and s==1
                reach=.286 if raised else .06
                wrist=1.22 if raised else .82
                shape(coat,(s*.196,reach,wrist,.046,.047),(s*.239,.02,1.086,.066,.073),
                      (s*.184,0,1.371,.071,.093),sides=6)
                shape(skin,(s*.19,reach,wrist-.069,.039,.042),(s*.19,reach,wrist+.043,.044,.046),sides=5)
                if raised:
                    shape(0x22252c,(.177,.302,1.21,.058,.016),(.177,.278,1.349,.058,.016),sides=4)
            shape(coat,(0,0,.819,.203,.146),(0,0,1.021,.178,.124),
                  (0,.012,1.336,.224,.139),(0,.014,1.419,.124,.1),sides=9)
            tilt=.069 if phone else .017
            shape(skin,(0,.015,1.39,.067,.067),(0,tilt+.035,1.463,.068,.076),
                  (0,tilt,1.57,.101,.113),(0,tilt,1.648,.091,.095),sides=9)
            shape(hair,(0,tilt-.052,rng.choice((1.39,1.49,1.53)),.103,.064),
                  (0,tilt-.012,1.599,.114,.119),(0,tilt-.016,1.68,.096,.106),
                  (0,tilt-.016,1.713,.052,.067),sides=9)
            # Ears, fringe, collar and shoe soles at cab-view scale.
            for sign in (-1,1):
                shape(skin,(sign*.097,tilt,1.512,.016,.021),(sign*.097,tilt,1.575,.017,.022),sides=5)
                shape(hair,(sign*.091,tilt+.018,1.54,.016,.031),
                      (sign*.089,tilt+.023,1.612,.022,.054),sides=5)
                shape(0x352e2a,(sign*.04,tilt+.102,1.55,.016,.006),
                      (sign*.04,tilt+.102,1.558,.017,.006),sides=4)
            shape(skin,(0,tilt+.11,1.508,.017,.014),(0,tilt+.1,1.55,.012,.011),sides=5)
            shape(0xeeeeeb,(0,.012,1.386,.153,.105),(0,.02,1.426,.097,.088))
            if rng.random()<.52:
                for sign in (-1,1):
                    shape(0x37383c,(sign*.12,.108,1.053,.022,.021),
                          (sign*.145,.118,1.31,.024,.019),(sign*.14,0,1.414,.023,.054),sides=4)
                shape(0x353740,(0,-.17,.93,.136,.065),(0,-.186,1.26,.153,.094),
                      (0,-.14,1.36,.126,.061),sides=6)
            else:
                for d in (-.04,.13):
                    shape(0x574231,(-.267,d,.762,.015,.014),(-.206,.056,.83,.013,.014),sides=4)
                shape(0x704d3b,(-.267,.043,.5,.064,.177),(-.267,.043,.768,.062,.17),sides=6)
            count+=1
    print('WAITING',count,'ranks',ranks)
