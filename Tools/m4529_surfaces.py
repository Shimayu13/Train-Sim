"""Shared city/appearance selection for JT, JK and JO."""
from pathlib import Path
import sys
import numpy as np

root = Path("Local/M4529")
survey = "--survey-city" in sys.argv
city = np.load(root/"city.npz")
selection = []
if not survey:
    packed = np.load(root/"packed.npy", mmap_mode="r")
    assert len(packed)==len(city["faces"])

def surfaces(m, base, left, right, rail, line):
    # Keep original face indices through clearance filtering, including
    # over-track station concourses above the overhead contact equipment.
    outside = (left.reshape(-1,3)>0).all(1) | (right.reshape(-1,3)>0).all(1)
    if not outside.any(): return None
    clear = (m[:,:,2] > np.broadcast_to(rail,left.shape).reshape(-1,3)+9).all(1)
    keep = outside | clear
    ids = np.flatnonzero(keep)+base
    if survey:
        selection.append(ids)
        return None
    return m[keep], packed[ids]

def finish(line):
    if survey:
        np.save(root/(line+'.npy'),np.concatenate(selection))
        raise SystemExit(0)
