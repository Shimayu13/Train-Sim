"""Platform fittings in local track metres. Static signs shared by Metal and Cycles."""
import json
from pathlib import Path

# Horizontal runs of type, baked once so Blender needs no system font dependency.
def bake(words):
    from PIL import ImageFont
    font=ImageFont.truetype(str(next(Path('/System/Library/Fonts').glob('*角*W6*'))),40)
    out={}
    for word in words:
        mask=font.getmask(word,mode='L')
        w,h=mask.size
        runs=[]
        for y in range(h):
            x=0
            while x<w:
                a=x
                while x<w and mask[y*w+x]>=106:
                    x+=1
                if x>a:
                    runs.append([a,x,y])
                x+=1
        out[word]=[w,h,runs]
    return out


fontfile=Path(__file__).with_name('station_signs.json')
if __name__=='__main__':
    fontfile.write_text(json.dumps(bake(['大 船','戸 塚','Ofuna','Totsuka','横浜・東京方面',
        '普通','東 京','横 浜','待合室','出口','とつか','大船','横浜','東戸塚','JT','JO','06','10','TTK','Yokohama','Higashi-Totsuka','1','2','3','4']),ensure_ascii=False,separators=(',',':')))
else:
    typefaces=json.loads(fontfile.read_text())


def decorate(beam,point,quad,casters,section,station,roman,signs,board,amenities,*,up_island=False):
    def text(word,x,y,t,h,col,kind=0,project=point):
        w,rows,runs=typefaces[word]
        p=h/rows
        for a,b,j in runs:
            l=x+(a-w*.5)*p
            r=x+(b-w*.5)*p
            top=y+(rows*.5-j)*p
            quad(casters,project(l,top,t),project(r,top,t),project(r,top-p,t),project(l,top-p,t),col,kind)
    for t in signs:
        x,w=section(t)
        if up_island:
            # Follow each platform edge independently. Positive side faces track 2.
            for side in (-1,1):
                def edge(d):
                    cx,width=section(t+d)
                    return cx+side*(width/2-1.72)
                def face(u,y,depth):
                    d=side*u
                    return point(edge(d)+side*depth,y,t+d)
                def panel(l,r,bottom,top,depth,color,kind=0):
                    quad(casters,face(l,top,depth),face(r,top,depth),
                         face(r,bottom,depth),face(l,bottom,depth),color,kind)
                for d in (-.93,.93):
                    beam(edge(d),4.49,t+d-.02,.038,.96,t+d+.02,0x636968)
                beam(edge(-1.24),3.7,t-1.24,.11,.79,t+1.24,0x343c40,ex=edge(1.24))
                panel(-1.19,1.19,3.35,4.05,.063,0xf5f4ed,9)
                panel(-1.19 if side>0 else -1.06,1.06 if side>0 else 1.19,3.49,3.62,.068,0x258857)
                quad(casters,face(1.06*side,3.62,.068),face(1.18*side,3.555,.068),
                     face(1.06*side,3.49,.068),face(1.06*side,3.555,.068),0x258857)
                panel(-.083,.083,3.49,3.62,.071,0xee8a24 if side==1 else 0x3765a1)
                text(station,0,3.889,.077,.216,0x19232b,project=face)
                text('とつか',0,3.69,.077,.085,0x19232b,project=face)
                text(roman,0,3.417,.077,.098,0x19232b,project=face)
                text('大船',-.86*side,3.555,.078,.092,0xffffff,9,face)
                text('横浜' if side==1 else '東戸塚',.86*side,3.555,.078,.092,0xffffff,9,face)
                text('Ofuna',-.86*side,3.416,.076,.065,0x20252a,project=face)
                text('Yokohama' if side==1 else 'Higashi-Totsuka',.86*side,3.416,.076,.059,0x20252a,project=face)
                panel(-.85,-.54,3.678,4.018,.073,0x19232b)
                panel(-.837,-.553,3.69,3.951,.075,0xe38823 if side==1 else 0x235892)
                panel(-.815,-.575,3.713,3.93,.077,0xffffff,9)
                text('TTK',-.695,3.984,.08,.049,0xffffff,9,face)
                text('JT' if side==1 else 'JO',-.695,3.884,.081,.065,0x182526,project=face)
                text('06' if side==1 else '10',-.695,3.78,.081,.107,0x182526,project=face)
            continue
        for dx in (-.86,.86):
            beam(x+dx,4.36,t,.035,.77,t+.045,0x636968)
        beam(x,3.72,t,2.28,.73,t+.115,0x333d42)
        beam(x,3.72,t-.018,2.19,.65,t,0xf3f3ea,kind=9)
        beam(x,3.58,t-.035,2.19,.092,t-.018,0x26814d)
        beam(x+.96,3.58,t-.043,.19,.092,t-.035,0xe58330)
        text(station,x,3.84,t-.04,.264,0x182526)
        text(roman,x,3.46,t-.04,.094,0x152021)
    if board is not None:
        x,w=section(board)
        t=board
        for dx in (-1,1):
            beam(x+dx,4.27,t,.05,.87,t+.06,0x616667)
        beam(x,3.6,t,2.68,.78,t+.15,0x242930)
        beam(x,3.79,t-.018,2.59,.299,t,0x364b50)
        text('横浜・東京方面',x,3.79,t-.035,.189,0xffffff,9)
        text('普通',x-.88,3.414,t-.032,.187,0x7de094,9)
        text('東 京',x+.25,3.414,t-.032,.215,0xffad42,9)
    if amenities is None:
        return
    t=amenities
    x,w=section(t)
    # Glazed waiting room with a recessed entrance.
    beam(x,3.62,t,2.26,.16,t+5,0x778688)
    for dx in (-1,1):
        beam(x+dx,1.38,t,.09,.56,t+5,0xa6aeab)
        for i in range(5):
            if i!=2:
                beam(x+dx,2.56,t+i,.047,1.79,t+i+.95,0x607c86)
            beam(x+dx,2.3,t+i,.074,2.4,t+i+.05,0xe6e6da)
    for z in (t,t+4.91):
        beam(x,2.29,z,2.05,2.39,z+.08,0x65818a)
        beam(x,2.33,z-.01,.06,2.4,z+.09,0xdfe2de)
    beam(x,3.32,t-.04,2.12,.41,t,0xf4f4ee)
    text('待合室',x,3.32,t-.06,.214,0x253437)
    t+=6
    x=section(t)[0]
    beam(x,2.02,t,1.04,1.85,t+.74,0xe9e7e2)
    beam(x,2.46,t-.04,.96,.8,t,0x314650)
    for row in range(3):
        for j in range(7):
            beam(x+(j-3)*.128,2.24+row*.23,t-.065,.083,.145,t-.04,
                 (0xe34832,0x5cace1,0xeee2b4,0x539264)[(j+row)%4],kind=9)
        beam(x,2.146+row*.23,t-.06,.94,.025,t-.04,0xddffff,kind=3)
    beam(x,1.38,t-.045,.61,.18,t,0x272b2d)
    beam(x+.31,1.84,t-.045,.21,.26,t,0x424a4b)


def access(beam,section,corrected=True,m4=False,lift=5206):
    # Both flights terminate at the underside of the bridge concourse.
    flights=((5174,1,False),(5264,-1,True))
    if corrected:
        # Keep the two landings flush with the concourse edges. Opposite island
        # has a different centreline and useable width at each tread.
        flights=((5172,1,False),(5265,-1,True))
    if m4: flights=flights[:1]
    for start,direction,escalator in flights:
        run=abs((5190 if direction>0 else 5248)-start)/40
        width=1.46 if escalator else 2.48
        for j in range(40):
            a=start+j*run*direction
            b=a+run*direction
            t=min(a,b)
            x=section(t)[0]+(.16*direction if corrected else 0)
            y=1.1+(j+1)*.16
            beam(x,y-.09,t,width,.18,t+run,0x54595c if escalator else 0xada9a5)
            beam(x,y+.006,a-.017,width,.012,a+.017,0xebb644)
            for side in (-1,1):
                edge=x+side*width*.5
                beam(edge,y+.32,t,.09,1.26,t+run,0x77929a if escalator else 0x8e9597)
                beam(edge,y+.96,t,.11,.09,t+run,0x282d30,ey=y+.96+.16*direction)
    x=section(lift)[0]
    beam(x,4.28,lift,2.28,6.4,lift+2.4,0x75848a)
    for dx in (-.39,.39):
        beam(x+dx,2.21,lift-.05,.765,2.21,lift,0xbac1bf)
    beam(x,3.52,lift-.08,.69,.23,lift,0x232831)
    beam(x,3.52,lift-.10,.19,.085,lift-.08,0x79daae,kind=9)


def canopy(beam,point,quad,casters,section,s,end,opening):
    # Folded canopy with the drain at the centre and fascia at both eaves.
    for side in (-1,1):
        def vertex(t,outer,dy):
            x,w=section(t)
            u=w/2+.1 if outer else (1.41 if opening else 0)
            return point(x+side*u,5.04+.115*u+dy,t)
        def span(a,b,low,high):
            ring=[(False,low),(True,low),(True,high),(False,high)]
            for i,(outside,h) in enumerate(ring):
                other,k=ring[i-1]
                quad(casters,vertex(a,outside,h),vertex(b,outside,h),
                     vertex(b,other,k),vertex(a,other,k),0xbdbab0 if i==1 else 0xe4e0d7)
            for t in (a,b):
                quad(casters,*[vertex(t,o,h) for o,h in ring],0xd4d2c9)
        span(s,end,-.09,.09)
        span(s,s+.075,-.196,-.09)
        x,w=section(s)
        u,v=section(end)
        for inset,dy,width,height,col in [(0,0,.13,.26,0xe1ddd4),(.45,-.183,.09,.15,0x989588),
                                         (1.12,-.215,.16,.18,0x7e807c)]:
            if opening and min(w,v)/2-inset<1.41:
                continue
            beam(x+side*(w/2-inset),5.04+.115*(w/2-inset)+dy,s,width,height,end,col,
                 ex=u+side*(v/2-inset),ey=5.04+.115*(v/2-inset)+dy)
    if not opening:
        beam(x,4.91,s,.26,.15,end,0x696f72,ex=u)


def end_rail(beam,section,t):
    x,w=section(t)
    for side in (-1,1):
        length=w/2-.89
        for y in (1.46,1.83,2.21):
            beam(x+side*(.61+length/2),y,t,length,.046,t+.048,0x969f9e)
        for j in range(7):
            beam(x+side*(.61+length*j/6),1.65,t,.045,1.14,t+.05,0x8c9796)
