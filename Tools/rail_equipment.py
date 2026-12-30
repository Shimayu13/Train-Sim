"""Static scenery. Local coordinates in metres, facing increasing chainage."""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Signal:
    line: str
    track: str
    metre: int
    side: int
    head: str
    source_second: int
    aspect: str = 'clear'
    name: str = ''
    lower_destination: str = ''
    plate: str = ''
    slot: int = -1
    anchor: float | None = None
    alternatives: tuple = ()
    centre: float = 4.38


def build(beam,point,emit,casters,lateral,elevation,poles,active,tracks,signals,
          kilometre_posts=(),stop=None,ofuna_exit=False,ring=False,entry=False):
    def disk(x,y,s,r,color,kind=0):
        pts=[point(x+r*math.cos(i*math.pi/8),y+r*math.sin(i*math.pi/8),s) for i in range(16)]
        for i in range(16):
            emit(casters,[point(x,y,s),pts[i-1],pts[i]],color,kind)

    def lens(x,y,z,r,color,on,mask=0):
        dynamic=0xfa0000 | (signal.slot<<8) | mask if mask and signal.slot>=0 else 0
        # Recessed gasket and convex glass, with a brighter centre on lit heads.
        def ring(radius,depth):
            return [point(x+radius*r*math.cos(i*math.pi/10),
                          y+radius*r*math.sin(i*math.pi/10),z-depth*r) for i in range(20)]
        a=ring(1.25,0)
        for size,depth,col,tag in [(1.15,.12,0x606568,19),(1,.10,0x0c1114,0),
                                    (.74,.2,color if on else 0x233038,8 if on else 22)]:
            if dynamic and tag in (8,22):col,tag=dynamic,22
            b=ring(size,depth)
            for i in range(20):
                emit(casters,[a[i-1],a[i],b[i],a[i-1],b[i],b[i-1]],col,tag)
            a=b
        core={0x27ffab:0x46ffad,0xff3524:0xff5140,0xffbb28:0xffdc58}.get(color,color)
        if dynamic:core,on=dynamic,True
        for i in range(20):
            emit(casters,[a[i-1],a[i],point(x,y,z-.24*r)],core if on else 0x111b22,8 if on and not dynamic else 22)

        if dynamic:
            disk(x,y,z-.26*r,2.25*r,0xfc0000 | (dynamic&65535),22)
        elif on and signal.anchor is not None and signal.head=='relay':
            disk(x,y,z-.26*r,2.25*r,0xfc1f20,22)

    def housing(x,y,s,r):
        # Closed rear face and rolled edge around the backboard.
        disk(x,y,s-.13,r,0x353d40)
        def edge(i,z):
            a=i*math.pi/8
            return point(x+r*math.cos(a),y+r*math.sin(a),s+z)
        for i in range(16):
            a,b=edge(i,-.27),edge(i+1,-.27)
            c,d=edge(i+1,-.13),edge(i,-.13)
            emit(casters,[a,b,c,a,c,d],0x363e40)

    def head(x,s,model,aspect,centre=4.38):
        span={'relay':.23,'three':.41,'four':.615,'five':.82}[model]
        for y in (centre-span,centre+span):
            beam(x,y,s-.145,.12,.11,s+.11,0x555e62)
            beam(x,y,s-.095,.25,.085,s+.095,0x919999)
            for dx in (-.096,.096):
                beam(x+dx,y,s-.108,.032,.033,s+.11,0x484e52)

        if model == 'relay':
            axis={'clear':(0,1),'caution':(.707,.707),'stop':(1,0)}[aspect]
            housing(x,centre,s,.44)
            disk(x,centre,s-.272,.44,0x15191b)
            for dx,dy in [(0,0),(0,1),(.707,.707),(1,0)]:
                on=(dx,dy)==axis or dx==dy==0
                for sign in ((1,-1) if dx or dy else (1,)):
                    lens(x+sign*.29*dx,centre+sign*.29*dy,s-.29,.069,0xfffcea,on,32 | (31 if not (dx or dy) else 1 if not dx else 26 if dy else 4))
            return
        count={'three':3,'four':4,'five':5}[model]
        # Lens indices from top. Variant and colours are visual presets.
        lit,color={'clear':(count-1,0x27ffab),'stop':(count-2,0xff3524),
                   'caution':(0,0xffbb28)}[aspect]
        half=.205*(count-1)
        beam(x,centre,s-.27,.66,2*half,s-.13,0x171c20)
        for dy in (-half,half):
            housing(x,centre+dy,s,.33)
            disk(x,centre+dy,s-.272,.33,0x171c20)
        for k in range(count):
            y=centre+half-k*.41
            disk(x,y,s-.28,.177,0x555854)
            # Aspect bits G/Y/R/YG/YY. Green lenses carry flag 64.
            masks={3:(2,4,65),4:(2,73,4,8),5:(16,73,2,4,24)}
            lens(x,y,s-.292,.118,color,k==lit,0 if aspect=="stop" else masks[count][k])
            for sign in (-1,1):
                disk(x+.154*sign,y-.052,s-.296,.011,0x8a9291,19)
            def rim(i,d,r):
                a=math.pi*i/16
                return point(x+r*math.cos(a),y+r*math.sin(a),s-.285-d*(.08+.21*math.sin(a)))
            for j in range(16):
                for d,r,e,t,col in [(0,.178,1,.178,0x242825),(1,.178,1,.168,0x484f52)]:
                    a,b,c,f=rim(j,d,r),rim(j+1,d,r),rim(j+1,e,t),rim(j,e,t)
                    emit(casters,[a,b,c,a,c,f],col)

    def number(x,y,s,value,h,color):
        # Raised strokes on an enamel sign, usable without fonts on the device.
        text=str(value)
        for i,c in enumerate(text):
            cx=x+(i-(len(text)-1)/2)*h*.74
            segments=[(0,.46),(.25,.23),(.25,-.23),(0,-.46),(-.25,-.23),(-.25,.23),(0,0)]
            for k in ('012345','12','01643','01623','5612','05623','056234','012','0123456','012356')[int(c)]:
                dx,dy=segments[int(k)]
                beam(cx+dx*h,y+dy*h,s,h*(.10 if dx else .56),h*(.5 if dx else .10),s+.006,color)

    def plate(x,y,s,label):
        if not label:
            return
        # Small enamel plaques. Horizontal runs keep the glyphs font-independent.
        glyphs={
            '中':(16,16,511,273,273,273,511,16,16),
            '出':(16,146,146,254,16,273,273,273,511),
            '場':(318,290,510,290,318,127,415,341,37),
        }
        beam(x,y,s-.21,.46,.54,s-.175,0x43494a)
        beam(x,y,s-.225,.427,.506,s-.21,0xf2f0df,kind=9)
        beam(x,y,s-.18,.11,.07,s-.05,0x787f80)
        for dy in (-.226,.226):
            disk(x,y+dy,s-.23,.012,0x596467)
        digits=label.rstrip('出場中')
        suffix=label[len(digits):]
        if digits:
            number(x,y+(.106 if suffix else 0),s-.237,digits,
                   .17 if suffix else .26,0x13191b)
        if suffix:
            pitch=.02 if digits else .033
            for row,bits in enumerate(glyphs[suffix]):
                col=0
                while col<9:
                    start=col
                    while col<9 and bits & (256>>col):
                        col+=1
                    if col>start:
                        beam(x+((start+col)/2-4.5)*pitch,
                             y-(.106 if digits else 0)+(4-row)*pitch,
                             s-.237,(col-start)*pitch,pitch,s-.226,0x13191b)
                    col+=1

    def site(signal):
        road=tracks[signal.line,signal.track] if signal.anchor is None else signal.anchor
        if signal.side not in (-1,1):
            raise ValueError(signal)
        nominal=signal.metre
        radius=.44 if signal.head=='relay' else .35
        for s in sorted(range(nominal-16,nominal+17),key=lambda t:abs(t-nominal)):
            if any(abs(t-s)<5 for t in poles) or road not in active(s):
                continue
            for offset in (2.12,2.02,2,2.25):
                x=lateral(road,s)+signal.side*offset
                if all(abs(lateral(r,t)-x)>=1.55+radius
                       for t in range(s-1,s+4) for r in active(t) if elevation(r,t)<5):
                    return s,x
        raise ValueError(('wayside clearance',signal))

    def post(x,s,height):
        beam(x,.03,s-.22,.54,.76,s+.31,0x898981)
        beam(x,.47,s-.13,.32,.14,s+.19,0x595b5b)
        beam(x,height/2+.2,s-.065,.13,height-.4,s+.065,0x818687,kind=19)
        for sign in (-1,1):
            beam(x+sign*.115,.56,s-.09,.035,.046,s+.10,0x474f53,kind=19)
        beam(x+.081,height/2+.24,s+.027,.026,height-.48,s+.054,0x242a2a)
        for h in (1.05,1.86,2.67,3.48,4.29):
            beam(x+.01,h,s-.075,.18,.042,s+.075,0xa5aaa8,kind=19)

    def speed_board(u,t,value):
        beam(u,1,t,.08,2,t+.08,0x767978)
        beam(u,2,t-.05,.82,.55,t,0x171919)
        beam(u,2,t-.06,.78,.51,t-.05,0xf6f5ea,kind=9)
        # Continuous strokes, angled seven and oval zero on a reflective plate.
        for j,c in enumerate(str(value)):
            cx=u+(j-(len(str(value))-1)/2)*.236
            if c=='0':
                def oval(i,d):
                    a=i*math.pi/16
                    return point(cx+(.095-d)*math.cos(a),2+(.181-d)*math.sin(a),t-.074)
                for i in range(32):
                    a,b,c1,d=oval(i,0),oval(i+1,0),oval(i+1,.043),oval(i,.043)
                    emit(casters,[a,b,c1,a,c1,d],0x101316)
            else:
                strokes=([(0,.17,0,-.18),(-.075,.10,0,.16)] if c=='1' else
                         [(-.094,.155,.094,.155),(.077,.16,-.054,-.175)])
                for a,b,c1,d in strokes:
                    h=.024/math.hypot(d-b,c1-a)
                    def edge(x,y,k):
                        return point(cx+x+k*h*(b-d),2+y+k*h*(c1-a),t-.074)
                    l,m,n,o=edge(a,b,1),edge(a,b,-1),edge(c1,d,-1),edge(c1,d,1)
                    emit(casters,[l,m,n,l,n,o],0x101316)
        print('SPEED',value,t,u)

    def flasher(x,s,slot):
        post(x,s,3.8)
        def vertex(i):
            a=i*2*math.pi/5
            return point(x-.46*math.sin(a),3.8+.46*math.cos(a),s-.21)
        for i in range(5):
            emit(casters,[point(x,3.8,s-.21),vertex(i),vertex(i+1)],0x16191c)
            a=i*2*math.pi/5
            u,v=x-.28*math.sin(a),3.8+.28*math.cos(a)
            disk(u,v,s-.23,.137,0x404346)
            disk(u,v,s-.24,.115,0xfb0000 | slot<<8 | i,22)
            disk(u,v,s-.25,.27,0xfd0000 | slot<<8 | i,22)

    base_beam,base_point=beam,point
    for signal in signals:
        s,x=site(signal)
        if signal.slot==7 and signal.head=='relay':
            x+=1.16
        height=elevation(signal.anchor,s) if signal.anchor is not None else 0
        def beam(u,v,*args,**kwargs):
            base_beam(u,v+height,*args,**kwargs)
        def point(u,v,t):
            return base_point(u,v+height,t)
        if signal.anchor is not None and signal.line=='freight' and signal.head=='relay':
            from dataclasses import replace
            t,u=site(replace(signal,metre=s-35))
            speed_board(u,t,70)
        if signal.slot in (5,21):
            from dataclasses import replace
            t,u=site(replace(signal,metre=4100,side=-1,head='relay'))
            flasher(u,t,signal.slot)
        if signal.slot==9:
            from dataclasses import replace
            t,u=site(replace(signal,metre=5350,side=1))
            speed_board(u,t,110)
        print('SIGNAL',signal.line,signal.track,signal.source_second,s,x,signal.head)
        detailed=(ring and 2500<=s<=2780) or (entry and 3750<=s<=5160)
        if (ofuna_exit and 0<s<=345) or detailed:
            beam(x-.109,1.54,s+.04,.033,3.2,s+.075,0x464846)
            for y in (.48,1.62,2.64):
                beam(x,y,s-.112,.26,.045,s+.12,0x767977)
            if signal.head=='relay':
                for i in range(16):
                    def edge(j,z):
                        a=j*math.pi/16
                        return point(x+.445*math.cos(a),signal.centre+.445*math.sin(a),s-z)
                    a,b,c,d=edge(i,.26),edge(i+1,.26),edge(i+1,.48),edge(i,.48)
                    emit(casters,[a,b,c,a,c,d],0x202426)
        if signal.alternatives:
            # An independent board for each diverging route, held at red.
            top=signal.centre
            post(x,s,top+.48)
            head(x,s,signal.head,signal.aspect,top)
            for i,model in enumerate(signal.alternatives):
                head(x,s,model,'stop',top-2.44*(i+1))
        elif signal.lower_destination:
            # Straight above diverging, on a shared mast. Static straight route.
            if (signal.lower_destination,'up') not in tracks or signal.lower_destination==signal.line:
                raise ValueError(signal)
            post(x,s,6.45)
            head(x,s,signal.head,signal.aspect,5.95)
            head(x,s,signal.head,'stop',3.48)
        else:
            post(x,s,4.87)
            head(x,s,signal.head,signal.aspect,signal.centre)
        deck=2.22 if signal.lower_destination else 3.12
        plate(x,1.22 if signal.alternatives else deck-.38,s,signal.plate)
        steps=21 if signal.lower_destination else 14
        top=.52+.285*steps
        for dx in (-.18,.18):
            beam(x+dx,(top+.31)/2,s+.24,.036,top-.31,s+.28,0x656f72)
        for y in (.79,deck,top-.24):
            beam(x,y,s+.055,.09,.07,s+.26,0x727a7c)
            beam(x,y,s+.215,.395,.055,s+.24,0x909798)
        for j in range(steps):
            beam(x,.52+.285*j,s+.24,.38,.031,s+.28,0x808685)
        for dx in (-.29,.29):
            beam(x+dx,deck,s-.1,.045,.09,s+.54,0x555f61)
        for j in range(10):
            z=s-.1+j*.064
            beam(x,deck+.025,z,.65,.036,z+.045,0x858f92)
        if detailed:
            # Cable run from the mast footing to the existing equipment case.
            for dx in (-.075,.075):
                beam(x+dx,-.04,s+.30,.045,.045,s+1.03,0x363c3d)
            for dx in (-.19,.19):
                for dz in (-.15,.22):
                    beam(x+dx,.43,s+dz,.045,.065,s+dz+.045,0x606565)
            for dx in (-.30,.30):
                beam(x+dx,deck+.43,s+.48,.034,.86,s+.52,0x636c70)
                for dy in (.46,.85):
                    beam(x+dx,deck+dy,s+.26,.034,.036,s+.51,0x777d7c)
        # Equipment enclosure, door seam, handle and service pad.
        beam(x,-.12,s+1,.66,.46,s+2.32,0xa5a298)
        beam(x,.62,s+1.26,.54,1.12,s+2.06,0xb4b8b5)
        beam(x,1.22,s+1.2,.64,.09,s+2.12,0xd2d4cf)
        beam(x,.63,s+1.23,.46,.95,s+1.26,0x919996)
        beam(x+.15,.6,s+1.19,.028,.18,s+1.23,0x464e52)
        for j in range(4):
            beam(x,.91+.048*j,s+1.21,.32,.022,s+1.23,0x565f61)

    beam,point=base_beam,base_point
    # Simulation chainage, not the railway's official kilometre posts.
    for km in kilometre_posts:
        s=1000*km
        x=-2.0
        beam(x,.5,s,.085,1.58,s+.085,0x818482)
        beam(x,1.18,s-.06,.41,.58,s,0xf0eadb)
        number(x,1.18,s-.075,km,.36,0x202324)
    for s,x,base in (stop if isinstance(stop,list) else [stop] if stop else []):
        y=2.44
        beam(x,(base+y)/2,s,.08,y-base,s+.08,0x717679)
        for radius,z,col in [(.43,s-.08,0x181d21),(.38,s-.10,0xffab26),(.26,s-.12,0x171c21)]:
            a,b,c,d=[point(x+dx*radius,y+dy*radius,z) for dx,dy in [(-1,0),(0,1),(1,0),(0,-1)]]
            emit(casters,[a,b,c,a,c,d],col,9 if radius==.38 else 0)
        disk(x,y,s-.14,.10,0xf7f5df,9)
