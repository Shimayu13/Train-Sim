"""Woody plants and grass clumps for the reserved stage I squares."""
import math
from random import Random
import numpy as np

def direction(a):
    return complex(math.cos(a),math.sin(a))

class Grove:
    def __init__(self,site):
        self.s=site
        self.r=Random(3230)
        self.records=[]
        self.leaf_rng=Random(751)

    def vertex(self,p,y,c,tag,cast):
        self.s.streams[cast].extend(self.s.pack(p.real,y,p.imag,c|(tag<<24)))

    def tri(self,a,b,c,color,tag=6,cast=1):
        for p,y in (a,b,c):
            self.vertex(p,y,color,tag,cast)

    def branch(self,start,end,radius):
        # Taper the branch along the vector joining its two ends.
        p,y=start
        q,h=end
        v=(q-p)/max(abs(q-p),.00001) if q!=p else 1
        slope=math.atan2(abs(q-p),h-y)
        def ring(o,z,width):
            return [(o+v*width*complex(math.cos(a)*math.cos(slope),math.sin(a)),
                     z-width*math.cos(a)*math.sin(slope)) for a in (0,2.0944,4.1888)]
        lo,hi=ring(p,y,radius),ring(q,h,.46*radius)
        for i in range(3):
            self.tri(lo[i-1],lo[i],hi[i],0x614b36,30)
            self.tri(lo[i-1],hi[i],hi[i-1],0x554330,30)

    def crown(self,p,y,w,h,t,color):
        # Only the small inner crown casts opaque shadows in Metal.
        rim=[(p+direction(t+j*math.pi/2)*w*.26,y+self.r.uniform(-.14,.14)*h) for j in range(4)]
        for j in range(4):
            self.tri(rim[j],rim[j-1],(p,y+.24*h),color)
            self.tri(rim[j-1],rim[j],(p,y-.24*h),0x354a27)
        # Preserve the three legacy draws so card edits do not move later trees.
        for _ in range(3):self.r.random()
        # Tangential sprays surround the core so no central planes intersect.
        for j in range(4):
            u=direction(t+j*math.pi/2)
            lean=1j*u*w*self.leaf_rng.uniform(.12,.38)
            corners=[(p-.39j*u*w+u*w*x+lean*z,y+h*z) for x,z in ((-1,-1),(1,-1),(1,1),(-1,1))]
            for k in (0,1,2,0,2,3):
                self.vertex(*corners[k],(0,0xff0000,0xffff00,0xff00)[k],28,0)

    def plant(self,p,y,height,radius,form,angle):
        u=direction(angle)
        tall=form!='shrub'
        width=min(radius,height*(.28 if form=='upright' else .49 if tall else .8))
        joint=(p+u*width*.09,y+height*(.46 if tall else .17))
        self.branch((p,y-.09),joint,.026*height)
        n=8 if tall else 4
        color={'upright':0x435933,'broad':0x60783c,'shrub':0x697b38}[form]
        for i in range(n):
            t=angle+2.4*i+self.r.uniform(-.52,.52)
            k=i/(n-1)
            q=p+direction(t)*width*.51*math.sqrt(k)
            z=y+height*(.85-k*(.43 if form=='upright' else .30 if tall else .47))
            self.branch(joint,(q,z),height*.011)
            self.crown(q,z,width*self.r.uniform(.42,.54),height*(.24 if tall else .34),t,color)
        self.records.append((form,round(p.real,3),round(p.imag,3),round(height,2)))

    def patch(self,p,r,t,shrubs):
        rand=self.r.uniform
        # Cap crown extents within the original cleared square.
        if r>2.35 and self.r.random()<.49:
            h=rand(3.1,min(6.1,r*1.72))
            self.plant(p,self.s.ground(p),h,r*.85,self.r.choice(['upright','broad']),rand(0,6.28))
        for q,y,h in shrubs:
            self.plant(q,y,h,r*.57,'shrub',rand(0,6.28))
        # Seed heads and dry blades share a prevailing lean across each clump.
        fallow=self.r.random()<.38
        count=int(r*4)
        centers=[p+t*r*complex(rand(-.73,.73),rand(-.52,.52)) for _ in range(count)]
        ground=self.s.terrain([(q.real,q.imag) for q in centers])
        for q,y in zip(centers,ground):
            if not np.isfinite(y):continue
            height=rand(.21,.89) if fallow else rand(.12,.47)
            color=self.r.choice([0xc2aa69,0x9e904c,0xab955b] if fallow else [0x708639,0x63763e,0x8b943e])
            for j in range(7):
                axis=direction(j*2.4+rand(-.2,.2))
                base=q+axis*.054
                h=height*rand(.57,1.17)
                mid=base+h*(.06+.13*axis)
                tip=base+h*(.17+.37*axis)
                a,b=(base-.024j*axis,y-.03),(base+.024j*axis,y-.03)
                c,d=(mid+.014j*axis,y+h*.63),(mid-.014j*axis,y+h*.63)
                self.tri(a,b,c,color,25,0)
                self.tri(a,c,d,color,25,0)
                self.tri(d,c,(tip,y+h),color,25,0)
                if fallow and j==0:
                    self.tri((tip-.032j*axis,y+h),(tip+.032j*axis,y+h),(tip+.08*axis,y+h+.16),0xd9c18c,25,0)

def tree_mesh(base,height,angle):
    """Use the Ofuna crown generator in east/north/elevation pack builders."""
    import struct
    class Site:
        streams=[bytearray(),bytearray()]
        pack=staticmethod(struct.Struct('<fffI').pack)
    grove=Grove(Site)
    grove.r.seed(round(angle*100000))
    grove.plant(complex(*base[:2]),base[2],height,height*.36,
                'upright' if angle<2 else 'broad',angle)
    return tuple(np.frombuffer(b,'<u4').reshape(-1,3,4) for b in Site.streams)
