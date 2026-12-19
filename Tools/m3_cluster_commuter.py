"""Pack the studio exports into a reusable per-car mesh library."""
from pathlib import Path
import numpy as np
import ctypes
from m3_commuter import PROFILES

root=Path('Local/M3/Passing')
visible=ctypes.CDLL(str(root/'visible.dylib')).exterior
visible.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_void_p]
visible.restype=None
stock={}
for series,(centres,green,cabs) in PROFILES.items():
    cabs={i+1 for i in cabs}
    for i in range(1,len(centres)+1):
        raw=np.fromfile(root/series/f'{i:02}.raw','<u4').reshape(-1,4)
        xyz=raw.view('<f4')[:,:3]
        h=xyz[:,1]
        band=np.zeros(len(raw),bool)
        # Weld within each material. Retain tighter sampling at the cab ends.
        step=np.where((abs(xyz[:,2])>8.8)&(i in cabs),.032,.078)
        # Preserve thin enamel trim and glazing around the cab. Underfloor
        # equipment and the end bulkheads can still use the coarse grid.
        skin=(abs(xyz[:,2])>9.25)&(xyz[:,1]>1.14)&(i in cabs)
        step[skin]=.012 if i in cabs else .024
        x,y,z=np.rint(xyz.T/step).astype('i8')
        wall=abs(xyz[:,0])>1.34
        x[wall]=np.rint(xyz[wall,0]*500)
        # Keep actual heights, including shared seams on the Green Cars.
        y[band]=np.rint(h[band]*60)
        for j,boundary in enumerate((1.39,1.635,1.766,2.046,2.673,3.007,3.165)):
            y[band&(abs(h-boundary)<.0005)]=300+j
        key=(raw[:,3].astype('i8')<<32)+x*1000000+y*2000+z
        _,ids,inv=np.unique(key,return_index=True,return_inverse=True)
        faces=inv.reshape(-1,3)
        a,b,c=faces.T
        faces=faces[(a!=b)&(b!=c)&(a!=c)]
        _,keep=np.unique(np.sort(faces,axis=1),axis=0,return_index=True)
        faces=faces[np.sort(keep)]
        data=raw[ids[faces]].reshape(-1,4)
        keep=np.zeros(len(data)//3,'u1')
        visible(data.ctypes.data,len(keep),keep.ctypes.data)
        # Cover sub-pixel bevels between adjacent visible cab triangles.
        if i in cabs:
            adjacent=np.zeros(len(ids),bool)
            adjacent[faces[keep!=0]]=True
            keep|=(adjacent[faces]&skin[ids[faces]]).any(axis=1)
        data=data.reshape(-1,3,4)[(keep!=0)|(data[::3,3]>>24==8)].reshape(-1,4)
        stock[f'{series}:{i:02}']=data
        print(series,i,len(data)//3,flush=True)
np.savez_compressed(Path(__file__).with_name('passing_stock_commuter.npz'),**stock)
