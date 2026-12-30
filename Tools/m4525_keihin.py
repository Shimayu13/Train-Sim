"""Join Yokohama track 4 and the northbound Keihin-Tohoku traffic spline."""
import json, struct
from pathlib import Path
import numpy as np
from m4520_alignment import smooth as smooth_track

def export(root):
    south=np.array(json.loads(Path('Local/M453/E/station.json').read_text())['routes']['JK4'])
    south=smooth_track("JK4",south)
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(south,axis=0),axis=1))]
    lead=np.stack([np.interp(np.arange(-430,0),d-d[-1],v) for v in south.T],1)
    with (root/'NorthTraffic.bin').open('rb') as f:
        tag,n=struct.unpack('<4sI',f.read(8))
        assert tag==b'NT01' and n>28610
        north=np.fromfile(f,'<f4',n*3).reshape(-1,3)[:,[0,2,1]]
    xyz=np.vstack([lead,north])
    assert abs(np.linalg.norm(np.diff(xyz,axis=0),axis=1)-1).max()<.01
    tangent=np.gradient(xyz,axis=0)
    window=np.hanning(13)
    def smooth(v):
        return np.convolve(np.pad(v,6,mode='edge'),window/window.sum(),mode='valid')
    angle=np.unwrap(np.arctan2(tangent[:,1],tangent[:,0]))
    angle=smooth(angle)
    profile=np.c_[xyz[:,:2],np.cos(angle),np.sin(angle),xyz[:,2],smooth(tangent[:,2]),angle*0,np.gradient(angle)]
    assert np.isfinite(profile).all() and abs(profile[:,5]).max()<.06
    with (root/'KeihinUp.bin').open('wb') as f:
        f.write(struct.pack('<4sIII',b'JK01',len(profile),17111,0))
        profile.astype('<f4').tofile(f)

def export_approaches(root):
    routes=json.loads(Path('Local/M453/E/station.json').read_text())['routes']
    with (root/'KeihinApproach.bin').open('wb') as f:
        for name in ('JK4','JK3'):
            p=smooth_track(name,np.array(routes[name]))
            d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
            assert d[-1]>700
            lead=np.stack([np.interp(np.arange(-700,0),d-d[-1],v) for v in p.T],1)
            lead[:,[0,2,1]].astype('<f4').tofile(f)

if __name__=='__main__':
    root=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')
    export(root)
    export_approaches(root)
