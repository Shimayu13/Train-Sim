"""Deterministic tiled albedo generation. NumPy and Pillow, no external artwork."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

root=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')
rng=np.random.default_rng(3224)
def save(name,a):
    Image.fromarray(np.clip(a,0,255).astype('uint8')).save(root/(name+'.png'))

def facade(low):
    img=Image.new('RGB',(1024,512))
    d=ImageDraw.Draw(img)
    pick=rng.integers
    # Separate stream so regenerating facades never changes the landscape maps.
    finish=np.random.default_rng(3227+int(low))
    palette=([(215,206,188),(215,206,188),(185,179,165),(167,160,149),
              (190,190,186),(190,190,186),(160,158,151),(176,168,156)] if low else
             [(186,182,171)]*3+[(162,165,162)]*2+[(169,151,135)]*3)
    runoff=np.zeros((512,1024))
    for i in range(8):
        for j in range(4):
            def box(a,b,c,e,color):
                d.rectangle((128*i+a,128*j+b,128*i+c,128*j+e),fill=color)
            wall=palette[i]
            box(0,0,127,127,wall)
            box(0,0,127,2,(130,126,118))
            if low:
                for y in range(6,128,7):box(0,y,127,y,tuple(c-17 for c in wall))
            else:
                box(0,3,127,7,(151,153,152))
                box(0,8,127,10,(218,217,210))
                box(1,0,2,127,(147,145,140))
            w=int(pick(26,41)) if low else 51
            top=29 if low else 19
            bottom=91 if low else 101
            if low and pick(6)==0:
                w,top,bottom=18,31,64
            if not low and i>=5:
                for y in range(11,128,5):
                    box(0,y,127,y,(151,136,123))
                    for x in range((y%2)*6,128,12):
                        box(x,y,x,y+4,(153,138,125))
            # Preserve the original RNG consumption even for blind bays.
            blank=(i==3 and low) or (i==6 and not low and j!=3)
            if not low and i in (2,5):w,top,bottom=37,26,92
            if low and i==2: w,top,bottom=21,32,60
            l,r=64-w,64+w
            backing=img.crop((128*i,128*j,128*i+128,128*j+128)) if blank else None
            box(l-4,top-3,r+4,bottom+7,(140,139,133))
            box(l-2,top-2,r+2,bottom+2,(55,57,58))
            box(l,top,r,bottom,(120,128,132))
            tint=int(pick(-18,34))
            for y in range(top+3,bottom-1):
                v=int(65+tint+(bottom-y)*.42-min(37,max(0,top+12-y)*4))
                box(l+2,y,r-2,y,(v-17,v,v+11))
            if pick(3):
                k=int(pick(1,4))
                box(l+3,top+4,l+3+w//k,bottom-3,(147,153,151))
                for col in range(l+4,l+3+w//k,4):
                    box(col,top+4,col,bottom-3,(126,132,130))
            if pick(4)==0:
                for y in range(top+3,int(pick(top+12,bottom)),4):
                    box(l+2,y,r-2,y+2,(168,167,157))
            box(62,top,65,bottom,(56,59,61))
            box(63,top,63,bottom,(169,172,173))
            if not low:
                box(l,top+16,r,top+18,(64,73,77))
            box(l-4,bottom+2,r+4,bottom+4,(222,222,216))
            box(l-3,bottom+5,r+3,bottom+6,(101,99,94))
            if blank:
                img.paste(backing,(128*i,128*j))
                if j%2==0:
                    box(75,34,95,49,(99,96,89))
                    for y in range(34,49,3):box(74,y,95,y,(185,182,171))
                continue
            if low and i==7:
                for y in range(top,bottom,4):
                    box(l,y,r,y+2,(128,125,117))
                    box(l,y+3,r,y+3,(94,90,87))
            if not low and i<3:
                for x in (36,92):box(x,top,x+2,bottom,(65,71,72))
            for edge in (l-2,r+2):
                length=finish.uniform(9,58)
                for n in range(int(length)):
                    x=i*128+edge
                    runoff[(j*128+bottom+7+n)%512,x-3:x+4]+=finish.uniform(12,33)*(1-n/length)*np.array([.1,.3,.6,1,.7,.4,.2])
    def texture(w,h):
        grid=finish.normal(size=(h,w)).astype('f')
        tile=Image.fromarray(np.tile(grid,(3,3))).resize((3072,1536),Image.Resampling.BICUBIC)
        return np.asarray(tile)[512:1024,1024:2048]
    age=texture(13,6)*6+texture(100,40)*3+texture(380,9)*2-runoff
    save('HouseBays' if low else 'CityBays',np.asarray(img)+age[:,:,None]+rng.normal(0,3,(512,1024,1)))

def field(n):
    # Toroidal interpolation keeps mipmapped noise continuous at tile boundaries.
    q=np.arange(512)*n/512
    x=q.astype(int)
    f=q-x
    a=rng.normal(size=(n,n))
    a=a[:,x]*(1-f)+a[:,(x+1)%n]*f
    return a[x]*(1-f[:,None])+a[(x+1)%n]*f[:,None]

if __name__=='__main__':
    facade(True)
    facade(False)
    earth=field(5)+.5*field(19)+.34*field(77)
    grain=field(230)
    soil=np.clip(.3+.36*earth,0,1)[:,:,None]
    save('VergeSoil',(1-soil)*[106,117,66]+soil*[152,126,91]+
         (13*grain+11*field(67)+7*field(512))[:,:,None])
    leaf=field(8)*12+field(33)*18+field(94)*30+field(270)*14
    save('CrownLeaves',[130,143,100]+leaf[:,:,None]*[1,.96,.64])

def branches():
    img=Image.new('RGBA',(512,512),(0,0,0,0))
    d=ImageDraw.Draw(img)
    # Overlapping leaf clusters shaded from the crown inward.
    for level in range(3):
        for i in range(65):
            a=rng.uniform(0,2*np.pi)
            dist=185*np.sqrt(rng.random())*(1-.17*level)
            x,y=256+dist*np.cos(a),256+dist*np.sin(a)
            d.line((256,319,x,y),fill=(58,53,30,255),width=3)
            sun=level*15+(256-y)*.13+rng.normal(0,15)
            for _ in range(118):
                u,v=rng.normal((x,y),(21,18))
                if not (16<u<496 and 16<v<496):continue
                t=rng.uniform(-1.25,1.25)
                dx,dy=np.cos(t)*8,np.sin(t)*8
                k=int(max(-34,min(95,sun+rng.normal(0,17))))
                d.polygon([(u-dx,v-dy),(u-.47*dy,v+.47*dx),(u+dx,v+dy),
                           (u+.47*dy,v-.47*dx)],fill=(64+k,84+k,40+k//2,255))
    img.save(root/'LeafSpray.png')

if __name__=='__main__':
    branches()
