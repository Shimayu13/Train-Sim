"""Probe the rendered A4 road decks from each rail centreline."""
from m46_spacing import *
from m46_a4 import transition

def clearance(folder):
    _,data,table=read(folder/files[0])
    tracks=json.load(open('Local/M453/corridor.json'))['tracks']
    c=Corridor()
    for key,v in tracks.items():
        r=smooth(key,np.array(v))
        if key=='YD':r=transition(r)
        c.move(r[:,:2])
        for m in (5375,5704,6529,6807,7969,8825):
            i=m//100
            f=data[table[0,i-1]:table[0,i+2]].view('<u4').reshape(-1,3,4)
            code=0x1d666868 if m==6807 else {5704:0x709b52,6529:0xc4c6bc}.get(m,0x626971)
            v=f[f[:,0,3]==code].view('<f4')[:,:,:3].astype(float)
            v=v[np.ptp(v[:,:,1],axis=1)<.001]
            hits=[]
            for j in range(max(0,m-5350-48),m-5350+48):
                p=v[:,:,[0,2]]-r[j,:2]
                b=np.roll(p,-1,axis=1)
                d=p[:,:,0]*b[:,:,1]-p[:,:,1]*b[:,:,0]
                h=v[(d.min(1)>=0)|(d.max(1)<=0),0,1]
                if len(h):hits.append((j+5350,h.min()-r[j,2]))
            if m==5704 and key=='YD':
                assert not hits
                continue
            assert hits,(m,key)
            low=min(x for j,x in hits)
            assert 6.7<low<9.2,(key,m,low)
            print(key,m,hits[0][0],hits[-1][0],round(low,2))

if __name__=='__main__':
    folder=stage.with_name('Roads')
    clearance(folder if (folder/files[0]).exists() else res)
