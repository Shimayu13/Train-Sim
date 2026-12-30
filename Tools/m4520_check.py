"""Measure local bearing changes in the companion tracks used by the E4 exporter."""
import json
from pathlib import Path
import numpy as np
from m4520_alignment import smooth

def peak(points):
    east,north=np.diff(points[:,:2],axis=0).T
    return np.degrees(np.max(abs(np.diff(np.unwrap(np.arctan2(east,north))))))

for file,group in [('corridor','tracks'),('C/scene','tracks'),('D/city','tracks'),('E/station','routes')]:
    for key,values in json.loads((Path('Local/M453')/(file+'.json')).read_text())[group].items():
        original=np.array(values)
        path=smooth(key,original)
        assert np.array_equal(path[[0,-1]],original[[0,-1]])
        assert np.array_equal(path[:,2],original[:,2])
        if key in ('TU','YU'):
            assert np.array_equal(path,original)
            continue
        shift=np.linalg.norm(path-original,axis=1).max()
        before,after=peak(original),peak(path)
        print(f'{file} {key}: {before:.3f} -> {after:.3f} degrees, shift {shift:.3f} m')
        assert shift<=.240001 and after<=before+.00001,(file,key)
