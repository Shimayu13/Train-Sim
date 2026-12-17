import struct
import numpy as np

def append_bins(data,route,streams,out):
    magic,n,_,_=struct.unpack_from("<4sIII",data)
    start=16+n*32
    # Keep original triangle order inside every 100 m range.
    table=np.frombuffer(data,'<u4',118,len(data)-472).reshape(2,59)
    parts=[]
    bounds=[]
    total=0
    for original,extra in zip(table,streams[::-1]):
        added=np.frombuffer(extra,'<u4').reshape(-1,3,4)
        north=added.view('<f4')[:,:,2].mean(axis=1)
        bins=np.clip((np.interp(north,route[:,1],np.arange(n)-50)//100).astype(int),0,57)
        bounds.append(total)
        for i,(a,b) in enumerate(zip(original,original[1:])):
            parts.extend((data[start+16*int(a):start+16*int(b)],added[bins==i].tobytes()))
            total+=sum(map(len,parts[-2:]))//16
            bounds.append(total)
    with (out/'Ofuna.m3pack').open('wb') as f:
        f.write(struct.pack('<4sIII',magic,n,bounds[58],total-bounds[58]))
        f.write(data[16:start])
        for item in parts:f.write(item)
        f.write(np.array(bounds,dtype='<u4').tobytes())
