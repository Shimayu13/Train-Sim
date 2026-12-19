"""Pack the studio exports into a reusable per-car mesh library."""
from pathlib import Path
import numpy as np
import ctypes
from m3_stock import IMPORTED
from m3_stock_finish import align_shell

root=Path('Local/M3/Passing')
visible=ctypes.CDLL(str(root/'visible.dylib')).exterior
visible.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_void_p]
visible.restype=None
stock={}
for series in IMPORTED:
    for i in range(1,16):
        raw=np.fromfile(root/series/f'{i:02}.raw','<u4').reshape(-1,4)
        # Also migrate raw streams produced before Emerald tint was classified.
        raw[raw[:,3]==0x0d839f9f,3]=0x0e324a4e
        xyz=raw.view('<f4')[:,:3]
        # Preserve the two waist paint boundaries through welding. The
        # studio E233 has a separate narrow orange strip at the eaves.
        tint=raw[:,3]
        # E231 cab materials use the alternate .002 palette.
        if series=="231":
            tint[tint==0x0d773e]=0x1f8341
            tint[tint==0xd47112]=0xe76b1d
        x0,h,z0=xyz.T
        tint[(tint==0xe76b1d)&(h>2.9)&(abs(x0)>1.36)]=0x1f8341
        band=(tint==0x1f8341)|(tint==0xe76b1d)
        # Keep the paint film clear of the steel even around the curved nose.
        side=band&(abs(x0)>1.36)
        x0[side]+=np.sign(x0[side])*.0015
        nose=band&(abs(z0)>9.48)&(abs(x0)<1.36)&(i in (1,10,11,15))&(h<1.8)
        z0[nose]+=np.sign(z0[nose])*.002
        # Weld within each material. Retain tighter sampling at the cab ends.
        step=np.where((abs(xyz[:,2])>8.8)&(i in (1,10,11,15)),.032,.078)
        # Preserve thin enamel trim and glazing around the cab. Underfloor
        # equipment and the end bulkheads can still use the coarse grid.
        skin=(abs(xyz[:,2])>9.25)&(xyz[:,1]>1.14)&(i in (1,10,11,15))
        step[skin]=.012 if i in (1,15) else .024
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
        if i in (1,15):
            adjacent=np.zeros(len(ids),bool)
            adjacent[faces[keep!=0]]=True
            keep|=(adjacent[faces]&skin[ids[faces]]).any(axis=1)
        data=data.reshape(-1,3,4)[(keep!=0)|(data[::3,3]>>24==8)].reshape(-1,4)
        # The renderer uses opaque reflective glazing. Bring visible lamp
        # surfaces just outside that layer instead of burying them behind it.
        if i in (1,15):
            bulbs=data[:,3]>>24==8
            data.view('<f4')[bulbs,2]=(1 if i==1 else -1)*(9.756 if series=='231' else 9.645)
            data[bulbs,3]=0x08fff8dc if i==1 else 0x08ff2010
        align_shell(series,i,data)
        stock[f'{series}:{i:02}']=data
        print(series,i,len(data)//3,flush=True)
np.savez_compressed(Path(__file__).with_name('passing_stock.npz'),**stock)
