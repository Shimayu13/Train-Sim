"""GSI water polygons along the Kashio valley, in the same EN frame as RailCL."""
from m3_rail import read

def water(folder):
    for y in range(25879,25868,-1):
        for x in ([58168] if y>=25875 else [58168,58169]):
            name='rail.pbf' if y==25879 else f'{y}.pbf' if x==58168 else f'{x}-{y}.pbf'
            file=(folder if y>=25877 else folder/'north')/name
            for ring in read(file,y,x,b'WA'):
                if len(ring)>2 and max(p[1] for p in ring)-min(p[1] for p in ring)>45:
                    yield ring

def intervals(rings,n):
    spans=[]
    for ring in rings:
        hits=sorted(a+(b-a)*(n-y)/(z-y) for (a,y),(b,z) in zip(ring,ring[1:]+ring[:1]) if (y<=n<z or z<=n<y))
        spans.extend(zip(hits[::2],hits[1::2]))
    merged=[]
    for l,r in sorted(spans):
        if merged and l<=merged[-1][1]+1:
            merged[-1]=(merged[-1][0],max(r,merged[-1][1]))
        else:merged.append((l,r))
    return [(l,r) for l,r in merged if r-l>8]

import numpy as np

class Land:
    def __init__(self,folder,line,profile):
        self.line=line
        self.height=profile[:,0]
        self.dem=np.vstack([np.genfromtxt(folder/f'dem-{i}.txt',delimiter=',') for i in range(6467,6470)])
        rings=list(water(folder))
        self.n=np.arange(-300,4601,10)
        center=np.interp(self.n,line[:,1],line[:,0])
        target=center-np.interp(self.n,[0,400,700,1100,1800,2400,2700,3300,4600],
                                [100,100,65,30,50,115,80,215,220])
        banks=[]
        for n,x in zip(self.n,target):
            pairs=[(l,r) for l,r in intervals(rings,n) if abs(r-x)<65]
            if pairs:
                l,r=min(pairs,key=lambda p:abs(p[1]-x))
                banks.append((n,r,np.clip(r-l,14,32)))
        ns,e,w=np.array(banks).T
        def smooth(a):
            return np.convolve(np.pad(np.interp(self.n,ns,a),2,mode='edge'),[.1,.2,.4,.2,.1],'valid')
        self.right=np.minimum(center-31,smooth(e))
        self.left=self.right-smooth(w)
        print('CHECK water samples',len(ns),ns.min(),ns.max())

    def surface(self,x,n):
        u=((139.531+x/90900+180)/360*16384-14542)*256-.5
        v=((1-np.arcsinh(np.tan(np.radians(35.354+n/110950)))/np.pi)*8192-6467)*256-.5
        base=np.interp(n,self.line[:,1],self.height)-.55
        h=self.dem[np.rint(v).astype(int).clip(0,767),np.rint(u).astype(int).clip(0,255)]-10.77
        dx=x-np.interp(n,self.line[:,1],self.line[:,0])
        width=np.interp(n,[0,430,1350,1500],[80,55,65,30])
        blend=np.clip((abs(dx)-width)/35,0,1)
        fade=np.clip((4600-n)/125,0,1)
        return -.45+fade*(base+.45+blend*np.nan_to_num((h-base).clip(-5,45)))

    def draw(self,draw):
        # Same number of vertices per row to keep both embankments continuous.
        prev=None
        for n,l,r in zip(self.n,self.left,self.right):
            x=np.r_[np.linspace(-900,l-15,90),l-10.6,l-10.4,l-6,l-5,l,r,r+5,np.linspace(r+6,1200,122)]
            h=self.surface(x,n)
            base=np.interp(n,self.line[:,1],self.height)-.55
            h[89:94]=base
            h[94:96]=base-3.55
            h[96:98]=base
            row=list(zip(x,h,[n]*len(x)))
            if prev:
                for i,(a,b) in enumerate(zip(prev,prev[1:])):
                    color={89:0x595b5b,90:0xf2eee2,91:0x595b5b,92:0xb2ada3,93:0x686e62,
                           94:0x294748,95:0x656d61,96:0x9b9c90}.get(i,0x78815f)
                    draw(a,b,row[i+1],row[i],color,26 if i==94 else 11 if i in (92,96) else 0 if 89<=i<=96 else 2)
            prev=row
