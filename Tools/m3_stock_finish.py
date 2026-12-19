"""Align the K33 cab's independently modelled body to its intermediate cars."""
import numpy as np

def align_shell(series,i,data):
    if series=='231' and i in (1,10,11,15):
        # Warp the entire shell continuously to keep the joints watertight.
        # Rail contact, underframe, front lamps and roof remain fixed.
        height=data.view('<f4')[:,1]
        height[:]=np.interp(height,[0,1.12,1.427,1.674,1.799,3.037,3.198,3.26,6],
                                  [0,1.12,1.390,1.635,1.766,3.007,3.165,3.26,6])

# Packed sRGB values from the studio materials. Split crossing triangles so
# each new paint edge is independent of the exporter's welding grid.
LIME,FOREST=0x91c84b,0x00845d
BLUE,CREAM=0x203c91,0xf4e5bf

def split_paint(data,mask,height,lower,upper):
    tris=data.reshape(-1,3,4)
    paint=tris[mask]
    xyz=paint.view('<f4')[:,:,:3]
    low=xyz[:,:,1]<height
    extra=[]
    for points,inside in zip(xyz[low.any(1)&~low.all(1)],low[low.any(1)&~low.all(1)]):
        for side,color in ((True,lower),(False,upper)):
            poly=[]
            for j in range(3):
                a,b=points[j-1],points[j]
                if inside[j-1]!=inside[j]:
                    poly.append(a+(b-a)*((height-a[1])/(b[1]-a[1])))
                if inside[j]==side:poly.append(b)
            for j in range(2,len(poly)):
                extra.append([(x,y,z,color) for x,y,z in (poly[0],poly[j-1],poly[j])])
    paint[low.all(1),:,3]=lower
    paint[~low.any(1),:,3]=upper
    new=np.asarray(extra,dtype='<f4').reshape(-1,3,4)
    if extra:new.view('<u4')[:,:,3]=np.asarray(extra)[:,:,3].astype('<u4')
    return np.concatenate([tris[~mask],paint[low.all(1)|~low.any(1)],new.view('<u4')]).reshape(-1,4)

def finish_commuter(data,series,number):
    data=data.copy()
    def centers():
        t=data.reshape(-1,3,4)
        return (*t.view('<f4')[:,:,:3].mean(1).T,t[:,0,3])
    x,h,z,c=centers()
    # Separate windscreen and passenger glass even when the same tint was used.
    windows=(c==0x0e101918)
    data.reshape(-1,3,4)[windows,:,3]=0x0e324a4e
    data.reshape(-1,3,4)[windows&(abs(z)>9.35)&(abs(x)<1.34),:,3]=0x0e22323d
    if series=='233-6000':
        data=split_paint(data,c==0x80be4d,1.515,FOREST,LIME)
    elif series=='235-1000':
        side=(c==0x1e37aa)&(abs(x)>1.36)&(abs(z)<9.32)&(h<2.9)
        # The central double-deck waist is considerably higher.
        data=split_paint(data,side,1.58,BLUE,CREAM)
        x,h,z,c=centers()
        if number in (8,9):
            # Between decks, blue borders the cream stripe on both edges.
            waist=(c==CREAM)&(h>2)&(h<2.9)&(abs(x)>1.36)
            data=split_paint(data,waist,2.227,BLUE,CREAM)
            x,h,z,c=centers()
            waist=(c==CREAM)&(h>2)&(h<2.9)&(abs(x)>1.36)
            data=split_paint(data,waist,2.492,CREAM,BLUE)
        x,h,z,c=centers()
        # Window header: cream below blue. Exclude the wraparound cab frame.
        header=(c==0x1e37aa)&(abs(x)>1.40)&(h>2.96)&(h<3.29)
        ends=data.reshape(-1,3,4).view('<f4')[:,:,2]
        if number in (1,5):
            header &= ends.max(1)<8.45
        elif number in (4,15):
            header &= ends.min(1)>-8.45
        data=split_paint(data,header,3.088,CREAM,BLUE)
        x,h,z,c=centers()
        data.reshape(-1,3,4)[c==0x1e37aa,:,3]=BLUE
        # Dedicated colour identifies the dot fade on the front only.
        data=split_paint(data,(c==0xfff3d4)&(abs(z)>9.35),1.96,0xf3e4be,0x12191f)
    return data
