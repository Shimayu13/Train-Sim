"""Yokohama joins and OSM bridge approaches. Distances from the JT pack seam."""
from pathlib import Path
import numpy as np
import json

def join(routes,main,right):
    root=Path('Local/M453')
    anchors=json.loads((root/'E/station.json').read_text())['routes']
    for key,a,p,x in routes:
        if a:continue
        if key.startswith('JK'):
            last=np.array(anchors['JK4' if key=='JK+' else 'JK3'][-2:])
        else:
            last=np.loadtxt(root/'D'/('YU.csv' if key=='JO+' else 'YD.csv'),delimiter=',')[-2:,1:]
        # The two JK end tangents converge; use the pair's common bearing.
        tangent=last[-1]-last[-2]
        if key.startswith('JK'):
            tangent=np.mean([np.subtract(*anchors[k][-2:][::-1]) for k in ('JK4','JK3')],axis=0)
        d=np.arange(100)[:,None]
        w=d/99
        p[:100]+=(last[-1]+d*tangent-p[:100])*(1-w)**2*(1+2*w)
        x[:100]=((p[:100]-main[:100])*right[:100]).sum(1)
        assert np.linalg.norm(p[0]-last[-1])<.001

def ramp(j,a,b,c,d,height):
    # Parabolic vertical curves either side of constant grade.
    def rise(t):
        t=np.clip(t,0,1)
        return (t*t-np.maximum(t-.15,0)**2-np.maximum(t-.85,0)**2)/.255
    return height*rise((j-a)/(b-a))*rise((d-j)/(d-c))

def supports(piers,main,td,routes,right,block,cement):
    # Test both sides of each pier against the actual tracks, including JO.
    lines=[(0,main),(0,td)]+[(a,p) for _,a,p,_ in routes]
    for point,u,height,j,x in piers:
        paths=np.vstack([p[max(0,j-a-18):j-a+19] for a,p in lines if a<=j<a+len(p)])
        def clear(base):
            return np.min(np.linalg.norm(paths[:,:2]-base[:2],axis=1))>3.25
        if clear(point):
            block(point-[0,0,height+1],u,1.3,1.5,height-.53,cement)
        elif height>=10:
            feet=[]
            for sign in (-1,1):
                for dx in np.arange(3.5,42,.5):
                    base=point+right[j]*sign*dx
                    if clear(base):
                        feet.append((base,dx))
                        break
            if len(feet)!=2:continue
            for base,_ in feet:block(base-[0,0,height+1],right[j],1.4,1.6,height-1.3,cement)
            block((feet[0][0]+feet[1][0])/2-[0,0,2.3],right[j],sum(d for _,d in feet)+1.5,1.7,.8,cement)

def tsurumi(main,right,td,routes,strip,block,boxes,cement,freight=()):
    span=slice(7578,7707)
    strip(main[span],0,300,-6,0x1a498795)
    for end,sign in [(7578,1),(7706,-1)]:
        bank=main[end+sign*np.arange(14)].copy()
        bank[:,2]-=np.linspace(1.12,6.1,len(bank))
        strip(bank,0,300,0,0x028d985c)
    # Independent plate girders and bearings below each running line.
    from north_geometry import side
    from m453_sources import arc,interp
    decks=[main[span],td[span]]+[p[span] for _,a,p,_ in routes if a==0]
    for path in freight:
        d=arc(path)
        decks.append(interp(np.linspace(0,d[-1],129),d,path))
    for deck in decks:
        axis=side(deck)
        strip(deck,0,1.93,-.5,0x13556f69,1.35)
        for x in (-1.68,1.68):
            strip(deck,x,.19,-1.81,0x13485553,.13)
            boxes(deck[::4]+axis[::4]*x-[0,0,1.82],axis[::4],.56,.12,1.28,0x13658077)
        for k in range(0,len(deck),32):
            block(deck[k]-[0,0,7],axis[k],2.45,2.1,4.45,cement)
            block(deck[k]-[0,0,2.55],axis[k],3.73,2.48,.56,cement)
            for x in (-1.4,1.4):
                block(deck[k]+axis[k]*x-[0,0,2],axis[k],.55,.68,.18,0x13445551)

def depot(goods,U,idx):
    """Approximate Shin-Tsurumi fan; short roads split from their neighbours."""
    from north_geometry import block,strip,track,gantry,steel,cement
    rows=[]
    for n in range(8):
        lead=10000+n*128
        tail=12600-n*128
        ids=idx[(idx>=lead)&(idx<=tail)]
        if len(ids)<2:continue
        x=2.13+4.65*n+4.65*ramp(ids,lead,lead+124,tail-124,tail,1)
        row=goods[ids]-U[ids]*x[:,None]
        track(row,True,chainage=ids)
        rows.append((ids,x))
    for j in range(idx[0]+(24-idx[0])%40,idx[-1],40):
        group=sorted(-np.interp(j,ids,x) for ids,x in rows if ids[0]<=j<=ids[-1])
        group=[x for x in group if x<-5.95]
        if group:gantry(goods,U,j,group,group[0]-2.45,-5.45)
    for i in (11150,11250,11350):
        if not idx[0]<=i<idx[-1]:continue
        u=U[i]
        c=goods[i]-u*44
        block(c-[0,0,.45],u,6.5,62,5.8,0xbabdbd)
        block(c+[0,0,5.35],u,7.2,63,.32,steel)
        for side in (-1,1):
            block(c+side*u*3.27+[0,0,3.1],u,.12,59,1.35,0x13485862)
    for i,n in [(11065,2),(11236,4),(11450,5),(11478,5),(11540,3),(11640,6),(11820,4)]:
        if not idx[0]<=i<idx[-1]:continue
        u=U[i]
        f=u[[1,0,2]]*[-1,1,0]
        c=goods[i]-u*(2.13+4.65*(n+1))
        block(c+[0,0,.52],u,2.84,18.4,3.04,0x13356089)
        block(c+[0,0,3.56],u,2.7,18.1,.19,steel)
        block(c+[0,0,1.45],u,2.88,18.42,.38,0xe0dcce)
        for sign in (-1,1):
            block(c+sign*f*5.7,u,2.55,3.8,.78,0x13282e32)
            block(c+sign*f*9.23+[0,0,2.04],u,2.48,.1,1.06,0x13243341)
            for dx in (-1,1):
                block(c+sign*f*8+dx*u*1.43+[0,0,2.04],u,.06,1.55,1.06,0x13243341)
