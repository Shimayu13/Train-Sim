"""Validate M3A4 draw ranges and report scenery costs by visible track interval."""
import struct
from m3_survey import data,n

def measure():
    casters,ground=struct.unpack_from('<II',data,8)
    table=struct.unpack_from('<118I',data,len(data)-472)
    overhead=16+n*32+472
    assert overhead+(casters+ground)*16==len(data)
    assert table[0]==0 and table[58]==table[59]==casters and table[-1]==casters+ground
    assert all(a<=b and b%3==0 for a,b in zip(table,table[1:]))
    sizes=[16*sum(table[i+j+1]-table[i+j] for j in (0,59)) for i in range(58)]
    assert sum(sizes)+overhead==len(data)
    print('total bytes',len(data),'header, route and ranges',overhead)
    # Bins 0 and 57 include scenery beyond the running interval.
    for name,start,end in [('Ofuna',0,4),('interstation',4,50),('Totsuka',50,54),('tail',54,58)]:
        size=sum(sizes[start:end])
        print(name,size,'bytes',size//48,'triangles',round(size/(end-start)),'bytes/100m')
    windows=[sum(sizes[max(0,i-4):min(58,i+8)]) for i in range(54)]
    print('largest draw window',windows.index(max(windows))*100,'m',max(windows),'bytes')

if __name__=='__main__':
    measure()
