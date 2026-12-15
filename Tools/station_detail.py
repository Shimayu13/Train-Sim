"""Platform fittings in local track metres. Static signs shared by Metal and Cycles."""
import json
from pathlib import Path

# Horizontal runs of type, baked once so Blender needs no system font dependency.
def bake(words):
    from PIL import ImageFont
    font=ImageFont.truetype(str(next(Path('/System/Library/Fonts').glob('*角*W6*'))),24)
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
        '普通','東 京','横 浜','待合室','出口','とつか','大船','横浜','東戸塚','JT 06']),ensure_ascii=False,separators=(',',':')))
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
                panel(-1.19,1.19,3.49,3.62,.068,0x258857)
                panel(-.083,.083,3.49,3.62,.071,0xee8a24 if side==1 else 0x3765a1)
                text(station,0,3.889,.077,.216,0x19232b,project=face)
                text('とつか',0,3.69,.077,.085,0x19232b,project=face)
                text(roman,0,3.417,.077,.098,0x19232b,project=face)
                text('大船',-.86*side,3.555,.078,.092,0xffffff,9,face)
                text('横浜' if side==1 else '東戸塚',.86*side,3.555,.078,.092,0xffffff,9,face)
                if side==1:
                    text('JT 06',-.79,3.855,.077,.102,0x282929,project=face)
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


def access(beam,section):
    # Both flights terminate at the underside of the bridge concourse.
    for start,direction,escalator in ((5174,1,False),(5264,-1,True)):
        width=1.46 if escalator else 2.48
        for j in range(40):
            a=start+j*.4*direction
            b=a+.4*direction
            t=min(a,b)
            x=section(t)[0]
            y=1.1+(j+1)*.16
            beam(x,y-.09,t,width,.18,t+.4,0x54595c if escalator else 0xada9a5)
            beam(x,y+.006,a-.017,width,.012,a+.017,0xebb644)
            for side in (-1,1):
                edge=x+side*width*.5
                beam(edge,y+.32,t,.09,1.26,t+.4,0x77929a if escalator else 0x8e9597)
                beam(edge,y+.96,t,.11,.09,t+.4,0x282d30,ey=y+.96+.16*direction)
    x=section(5206)[0]
    beam(x,4.28,5206,2.28,6.4,5208.4,0x75848a)
    for dx in (-.39,.39):
        beam(x+dx,2.21,5205.95,.765,2.21,5206,0xbac1bf)
    beam(x,3.52,5205.92,.69,.23,5206,0x232831)
    beam(x,3.52,5205.9,.19,.085,5205.92,0x79daae,kind=9)
