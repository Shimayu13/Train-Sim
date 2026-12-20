"""Install merged station geometry and routes, preserving the current fleet."""
from pathlib import Path
import struct,shutil,subprocess,sys
import numpy as np

root=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')
stage=Path('Local/M3/M4')
p=np.fromfile(stage/'Ofuna.m3pack','<f4',5751*4,offset=16).reshape(-1,4)
assert np.max(abs(np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1)-1))<.002
assert np.max(abs(p[5097:5289,2:]-p[5097,2:]))<1e-6
assert np.linalg.norm(p[5400,2:]-p[5097,2:])>.005
def paths(f):
    magic,n,_,_=struct.unpack('<4sIII',f.read(16))
    assert magic==b'M3V1' and n>=4
    for _ in range(n):
        count=f.read(4)
        yield count+f.read(struct.unpack('<I',count)[0]*12)
name='OfunaTraffic.bin'
with (root/name).open('rb') as old,(stage/name).open('rb') as new,(stage/'merged.bin').open('wb') as out:
    header=old.read(16)
    old.seek(0)
    previous=list(paths(old))
    updated=list(paths(new))
    assert len(previous)==len(updated)
    out.write(header)
    out.writelines(updated[:3]+previous[3:])
    shutil.copyfileobj(old,out)
shutil.copyfile(stage/'merged.bin',root/name)
shutil.copyfile(stage/'Ofuna.m3pack',root/'Ofuna.m3pack')
for tool in ('m3_driving','m3_points'):
    subprocess.run([sys.executable,'Tools/'+tool+'.py'],check=True)
