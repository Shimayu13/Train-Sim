"""Reusable scenery in local track metres. All devices are visual only."""
from random import Random


def service_strip(beam,point,emit,ground,edge,start,end,skip):
    rng=Random(817)
    for s in range(start,end,4):
        x,u=edge(s),edge(s+4)
        def strip(dx,y,w,h,c):
            beam(x+dx,y,s,w,h,s+4,c,ex=u+dx)
        # Concrete channel with separate lids and two conduits.
        strip(-1.96,-.225,.36,.19,0x857f76)
        strip(-1.96,-.103,.4,.055,0xbab8ad)
        for dx in (-1.78,-1.72):
            strip(dx,-.101,.048,.052,0x454647)
        strip(-2.58,-.235,.78,.18,0x999589)
        beam(x-1.96,-.074,s,.39,.006,s+.03,0x514e48)
        beam(x-3.1,.48,s,.074,1.7,s+.08,0x606e70)
        for y in (.23,.65,1.28):
            strip(-3.1,y,.044,.048,0x859191)
        if any(s-3<=z<s+6 for z in skip):
            continue
        if rng.random()<.46:
            for _ in range(12):
                t=s+rng.uniform(0,3.8)
                a=edge(t)-rng.uniform(1.30,1.63)
                for sign in (-1,1):
                    emit(ground,[point(a-.025,-.16,t),point(a+.025,-.16,t+.045),
                         point(a+sign*.11,rng.uniform(-.04,.19),t+.12)],
                         rng.choice((0x76853f,0x576737,0x958951)),6)


def transponder(along,road,t):
    along(road,-.113,t-.1,.51,.09,t+.82,0x464340)
    along(road,-.049,t,.34,.064,t+.72,0xac7434)
    along(road,-.013,t+.025,.31,.018,t+.695,0xedb353)
    for side in (-.2,.2):
        for z in (t+.06,t+.59):
            along(road,-.053,z,.076,.049,z+.064,0x98988e,side)


def machine(beam,x,s,side):
    for dz in (0,.64):
        beam(x,-.116,s+dz,.77,.1,s+dz+.14,0x484847)
    beam(x,.012,s,.56,.31,s+.78,0x505956)
    beam(x,.18,s,.59,.04,s+.78,0xada99a)
    for dx in (-.245,.245):
        for dz in (.05,.68):
            beam(x+dx,.211,s+dz,.034,.025,s+dz+.032,0x535859)
    for dz in (.23,.49):
        beam(x+side*.85,-.092,s+dz,1.7,.05,s+dz+.045,0x48403b)
    beam(x,-.08,s+.78,.052,.052,s+1.55,0x383c39)
    beam(x,-.02,s+1.46,.39,.28,s+1.92,0x757a75)
    beam(x,.14,s+1.42,.43,.05,s+1.96,0xb0aba1)
    beam(x,.17,s+1.52,.12,.015,s+1.58,0xe5bd51)


def platform(beam,section,start,end,numbers,obstacles):
    # Follow both edges separately on tapering islands.
    for t in range(start,end,2):
        x,w=section(t)
        u,v=section(min(t+2,end))
        for side in (-1,1):
            for inset,height,width,color in ((.32,1.107,.05,0xb14832),(.86,1.101,.055,0xf1efe3)):
                beam(x+side*(w*.5-inset),height,t,width,.018,min(t+2,end),color,
                     ex=u+side*(v*.5-inset))
            beam(x+side*(w*.5-.44),1.135,t,.84,.007,t+.023,0x625f56)
            beam(x+side*(w*.5-.03),.78,t,.055,.12,min(t+2,end),0x575958,
                 ex=u+side*(v*.5-.03))
        if t<start+6 or t>end-16 or any(a<=t<=b for a,b in obstacles):
            continue
        if (t-start)%24==4:
            # Triplet of moulded seats between roof supports.
            beam(x,1.46,t-.85,.15,.09,t+.85,0x525b61)
            for dz in (-.6,.6):
                beam(x,1.29,t+dz,.24,.38,t+dz+.09,0x6b7476)
            for j in (-1,0,1):
                z=t+.54*j
                beam(x,1.56,z-.24,.49,.1,z+.24,0x347887)
                beam(x+.21,1.84,z-.24,.075,.52,z+.24,0x40899a)
        if (t-start)%24==8:
            for side,n in zip((-1,1),numbers):
                a=x+side*(w/2-1.04)
                beam(a,4.16,t,.04,.83,t+.05,0x5d6367)
                beam(a,3.79,t-.08,.59,.61,t+.05,0x202835)
                beam(a,3.54,t-.09,.59,.065,t-.08,0x4c9964)
                if start>0 and n<=4:
                    from station_detail import typefaces
                    width,height,runs=typefaces[str(n)]
                    for l,r,j in runs:
                        scale=.375/height
                        beam(a+(l+r-width)*scale/2,3.82+(height/2-j)*scale,t-.102,
                             (r-l)*scale,scale,t-.08,0xf5f5ed,kind=9)
                    continue
                for i,c in enumerate(str(n)):
                    for k in ('012345','12','01643','01623','5612','05623','056234','012','0123456','012356')[int(c)]:
                        dx,dy=((0,2),(1,1),(1,-1),(0,-2),(-1,-1),(-1,1),(0,0))[int(k)]
                        beam(a+(i-(len(str(n))-1)/2)*.24+dx*.078,3.82+dy*.085,t-.102,
                             .031 if dx else .18,.18 if dx else .031,t-.08,0xfaf6e7,kind=3)
        if (t-start)%32==12:
            beam(x,1.96,t,.54,1.72,t+.42,0xeeeae1)
            beam(x,2.22,t-.045,.43,.42,t,0x343e47)
            beam(x,2.27,t-.06,.33,.07,t-.045,0xd79b49)
            beam(x,1.71,t-.04,.38,.15,t,0x677377)
