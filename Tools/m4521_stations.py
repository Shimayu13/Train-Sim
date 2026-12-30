"""JO geometry in metres from Yokohama; © OpenStreetMap contributors."""
import numpy as np

# OSM 225000881 / 1172693983 and 238043557 / 365183585.
# Extend the mapped noses slightly for 301 m consists and stop tolerance.
PLATFORMS = {
    14705: [(14398,14723,1.70,7.90,4), (14346,14670,13.0,6.4,3)],
    21156: [(20850,21172,-8.10,6.4,2), (20851,21172,6.0,6.4,1)],
}

def separation(s):
    def factor(distance,flat):
        t=np.clip((flat+240-distance)/240,0,1)
        return t*t*(3-2*t)
    from m4523_tokyo import turnout, PITCH
    islands=np.array([12050,29521])
    distance=np.min(abs(s[:,None]-islands+145),axis=1)
    shinagawa=factor(abs(s-24625),200)
    return 4.3+2*PITCH*turnout(s)+12*shinagawa+8.7*factor(distance,190)+7*factor(abs(s-14510),210)

def side_platforms(stop,P,U,v):
    from north_geometry import station,strip,block,steel,cement
    for a,b,left,width,number in PLATFORMS[stop]:
        facing=1 if number==2 else -1
        x=left+width/2
        edge=x+facing*width/2
        back=x-facing*(width/2-.18)
        row=P[a:b+1]
        station(P,U,v,a,b,x,width,number)
        strip(row,x,width/2,1.10,cement,1.68)
        strip(row,x,width/2+.04,5.74,0x13878D90,.24)
        strip(row,edge-facing*.15,.14,1.112,0x0BDDD7C7,.09)
        strip(row,edge-facing*.55,.15,1.116,0xE2B747)
        strip(row,edge-facing*.91,.025,1.12,0xFAF4DF)
        strip(row,edge,.055,5.61,0x194A81,.18)
        strip(row,back,.04,2.30,steel,.09)
        strip(row,back,.04,1.78,steel,.06)
        for i in (a,b):
            block(P[i]+x*U[i]-[0,0,.58],U[i],width,.14,1.68,cement)
        for j in range(a+1,b,3):
            block(P[j]+U[j]*back+[0,0,1.1],U[j],.07,.07,1.2,steel)
        for j in range(a+6,b,12):
            c=P[j]+U[j]*x
            block(c-U[j]*facing*1.2+[0,0,1.10],U[j],.38,.4,4.42,cement)
            block(c+[0,0,5.21],U[j],width-.2,.25,.3,steel)
            block(c+U[j]*facing*1.6+[0,0,5.1],U[j],.2,3.6,.11,0x08FFF1CB)
        for j in (a+80,b-91):
            for k in range(23):
                pt=P[j]+v3(v[j])*k*.32+U[j]*x+[0,0,1.1]
                block(pt,U[j],2.4,.33,.18*(k+1),cement)
                for sign in (-1,1):
                    block(pt+U[j]*sign*1.24,U[j],.08,.33,1+.18*k,steel)
            block(P[j+15]+U[j+15]*x+[0,0,1.1],U[j+15],1.05,3,.45,steel)

def v3(v):
    return np.r_[v,0]

def shinagawa_tiles(file,P,U):
    """Reuse JT's western station fan, platforms and structures in world space."""
    import struct
    with file.open('rb') as f:
        magic,n,_,bins=struct.unpack('<4sIII',f.read(16))
        assert magic==b'KW01'
        f.seek(44*n,1)
        offsets=np.fromfile(f,'<u4',bins+1).astype(int)
        base=f.tell()
    data=np.memmap(file,'<u4','r',offset=base,shape=(offsets[-1],4))
    result={}
    # Clip at the JO side of the fan to keep the playable rails and their
    # catenary single-owned. Retain each triangle's original UV/material bits.
    for tile in range(212,225):
        tri=data[offsets[tile]:offsets[tile+1]].reshape(-1,3,4)
        xyz=tri.view('<f4')[:,:,[0,2,1]]
        mid=xyz.mean(1)
        j=np.full(len(mid),tile*100+2850)
        for _ in range(4):
            shift=(mid[:,1]-P[j,1])*U[j,0]-(mid[:,0]-P[j,0])*U[j,1]
            j=np.clip(j+np.rint(shift).astype(int),23900,25300)
        x=((xyz-P[j,None])*U[j,None]).sum(2)
        keep=(j>=24200)&(j<25100)&(x.max(1)<-2.25)&(x.min(1)>-142)
        for k in np.unique(j[keep]//100):
            result.setdefault(k,[]).append(tri[keep & (j//100==k)])
    assert all(result.get(i) for i in range(242,251))
    return result
