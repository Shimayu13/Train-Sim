"""N: follow the two surveyed formation edges, in pack coordinates (east, up, north)."""
from pathlib import Path
import struct,random,math,csv
import numpy as np
from scipy.spatial import cKDTree
from m3_bins import append_bins

root=Path('Local/M3')
out=root/'Margin'
out.mkdir(exist_ok=True)
data=(root/'Skyline/Ofuna.m3pack').read_bytes()
magic,n,c,g=struct.unpack_from('<4sIII',data)
assert magic==b'M3A4'
route=np.frombuffer(data,'<f4',n*4,16).reshape(-1,4)
raw=np.frombuffer(data,'<u4',(c+g)*4,16+32*n).reshape(-1,3,4)
def faces(code):
    return raw[raw[:,0,3]==code].view('<f4')[:,:,:3].astype(float)
# First triangle of each embankment quad ends with a transverse 1.6 m edge.
slopes=faces(0x02667247)
slopes=slopes[np.abs(np.linalg.norm(slopes[:,2]-slopes[:,1],axis=1)-math.hypot(1.6,.33))<.01]
assert len(slopes)==2860,len(slopes)
bases=cKDTree(faces(0x0baaa89f)[:,:,[0,2]].reshape(-1,2))
ends={tuple(b): (b-toe)/1.6 for a,b,toe in slopes}
buf=bytearray()
pack=struct.Struct('<fffI').pack
log=[]
def tri(a,b,c,color,k):
    for p in (a,b,c):buf.extend(pack(*p,color|(k<<24)))
def quad(a,b,c,d,color,k):
    tri(a,b,c,color,k)
    tri(a,c,d,color,k)

for a,b,toe in sorted(slopes,key=lambda row:tuple(row[0])):
    west=toe[0]<b[0]
    s=int(round((np.interp(a[2],route[:,1],np.arange(n))-50)/4))*4
    if not 400<=s<4720:continue
    along=(b-a)/4
    inward=(b-toe)/1.6
    inward[1]=0
    start=ends.get(tuple(a),inward).copy()
    start[1]=0
    if not .82<np.linalg.norm(along)<1.17:continue
    rng=random.Random(321912+s+int(west))
    def p(x,y,t):
        return a+x*(start+(inward-start)*(t/4))+y*np.array([0,1,0])+along*t
    def strip(x,w,h,i,j,col,k=11):
        quad(p(x,h,i),p(x+w,h,i),p(x+w,h,j),p(x,h,j),col,k)
    def wall(x,h,H,i,j,col,k=11):
        quad(p(x,h,i),p(x,H,i),p(x,H,j),p(x,h,j),col,k)
    # Existing west service_strip lid is 244.5 mm above the formation.
    H=.2445 if west else .155
    if not west:
        for x in (.37,.71):wall(x,-.018,H,0,4,0x77736b)
        strip(.37,.34,H,0,4,rng.choice([0xaaa99f,0xb6b2a6,0xb3aea2]))
        for x in (.46,.59):
            for u,v,h,l,col in [(-.032,0,0,.049,0x292b2c),(0,.032,.049,0,0x494842)]:
                quad(p(x+u,H+h,0),p(x+v,H+l,0),p(x+v,H+l,4),p(x+u,H+h,4),col,19)
    for i in range(1,4):strip(.36 if west else .37,.34,H+.003,i,i+.018,0x47423c)
    x=.69 if west else .4
    top=H+(.013 if west else .055)
    strip(x,.26,top,1.94,2,0x898582,19)
    for edge in (x,x+.26):wall(edge,.005,top,1.94,2,0x676461,19)
    # Channel ends at solid foundation blocks. Slotted covers at catch pits.
    floor=.18 if west else .012
    free=bases.query([p(.06,0,t)[[0,2]] for t in np.arange(0,4.1,.25)])[0].min()>.55
    if free:
        strip(-.015,.3,floor,0,4,rng.choice([0x413e34,0x393931,0x474332]))
        for x in (-.055,.245):
            strip(x,.04,floor+.085,0,4,0xaaa394)
            wall(x,.0,floor+.085,0,4,0x777267)
            wall(x+.04,floor,floor+.085,0,4,0x635e54)
        if s%24==0:
            for i in range(9):strip(-.04,.31,floor+.09,1+i*.07,1.034+i*.07,0x656767,19)
    count=0
    if rng.random()<.52+.26*math.sin(s*.059+west*3):
        center=rng.uniform(.65,3.35)
        for _ in range(rng.randrange(3,9)):
            t=center+rng.uniform(-.55,.55)
            x=rng.uniform(.86,.98) if not west else rng.uniform(.92,1.02)
            height=rng.uniform(.16,.52)
            for i in range(5):
                dx=rng.uniform(-.13,.13)
                dz=rng.uniform(-.16,.16)
                h=height*rng.uniform(.56,1.1)
                col=rng.choice([0x838342,0x989355,0x66753a,0x50602c,0xb09a5d])
                tri(p(x-.021,-.018,t-.018),p(x+.021,.002,t+.018),p(x+dx,h,t+dz),col,25)
            count+=1
    log.append((s,'W' if west else 'E',int(free),count,*p(.55,H,2),*along))
# Low service run midway between the two driving tracks after the flyover.
import json
paths=json.loads((root/'tracks.json').read_text())
T,Y=(np.asarray(paths[k]) for k in ('T','Y'))
mid=(T+Y)*.5
def center(i):
    return mid[i,[0,2,1]]-np.array([0,.32,0])
for s in range(2620,4696,4):
    i=s+50
    gap=np.linalg.norm(T[i:i+5,:2]-Y[i:i+5,:2],axis=1)
    if gap.min()<3.96 or gap.max()>5.3 or np.max(abs(T[i:i+5,2]-Y[i:i+5,2]))>.03:continue
    a=center(i)
    along=(center(i+4)-a)/4
    start=inward=np.array([along[2],0,-along[0]])
    if bases.query([p(0,0,t)[[0,2]] for t in range(5)])[0].min()<.7:continue
    rng=random.Random(432+s)
    strip(-.115,.23,.084,0,4,rng.choice([0x948d80,0x827e74,0xa39e92]))
    for x in (-.115,.115):wall(x,-.025,.084,0,4,0x65625d)
    for t in (1,2,3):strip(-.115,.23,.087,t,t+.023,0x343435)
    for j in range(5):
        def tube(k,t):
            angle=k*math.pi/5
            return p(.039*math.cos(angle),.084+.046*math.sin(angle),t)
        quad(tube(j,0),tube(j+1,0),tube(j+1,4),tube(j,4),0x353639,19)
    strip(-.075,.15,.133,.42,.464,0x8a8880,19)
    for x in (-.075,.075):wall(x,.084,.133,.42,.464,0x666665,19)
    count=0
    if rng.random()<.31:
        x=rng.choice([-1,1])*.219
        for _ in range(rng.randint(2,6)):
            t=rng.uniform(.82,2.4)
            for j in range(6):
                h=rng.uniform(.08,.28)
                tip=p(x+rng.uniform(-.081,.081),h,t+rng.uniform(-.18,.18))
                tri(p(x-.012,-.012,t),p(x+.012,-.012,t+.025),tip,rng.choice([0x707438,0x99924e,0x626b38]),25)
            count+=1
    log.append((s,'TY',0,count,*p(0,.133,2),*along))

extra=np.frombuffer(buf,'<f4').reshape(-1,4)
assert np.isfinite(extra[:,:3]).all()
np.save(out/'extra.npy',extra.view('<u4'))
append_bins(data,route,[buf,bytearray()],out)
with (out/'margin.csv').open('w',newline='') as f:
    csv.writer(f).writerows([('chainage_est','side','drain','tufts','east','up','north','dx','dy','dz'),*log])
print(len(log),sum(r[2] for r in log),sum(r[3] for r in log),len(buf)//48)
