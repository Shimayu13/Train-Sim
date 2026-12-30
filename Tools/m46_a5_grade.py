"""Higashi-Totsuka inter-track retaining section. Coordinates in metres."""
import json
from pathlib import Path
import numpy as np
from m4520_alignment import smooth

def grade_faces(t):
    root=Path('Local/M453')
    yd=smooth('YD',np.array(json.loads((root/'C/scene.json').read_text())['tracks']['YD']))
    r=t[(t[:,0]>=9200)&(t[:,0]<=9630)]
    # Project JO down onto JT normals instead of equating the two chainages.
    normal=r[:,[4,3]]*[1,-1]
    offset=yd[None,:650,:2]-r[:,None,1:3]
    along=(offset*r[:,None,3:5]).sum(2)
    j=np.clip((along<0).sum(1)-1,0,648)
    a=along[np.arange(len(j)),j]
    f=np.clip(-a/(along[np.arange(len(j)),j+1]-a),0,1)
    low=yd[j]+f[:,None]*(yd[j+1]-yd[j])
    gap=((r[:,1:3]-low[:,:2])*normal).sum(1)
    rise=r[:,5]-low[:,2]
    assert gap.min()>7 and rise.min()>.85
    print('A5 grade',gap.min(),rise.min(),rise.max())
    s=np.arange(len(r))
    fade=np.clip(np.minimum(s,s[-1]-s)/24,0,1)
    top=r[:,5]-.29-(1-fade)*(rise+.85)
    foot=low[:,2]-.48-(1-fade)*1.0
    faces=[]
    def point(x,h):
        return np.column_stack((r[:,1:3]+normal*np.broadcast_to(x,s.shape)[:,None],h))
    def strip(p,q,color,idx=s[:-1]):
        v=np.stack((p[idx],q[idx],q[idx+1],p[idx+1]),1)
        out=np.empty((len(idx),2,3,4),'<u4')
        out.view('<f4')[:,:,:,:3]=v[:,[[0,1,2],[0,2,3]]][:,:,:,[0,2,1]]
        out[:,:,:,3]=np.broadcast_to(color,s.shape)[idx,None,None]
        faces.append(out.reshape(-1,3,4))
    # Lower maintenance verge, recessed gutter, battered concrete, coping and shoulder.
    tones=np.array([0x8b8980,0x84837d,0x908e85,0x878781])[s//9%4]
    profile=[(-gap+1.70,foot-.03),(-4.08,foot-.1),(-4.04,foot+.03),
             (-3.95,foot+.03),(-3.95,foot-.12),(-3.69,foot-.12),
             (-3.69,foot+.05),(-3.46,foot+.05),(-3.43,foot+.21),
             (-3.23,top-.17),(-3.30,top-.17),(-3.30,top),(-2.89,top),
             (-2.89,top-.18),(-1.70,r[:,5]-.46-(1-fade)*1.0)]
    for a,b,c in zip(profile,profile[1:],[0x665f52,0x77746c,0x99988e,0x58554c,
            0x393b37,0x615e54,0x918e82,0x5a594f,tones,0x524f46,0x939285,
            0xb2afa1,0x737065,0x645e56]):
        strip(point(*a),point(*b),c)
    # Expansion joints and drainage outlets on the exposed side.
    for i in range(27,404,3):
        def panel(z0,z1,w,c):
            def at(z):
                u=z/(top-foot-.38)
                return point(-3.445+.20*u,foot+.21+z)
            p,q=at(z0),at(z1)
            for v in (p,q):v[i+1]=v[i]+(v[i+1]-v[i])*w
            strip(p,q,c,np.array([i]))
        if i%9==0:panel(s*0,top-foot-.38,.038,0x514f48)
        else:
            panel(.04,.30,.105,0x716f63)
            panel(.30,.39,.105,0x363631)
    # Continuous twin rails, with uprights terminating on the coping.
    def box(x,w,z,h,idx):
        ring=[point(x+dx,top+dz) for dx,dz in [(0,0),(0,h),(w,h),(w,0)]]
        for p,q in zip(ring,ring[1:]+ring[:1]):strip(p,q,0x999e99,idx)
    for z in (.5,.99):box(-3.14,.05,z,.05,s[24:406])
    for i in range(24,407,2):
        base=point(-3.13,top)
        across=normal[i]*.055
        step=r[i,3:5]*.055
        p=base.copy()
        for d in (step,across,-step,-across):
            p[i+1]=p[i]+np.r_[d,0]
            strip(p,p+[0,0,1.01],0x818782,np.array([i]))
            p[i]=p[i+1]
    out=np.concatenate(faces)
    assert np.isfinite(out.view('<f4')[:,:,:3]).all()
    return out

if __name__=='__main__':
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from m46_buildings import stage_pack
    from m453_quality import audit
    stage=Path('Local/M46/A5Grade')
    stage.mkdir(exist_ok=True)
    stage_pack(grade_faces(np.loadtxt('Local/M453/tokaido.csv',delimiter=',',skiprows=1)),
               stage,last_bin=96)
    audit(stage)
