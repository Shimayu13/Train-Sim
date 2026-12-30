"""Check the shipped lens metadata against both driving paths, without Blender."""
from pathlib import Path
import struct
import numpy as np

root = Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')
pack = root/'Ofuna.m3pack'
with pack.open('rb') as stream:
    magic,n,c,g = struct.unpack('<4sIII',stream.read(16))
    assert magic == b'M3A4'
    main = np.fromfile(stream,'<f4',4*n).reshape(-1,4)
branch = np.fromfile(root/'YokosukaUp.bin','<f4',offset=16).reshape(-1,8)
vertices = np.memmap(pack,'<u4','r',offset=16+32*n,shape=(c+g,4))
lenses = vertices[vertices[:,3]>>16 == 0x16fa]
slots = (lenses[:,3]>>8)&255
assert set(slots) == set(range(10)) | set(range(16,25))
for offset,path,sites in [(0,main,[39,340,1030,1575,2760,3790,4510,4975,5157,5375]),
                          (16,branch,[96.31,616.37,1033.95,1583.09,2761.83,3790.71,4510.54,4974.37,5375.32])]:
    for index,site in enumerate(sites):
        rows = lenses[slots == offset+index]
        flags = rows[:,3]&255
        mainMask = (flags&32)==0
        masks = flags[mainMask]
        count = [4,3,4,3,4,4,5,5,5,4][index] if not offset else [4,4,4,3,4,4,5,4,4][index]
        for bit,expected in [(1,1),(2,1),(4,1),(8,2 if count>=4 else 0),(16,2 if count==5 else 0)]:
            assert np.count_nonzero(masks&bit)==180*expected,(offset,index,bit)
        points = rows.view('<f4')[:,[0,2]]
        def station(mask):
            centre = points[mask].mean(axis=0,dtype=float)
            return np.linalg.norm(path[:,:2]-centre,axis=1).argmin()-50
        s = station(mainMask)
        assert abs(s-site)<1.5,(offset,index,s,site)
        relay = {(0,2):755,(16,4):2540,(16,7):4640,(0,7):4640}.get((offset,index))
        if relay:
            assert set(flags[~mainMask]) == {33,36,58,63}
            t = station(~mainMask)
            assert abs(t-relay)<5 and t<s,(t,relay,s)
        else:
            assert mainMask.all()
print('OK: 19 main signals, 4 repeaters')

special = vertices[vertices[:,3]>>16 == 0x16fb,3]
for slot in (5,21):
    for i in range(5):
        assert np.count_nonzero(special==(0x16fb0000 | slot<<8 | i))==48
print('OK: two five-lamp warning signals')
