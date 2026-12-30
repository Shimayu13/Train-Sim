"""Shinagawa west side. All offsets are relative to JT 6, in metres.
OSM ways 249319604/589/601 and 249320375/376/372, 1165431435,
857753510, 1527862962..67. The north throat interpolates to the yard.
"""
import numpy as np
from north_geometry import block,strip,track,station,cement,steel,gantry
from m4522_shinagawa import signs,ease

# 1 is single-sided; 3/4 and 5/6 share islands across different lines.
COMMUTER={'JY+':-46.5,'JY-':-32.2,'JK+':-15.8,'JK-':-12.0}
YARD=(13.85,25.45,31.95,51.2)

def roads(down):
    s=np.arange(len(down))
    branch=10*ease((s-21408)/143)
    seven=4*ease((s-21497)/110)
    eight=branch+5*ease((s-21551)/62)
    nine=branch+9*ease((s-21485)/125)
    eleven=down-12*ease((s-21503)/118)
    ten=eleven-4.2*ease((s-21582)/74)
    curves={}
    for label,x in enumerate((seven,eight,nine,ten),7):
        curves[label]=x.copy()
    curves[11]=down-(down-eleven)*(1-ease((s-21955)/185))
    # Independent OSM centre offsets at 40 m intervals projected onto
    # track 6. Ways 1527862966/1551483372/601848633 and 1527862965/168949057.
    # Round the survey chord joins and preserve the turnout and yard tangents.
    samples=np.arange(21600,21961,40)
    window=np.hanning(65)
    for label,values in [
        (10,[25.6,29.8,33.5,36.5,38.2,40.7,43.6,46.5,51.2,54.8]),
        (11,[31.4,35.1,38.2,41.1,43.7,47.1,50,52.8,56.2,58.3])]:
        target=np.interp(s,samples,values)
        target=np.convolve(target,window/window.sum(),'same')
        if label==10:
            weight=ease((s-21588)/78)

        else:
            weight=ease((s-21545)/115)*(1-ease((s-21825)/255))
        curves[label]+=weight*(target-curves[label])
    # Track 10 leaves the corrected road 11. Keep a single common toe.
    diverge=ease((s-21582)/76)
    curves[10]=curves[11]+diverge*(curves[10]-curves[11])
    # North ends of 168949021, 601848632, 502698983 and 601848633.
    # Preserve the northbound tangent into the Hermite yard leads.
    for k,values in enumerate(([4,4,4,6.1,10.4],[15,15.5,16,18.7,21.2],
                               [19,19.5,20,23.5,27.6],[38,40.7,42.4,44.8,47.8]),7):
        end=YARD[k-7]
        ref=np.interp(s,[21757,21800,21825,21855,21893,21920,21960],
                      [*values,end,end+40*(end-values[-1])/27])
        win=np.hanning(37)
        ref=np.convolve(ref,win/win.sum(),'same')
        curves[k]+=ease((s-21780)/45)*(ref-curves[k])
    curves[12]=down
    assert curves[10][21582]==curves[11][21582]
    assert min((curves[11]-curves[10])[21658:21921])>3.65
    return curves

def island(P,U,v,a,b,left,right,labels):
    ids=np.arange(a,b+1)
    row=P[ids]
    center=(left+right)/2
    width=right-left
    assert width[ids].min()>4.2,(labels,width[ids].min())
    c=center[ids,None]
    w=width[ids,None]/2
    strip(row,c,w,1.10,cement,1.75)
    strip(row,c,w,5.77,0x138C9293,.28)
    for j in (a,b):
        block(P[j]+U[j]*center[j]-[0,0,.65],U[j],width[j],.14,1.75,cement)
    for sign,label in zip((-1,1),labels):
        if label is None:
            strip(row,c+sign*(w-.12),.06,2.31,steel,1.21)
            continue
        edge=c+sign*w
        trim={1:0x84BB34,3:0x84BB34,4:0x00A8DC,5:0x00A8DC}.get(label,0xDC711B)
        strip(row,edge-sign*.16,.15,1.117,0x0BDCDDD8,.12)
        strip(row,edge-sign*.55,.14,1.12,0xE3B341)
        strip(row,edge-sign*.92,.023,1.125,0xF9FAED)
        strip(row,edge,.06,5.59,trim,.21)
        strip(row,edge-sign*.83,.08,5.31,0x08FFF6D8,.09)
        for j in range(a+8,b-3,36):
            at=P[j]+U[j]*(center[j]+sign*(width[j]/2-1.45))
            signs(at+[0,0,4.02],U[j],np.r_[v[j],0],label)
    stairs=[j for j in (21667,21731,21802) if a+5<j<b-13]
    for j in range(a+4,b,10):
        base=P[j]+U[j]*center[j]
        block(base+[0,0,5.16],U[j],width[j]-.24,.26,.34,steel)
        if any(-2<j-k<13 for k in stairs):continue
        block(base+[0,0,1.1],U[j],.56,.6,4.08,0x13C9CBC9)
        block(base+[0,0,1.11],U[j],.6,.64,.91,trim)
    for j in stairs:
        for k in range(34):
            i=j+k//3
            pt=P[i]+U[i]*center[i]+np.r_[v[i],0]*(k%3)/3
            block(pt+[0,0,1.1],U[i],2.52,.34,.18*(k+1),cement)
            for sign in (-1,1):
                block(pt+U[i]*sign*1.28+[0,0,1.1],U[i],.085,.34,1+.18*k,steel)
    # The waiting group generator uses constant platform width.
    if np.ptp(center[ids])<.01:
        station(P,U,v,a,b,float(center[a]),float(width[a]),None)

def build(P,U,v,down):
    r=roads(down)
    for label,start in [(7,21497),(8,21408),(9,21485),(10,21582),(11,21503)]:
        j=np.arange(start,21921 if label<11 else 22141)
        track(P[j]+U[j]*r[label][j,None],True,chainage=j)
    # Crossover from the terminal approach to 7.
    j=np.arange(21517,21587)
    from m4527_corridor import turnout
    dx=turnout(r[8],r[7],j[0],j[-1])
    track(P[j]+U[j]*dx[:,None],True,chainage=j)
    zero=np.zeros(len(P))
    island(P,U,v,21586,21821,zero-54.6,zero-48.2,(None,1))
    island(P,U,v,21600,21835,zero-30.5,zero-17.5,(3,4))
    island(P,U,v,21590,21920,zero-10.3,zero-1.7,(5,6))
    for label,a,b in [(7,21590,21920),(9,21590,21920),(11,21625,21955)]:
        island(P,U,v,a,b,r[label]+1.7,r[label+1]-(1.94 if label==11 else 1.7),(label,label+1))
    for j in range(21424,21590,40):
        wires=[0,down[j]]
        for k in range(7,12):
            if min(abs(r[k][j]-x) for x in wires)>1:wires.append(r[k][j])
        gantry(P,U,j,sorted(wires),-2.4,down[j]+2.2)
    for a,b,h in [(21660,21712,12),(21712,21762,16),(21776,21822,11)]:
        row=P[a:b+1]
        strip(row,-2,57,h,0x13B5B9BA,h-7.75)
        strip(row,-2,57,7.75,0x13494C50)
        for j in range(a+1,b,5):
            block(P[j]-U[j]*2+[0,0,7.32],U[j],114,.45,.45,steel)
        for j in (a,b):
            front=P[j]-U[j]*2
            block(front+[0,0,7.75],U[j],114,.32,h-7.75,0x13C3C5C3)
            block(front+[0,0,8.6],U[j],114,.46,1.9,0x13344755)
            for x in range(-56,57,3):
                block(front+U[j]*x+[0,0,8.6],U[j],.13,.52,1.94,steel)
