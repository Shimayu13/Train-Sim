"""Refresh only rolling stock, retaining existing paths, traffic and timing."""
from pathlib import Path
import struct
import numpy as np
from m3_stock import consist,spacing
from m3_traffic import vehicle

file=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/OfunaTraffic.bin')
with file.open('rb') as f:
    magic,n,m,k=struct.unpack('<4sIII',f.read(16))
    assert magic==b'M3V1'
    def size():
        return struct.unpack('<I',f.read(4))[0]
    for _ in range(n):
        f.seek(size()*12,1)
    end=f.tell()
    meshes=[f.read(size()*16) for _ in range(m)]
    runs=[list(struct.unpack('<II4f',f.read(24))) for _ in range(k)]
    assert not f.read()
    f.seek(16)
    paths=f.read(end-16)
groups={}
for run in runs:
    groups.setdefault((run[0],run[2]),[]).append(run)
models={}
for (track,start),cars in groups.items():
    series={(0,5600):'233-3000',(0,12000):'231',(0,31200):'233-3000',
            (0,37600):'231',(2,3220):'235-1000',(2,16020):'235-1000',(3,1220):'233-1000',(3,3120):'233-6000'}.get((track,start))
    if series:
        names=list(consist(series,len(cars)))
    for i,r in enumerate(cars):
        if series:
            mesh=vehicle(names[i])
            r[5]=spacing(series,i)
        else:
            mesh=meshes[r[1]]
        r[1]=models.setdefault(mesh,len(models))
tmp=file.with_suffix('.tmp')
with tmp.open('wb') as f:
    f.write(struct.pack('<4sIII',magic,n,len(models),k))
    f.write(paths)
    for mesh in models:
        f.write(struct.pack('<I',len(mesh)//16))
        f.write(mesh)
    for run in runs:
        f.write(struct.pack('<II4f',*run))
tmp.replace(file)
