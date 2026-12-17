"""Scenic supports in track coordinates. Cable joints use the same station as the clamps."""
import math

STEEL, CERAMIC, COPPER = 19,20,21

class Overhead:
    def __init__(self,point,quad,beam,columns):
        self.point,self.quad,self.beam,self.columns=point,quad,beam,columns

    def turned(self,x,s,profile,color,kind,n=8):
        rings=[]
        for h,r in profile:
            rings.append([self.point(x+r*math.cos(i*math.tau/n),h,s+r*math.sin(i*math.tau/n)) for i in range(n)])
        for a,b in zip(rings,rings[1:]):
            for i in range(n):
                self.quad(a[i-1],a[i],b[i],b[i-1],color,kind)

    def mast(self,x,s,base=-.4,height=8.6,r=.156):
        self.columns.append((x,base+height/2,s-r,2*r,height,s+r))
        tip=base+height
        self.turned(x,s,[(base,r),(tip,.68*r),(tip+.02,0)],0x99958b,11,10)
        self.beam(x,base+.36,s-.23,.46,.72,s+.23,0xaaa89f,kind=11)
        for h in (base+.76,tip-1.1,tip-.29):
            radius=r*(1.05-.32*(h-base)/height)
            self.turned(x,s,[(h,radius),(h+.064,radius)],0x566064,STEEL)

    def brace(self,x,y,u,v,s,width=.047):
        scale=width*.5/math.hypot(u-x,v-y)
        a,b=(v-y)*scale,(x-u)*scale
        p=self.point
        self.quad(p(x-a,y-b,s),p(x+a,y+b,s),p(u+a,v+b,s),p(u-a,v-b,s),0x677274,STEEL)

    def portal(self,left,right,s):
        count=max(2,2*round((right-left)/2.6))
        step=(right-left)/count
        for h in (7.2,7.88):
            self.beam((left+right)/2,h,s-.105,right-left,.085,s+.105,0x68747a,kind=STEEL)
        for j in range(count):
            x=left+step*j
            a,b=(7.2,7.88) if j%2 else (7.88,7.2)
            for z in (s-.103,s+.103):
                self.brace(x,a,x+step,b,z,.063)
            if j%2==0:
                self.beam(x,7.54,s-.11,.067,.68,s+.11,0x737d80,kind=STEEL)
        for x,sign in ((left,1),(right,-1)):
            self.brace(x,6.22,x+sign*1.23,7.2,s,.097)

    def suspension(self,x,y,s,side,top):
        # x,y is the exact wire position, including stagger and track elevation.
        m=y+.94
        ax=x-side*.84
        if top>m+.38:
            self.turned(x,s,[(m,.033),(top,.033)],0x424948,STEEL,6)
            ribs=[(top-.344,.035)]
            for j in range(4):
                h=top-.33+.068*j
                ribs.extend([(h,.098),(h+.043,.035)])
            self.turned(x,s,ribs,0xd6dbce,CERAMIC,6)
        else:
            self.beam(x,(m+top)/2,s-.05,.09,abs(top-m)+.055,s+.05,0x515858,kind=STEEL)
        def bar(a,b,h,depth):
            self.beam((a+b)/2,h,s-.033,abs(b-a),depth,s+.033,0x586369,kind=STEEL)
        bar(ax,x+side*.13,m,.057)
        self.beam(ax,m-.395,s-.03,.048,.79,s+.03,0x535c5e,kind=STEEL)
        self.brace(ax,y+.23,x-side*.1,m,s)
        bar(ax,x-side*.22,y+.15,.044)
        self.brace(x-side*.22,y+.15,x,y,s,.035)
        self.beam(x,y+.019,s-.058,.063,.05,s+.058,0x473929,kind=COPPER)
