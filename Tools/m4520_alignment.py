"""Metre-sampled companion lines, preserving section and turnout anchors."""
import numpy as np

def smooth(key, path):
    if key in ('TU','YU') or key.startswith('yard') or len(path)<9:
        return path
    # Iterative fairing keeps even the sharpest OSM corners under the same
    # displacement constraint. Clipping a single wide convolution leaves a kink
    # wherever several neighbouring samples reach the limit together.
    result=path.astype(float)
    xy=result[:,:2]
    original=xy[1:-1].copy()
    for _ in range(48):
        delta=xy[1:-1]-original+.38*np.diff(xy,n=2,axis=0)
        xy[1:-1]=original+delta/np.maximum(1,np.linalg.norm(delta,axis=1,keepdims=True)/.24)
    # Minimise residual curvature at the displacement boundary. A free
    # tangent at the anchored ends gives zero end bending moment.
    for _ in range(180):
        bend=np.diff(xy,n=2,axis=0)
        force=2*bend
        force[1:]-=bend[:-1]
        force[:-1]-=bend[1:]
        delta=xy[1:-1]-original+.11*force
        xy[1:-1]=original+delta/np.maximum(1,np.linalg.norm(delta,axis=1,keepdims=True)/.24)
    return result
