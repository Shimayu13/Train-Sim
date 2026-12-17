"""Extract GSI optimal_bvmap RailCL at z16, origin near Ofuna."""
import math
from pathlib import Path
def uint(it):
    v=i=0
    while True:
        b=next(it);v|=(b&127)<<i
        if b<128:return v
        i+=7
def nums(data):
    it=iter(data)
    while True:
        try: yield uint(it)
        except StopIteration:return
def fields(data):
    it=iter(data)
    while True:
        try: k=uint(it)
        except StopIteration:return
        t=k&7
        if t==0: v=uint(it)
        else:v=bytes(next(it) for _ in range(uint(it) if t==2 else {1:8,5:4}[t]))
        yield k>>3,v
def read(path,y,tile_x=58168,layer=b'RailCL',attributes=False):
    for k,l in fields(path.read_bytes()):
        if k!=3:continue
        d=dict(fields(l))
        if d[1]!=layer:continue
        if attributes:
            keys=[v.decode() for a,v in fields(l) if a==3]
            values=[next(fields(v))[1] for a,v in fields(l) if a==4]
        for key,f in fields(l):
            if key!=2:continue
            if attributes:
                tags=nums(dict(fields(f)).get(2,b''))
                props={keys[i]:values[j] for i,j in zip(tags,tags)}
            g=iter(nums(dict(fields(f))[4]));x=z=0;line=[]
            for cmd in g:
                if cmd&7==1 and line and layer!=b'RailCL':
                    yield (line,props) if attributes else line
                    line=[]
                if cmd&7==7:continue
                for _ in range(cmd>>3):
                    a,b=next(g),next(g)
                    x+=(a>>1)^-(a&1); z+=(b>>1)^-(b&1)
                    lon=(tile_x+x/d[5])/65536*360-180
                    lat=math.degrees(math.atan(math.sinh(math.pi*(1-2*(y+z/d[5])/65536))))
                    line.append((round((lon-139.531)*90900,2),round((lat-35.354)*110950,2)))
            yield (line,props) if attributes else line
if __name__=='__main__':
    for y in [25879,25878,25877]:
        p=Path('Local/M3')/('rail.pbf' if y==25879 else f'{y}.pbf')
        if p.exists():
            for i,l in enumerate(read(p,y)):
                if len(l)>1 and abs(l[-1][1]-l[0][1])>55:print(y,i,l[0],l[-1])
