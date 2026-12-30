"""A1. Stair footprints projected from OSM © contributors; heights estimated."""
# 153480435/433/441/440/443, 153480438/431/437/444/432.
FLIGHTS = (
    ((-64.3,-78.0),(-106.3,-95.1)),
    ((-65.6,-78.9),(-108.8,-95.9)),
    ((-66.5,-79.7),(-111.2,-96.6)),
    ((-67.0,-80.4),(-111.4,-95.5)),
    ((-67.6,-81.2),(-110.8,-96.3)),
)


# Approximate south access from cars 4/6 on JT. Shared across JR islands.
SOUTH = ((-190,-202),(-230,-218))


def rear_island(beam,section,index,rear,structure=False):
    from station_detail import end_rail
    cx,w=section(-40)
    front,back=FLIGHTS[index]
    end_rail(beam,lambda t:(cx,w),rear+.25)
    for s in range(rear,-40,4):
        if structure:
            import m46_structure
            m46_structure.deck(beam,lambda t:(cx,w),s,s+4,True)
        else: beam(cx,.20,s,w-.92,1.26,s+4,0x655f56)
        beam(cx,.96,s,w,.26,s+4,0xaca9a3)
        for side in (-1,1):
            if not structure: beam(cx+side*(w/2-.17),.26,s,.24,1.14,s+.32,0x827e75,kind=11)
            for inset,width,color in ((.12,.22,0xe6e2db),(.57,.36,0xe6ad24),(.788,.04,0xf0b32a)):
                beam(cx+side*(w/2-inset),1.11,s,width,.04,s+4,color)
            beam(cx+side*w/2,4.73,s,.14,.26,s+4,0x487a71)
            beam(cx+side*(w/2-1.35),4.59,s,.185,.115,s+4,0x747877)
            beam(cx+side*(w/2-1.35),4.522,s,.13,.03,s+3,0xfffbe1,kind=3)
        if s%8==0 and not -231<=s<=-189 and (s<back[0]-1 or s>front[0]+1):
            if structure: m46_structure.frame(structure,cx,w,s,True)
            beam(cx,4.57,s,w,.24,s+.17,0x677476)
            for dx in (-1.3,1.3):
                beam(cx+dx,2.84,s,.36,3.53,s+.36,0xe7e6db)
                beam(cx+dx,3.34,s-.03,.39,.37,s+.39,0x35856e)
    # Leave only the stair core open. Cover both platform edges continuously.
    for a,b in ((rear,-230),(-190,back[0]),(front[0],-40)):
        beam(cx,4.78,a,w+.4,.18,b,0xc1c6c1)
    for side in (-1,1):
        wing=(w+.4-2.6)/2
        beam(cx+side*(1.3+wing/2),4.78,back[0],wing,.18,front[0],0xc1c6c1)
        beam(cx+side*(1.3+wing/2),4.78,-230,wing,.18,-190,0xc1c6c1)
    for foot,end in (front,back,*SOUTH):
        for i in range(40):
            a=foot+(end-foot)*i/40
            b=a+(end-foot)/40
            h=1.1+(i+1)*.16
            beam(cx,h-.10,min(a,b),2.18,.2,max(a,b),0xb1b1a9)
            beam(cx,h+.005,min(a,b),2.15,.01,min(a,b)+.035,0xead17a)
            for side in (-1,1):
                beam(cx+side*1.1,h+.27,min(a,b),.087,1.34,max(a,b),0x979c9b)
                beam(cx+side*1.1,h+.96,min(a,b),.064,.055,max(a,b),0xc4cbcb)
    for t in (-215,-206,-93,-84):
        beam(cx,3.94,t,.8,7.1,t+.85,0x9e9d97)
