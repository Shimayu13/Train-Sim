"""Ofuna–Totsuka support families. Metres along JT; placement is approximate."""
from m3_overhead import Overhead,STEEL
from m46_kasama import lattice

LINK_HEIGHT=9.30
# Use consecutive runs rather than alternating construction at every pole.
OLD=((46,152),(610,750),(810,835),(910,970),(1250,1320),
     (1580,1690),(2200,2350),(2580,2740),(3030,3240),
     (3620,3840),(4180,4340),(4650,4820),(5050,5155))


class Supports(Overhead):
    paired=True
    def mast(self,x,s,base=-.4,height=8.6,r=.156):
        if s>=5350 or r!=.156 or base!=-.4:
            return super().mast(x,s,base,height,r)
        if any(a<=s<=b for a,b in OLD):
            lattice(self,x,s,base,height)
            self.beam(x,.56,s-.18,.36,.13,s+.18,0x978b76,kind=STEEL)
            return
        super().mast(x,s,base,height,r)
        for y in (1.55,1.86):
            self.turned(x,s,[(y,.149),(y+.08,.149)],0xd4d6c9,STEEL)
        self.beam(x,1.74,s-.17,.13,.24,s-.148,0x435157,kind=STEEL)

    def portal(self,left,right,s):
        if s>=5350 or any(a<=s<=b for a,b in OLD) or right-left>25:
            return super().portal(left,right,s)
        # Welded box crossbeam with bottom chord and gusset plates.
        w=right-left
        assert w>0
        for y,d,z,c in ((7.4,.37,.095,0x89999c),(7.2,.06,.15,0x586b72),
                        (7.6,.06,.15,0xa1aeb0)):
            self.beam((left+right)/2,y,s-z,w,d,s+z,c,kind=STEEL)
        for x,side in ((left,1),(right,-1)):
            self.brace(x,6.37,x+side*1.14,7.2,s,.093)
            self.beam(x,7.4,s-.17,.34,.48,s+.17,0x60767a,kind=STEEL)

    def below(self,s,left,right,cx,rail,soffit,posts=True):
        # Low transverse member at the clamp, held from the bridge stringers.
        # End posts are outside the deck. No full-height truss through the span.
        bottom=rail-soffit
        assert bottom>6.94 and left<cx<right,(s,left,cx,right,bottom)
        for x in (left,right):
            if posts and abs(x-cx)>2.7:
                super().mast(x,s,-.4,7.30,.128)
        self.beam((left+right)/2,6.79,s-.085,right-left,.16,s+.085,0x526c76,kind=STEEL)
        for side in (-1,1):
            x=cx+side*.94
            self.beam(x,(bottom+6.86)/2,s-.08,.10,bottom-6.86,s+.08,0x657678,kind=STEEL)
            self.beam(x,bottom-.035,s-.17,.38,.08,s+.17,0x4c6269,kind=STEEL)
        print('UNDER',s,round(bottom,3),round(cx,2))

    def split(self,s,left,right,cx):
        for x in (left,cx-2.46,cx+2.46,right):
            self.mast(x,s,r=.104 if abs(x-cx)<2.5 else .156)
        self.portal(left,cx-2.46,s)
        self.portal(cx+2.46,right,s)
