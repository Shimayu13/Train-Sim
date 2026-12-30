"""Relative terrain from GSI DEM5A. No network access during route builds."""
from pathlib import Path
import numpy as np

data = Path(__file__).with_name("m4539_ground.csv")


def collect():
    from m4524_profile import p, U
    from m453_sources import terrain
    rows = []
    for i in range(8200, 12101, 100):
        xy = p[i] + U[i,:2]*np.arange(-60,61,10)[:,None]
        z = np.array(terrain(xy/[90900,110950]+[139.531,35.354]),float)
        # Exclude the central railway corridor and suppress isolated bridge returns.
        rows.append([i,np.nanmedian(z[:5]),np.nanmedian(z[-5:])])
    assert np.isfinite(rows).all()
    np.savetxt(data,rows,fmt=['%d','%.2f','%.2f'],delimiter=',',
               header='JO local m,left m,right m; source GSI DEM5A')


def relief(s, ease, smooth):
    x,left,right = np.loadtxt(data,delimiter=',').T
    ground = smooth(np.interp(s,x,(left+right)/2),175)
    # Retain both existing tie-in elevations and the running profile.
    reference = np.interp(s,[8200,12000],ground[[8200,12000]])
    blend = ease((s-8200)/400)*ease((10500-s)/450)
    return np.clip(ground-reference,-1.3,.9)*blend


if __name__ == '__main__':
    collect()
