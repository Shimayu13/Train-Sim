"""Shinagawa JO fan. Chainage in JO metres from Yokohama, positive east.
OSM ways 249320372..374, 249319602..603, 853189598/601; PLATEAU Minato.
"""
import numpy as np
from north_geometry import block, strip, track, station, gantry, steel, cement

# station start, end, west edge, east edge, served roads
ISLANDS = [
    (24474,24798,1.7,10.2,(13,14)),
    (24524,24845,18.0,24.0,(15,)),
    (24519,24984,31.0,40.6,(21,22)),
    (24517,24985,48.8,58.4,(23,24)),
]

def ease(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)

def signs(c,u,v,number):
    block(c,u,1.3,.14,.91,0x102133)
    block(c+[0,0,.91],u,.055,.07,.46,steel)
    for digit,offset in zip(str(number),((-.29,.29) if number>=10 else (0,))):
        for k in {'0':'abcdef','6':'acdefg','7':'abc','8':'abcdefg','9':'abcdfg','1':'bc','2':'abdeg','3':'abcdg','4':'bcfg','5':'acdfg'}[digit]:
            x,z={'a':(0,.72),'b':(.17,.59),'c':(.17,.31),'d':(0,.17),
                 'e':(-.17,.31),'f':(-.17,.59),'g':(0,.45)}[k]
            block(c+u*(offset+x)-v*.08+[0,0,z],u,.39 if not x else .065,.025,.064 if not x else .3,0x08F5F8FC)

def platforms(P,U,v):
    for a,b,west,east,labels in ISLANDS:
        x=(west+east)/2
        w=east-west
        row=P[a:b+1]
        station(P,U,v,a,b,x,w,None)
        strip(row,x,w/2,1.1,cement,1.7)
        strip(row,x,w/2+.05,5.85,0x137B848A,.28)
        strip(row,x,w/2-.12,5.54,0x13CED0C9,.09)
        for j in (a,b):
            block(P[j]+x*U[j]-[0,0,.6],U[j],w,.16,1.7,cement)
        for sign,label in zip((-1,1),labels):
            edge=x+sign*w/2
            strip(row,edge-sign*.15,.14,1.116,0x0BDDDACF,.08)
            strip(row,edge-sign*.53,.145,1.118,0xE5B547)
            strip(row,edge-sign*.87,.026,1.121,0xFBFAEA)
            trim=0x174B81 if label>=13 else 0xD66C26
            strip(row,edge,.06,5.66,trim,.18)
            strip(row,edge-sign*1.3,.08,5.24,0x08FFF5DE,.07)
            for j in range(a+10,b-5,39):
                signs(P[j]+U[j]*(edge-sign*1.45)+[0,0,3.98],U[j],np.r_[v[j],0],label)
        if labels==(15,):
            strip(row,east-.15,.1,2.5,steel,1.42)
        for j in range(a+5,b,10):
            c=P[j]+x*U[j]
            block(c+[0,0,5.22],U[j],w-.15,.25,.31,steel)
            if any(0<=j-start<14 for start in [24556,24608,24678]):continue
            block(c+[0,0,1.1],U[j],.47,.55,4.25,0x13C6CBCB)
            block(c+[0,0,1.11],U[j],.55,.61,.82,trim)
            if (j-a)%30==5:
                block(c+np.r_[v[j],0]*2+[0,0,1.12],U[j],1.15,2.9,.44,steel)
        for j in (24556,24608,24678):
            if j<a+5:continue
            for k in range(34):
                c=P[j]+np.r_[v[j],0]*k*.32+U[j]*x+[0,0,1.1]
                block(c,U[j],2.7,.34,.18*(k+1),cement)
                for side in (-1,1):
                    block(c+side*U[j]*1.38,U[j],.1,.34,1+.18*k,steel)
    # South concourse, central east-west passage and north gates. Split the
    # underside into short spans so that the beams follow the curved track.
    for start,end,height in [(24536,24597,12),(24597,24654,16),(24662,24702,11)]:
        row=P[start:end+1]
        strip(row,17,58,height,0x13B5B9BA,height-7.75)
        strip(row,17,58,7.75,0x13494C50)
        for j in range(start+1,end,5):
            block(P[j]+U[j]*17+[0,0,7.32],U[j],116,.46,.45,steel)
            for x in (-3,3,10,18):
                block(P[j]+U[j]*x+[0,0,7.2],U[j],1.65,.22,.12,0x08FFF3D1)
        for j in (start,end):
            f=np.r_[v[j],0]*(-1 if j==start else 1)
            c=P[j]+17*U[j]+f*.12
            block(c+[0,0,7.75],U[j],116,.3,height-7.75,0x13C5C8CA)
            block(c+f*.2+[0,0,8.7],U[j],116,.15,1.92,0x13374657)
            for x in range(-57,58,3):
                block(c+U[j]*x+f*.3+[0,0,8.7],U[j],.13,.2,1.93,steel)

def fan(P,U,gap,fast,l,r):
    ids=np.arange(l,r+1)
    row=P[ids]
    # 14 diverges from the down road at the southern throat.
    branch=np.clip(np.minimum((ids-24309)/155,(24906-ids)/106),0,1)
    k=(ids>=24309)&(ids<=24906)
    middle=gap[ids]-4.4*ease(branch)
    if k.sum()>1:
        track(row[k]+U[ids[k]]*middle[k,None],True,chainage=ids[k])
    # Outer pair and centre passing tracks of the Shinkansen station.
    # The four roads fan out from the exact final pair of deck vertices.
    from north_geometry import side
    uv=side(fast[24199:24202])[1]
    amount=ease((ids-24200)/310)
    for sign in (-1,1):
        anchor=fast[24200]+sign*uv*2.2
        initial=(anchor-P[24200])@U[24200]
        inner=42.3 if sign<0 else 47.1
        outer=29.3 if sign<0 else 60.1
        path=row+U[ids]*(initial+(inner-initial)*amount)[:,None]
        path[:,2]+=1.7*(1-amount)
        if l==24200:path[0]=anchor
        track(path,True,standard=True,chainage=ids)
        divergence=ease((ids-24315)/195)
        k=ids>=24315
        if k.sum()>1:
            track((path+U[ids]*((outer-inner)*divergence)[:,None])[k],True,standard=True,chainage=ids[k])
    strip(row,30.5,32.5,-.49,0x0A756B60)
    for j in range(l+(24-l)%40,r,40):
        wires=[0,gap[j]]
        if 24345<j<24870:wires.append(middle[j-l])
        # No mast fits between tracks 12 and 13. Span both corridors.
        if j>=24890:
            gantry(P,U,j,sorted(wires),-2.0,25.9)
        else:
            block(P[j]+U[j]*11.9+[0,0,6.48],U[j],28,.24,.34,steel)
            block(P[j]+U[j]*25.9-[0,0,.52],U[j],.26,.26,7.34,steel)
            for x in wires:
                block(P[j]+U[j]*x+[0,0,5.1],U[j],.065,.065,1.4,steel)
        if j>=24520:gantry(P,U,j,[29.3,42.3,47.1,60.1],26.8,62.5)
