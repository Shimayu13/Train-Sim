"""Sobu underground station, OSM 759432999/759433000, 1352284904/5.
Distances relative to Yokohama, positive to the right of track 4.
"""
import numpy as np
from north_geometry import station, strip, track, block, steel, cement
from m4522_shinagawa import signs

START, END = 31133, 31463
PITCH = 10.2

def turnout(s):
    t=np.clip(np.minimum(s-30973,31623-s)/160,0,1)
    return t*t*(3-2*t)

def throat(P,U,gap,a,b):
    i=np.arange(max(a,30973),min(b,31623)+1)
    if len(i)<2:return
    inner=PITCH*turnout(i)
    for x in (inner,gap[i]-inner):
        track(P[i]+U[i]*x[:,None],True,chainage=i)

def platforms(P,U,v):
    row=P[START:END+1]
    w=PITCH-3.4
    for x,labels in [(5.1,(4,3)),(19.6,(2,1))]:
        station(P,U,v,START,END,x,w,None)
        strip(row,x,w/2,1.10,cement,1.65)
        strip(row,x,w/2,5.65,0x13DCDDD7,.26)
        for j in (START,END):
            block(P[j]+U[j]*x-[0,0,.55],U[j],w,.15,1.65,cement)
        for sign,label in zip((-1,1),labels):
            edge=x+sign*w/2
            strip(row,edge-sign*.16,.15,1.114,0x0BDCDAD2,.09)
            strip(row,edge-sign*.56,.14,1.12,0xEBB740)
            strip(row,edge-sign*.94,.025,1.121,0xFAF5EB)
            strip(row,edge,.05,5.45,0x13447994,.22)
            strip(row,edge-sign*.8,.09,5.3,0x08FFF3D6,.11)
            for j in range(START+8,END,36):
                signs(P[j]+U[j]*(edge-sign*1.18)+[0,0,4.02],U[j],np.r_[v[j],0],label)
        for j in range(START+4,END,9):
            c=P[j]+U[j]*x
            block(c+[0,0,5.18],U[j],w-.2,.32,.21,steel)
            if 28<=(j-START)%110<44:continue
            block(c+[0,0,1.1],U[j],.7,.68,4.1,0x13D2CBC0)
            block(c+[0,0,1.11],U[j],.74,.72,.92,0x13345172)
        for start in (START+29,START+139,START+249):
            for step in range(26):
                j=start+step//3
                block(P[j]+U[j]*x+np.r_[v[j],0]*(step%3)/3+[0,0,1.1],
                      U[j],2.45,.34,.162*(step+1),0x0BA8A6A2)
