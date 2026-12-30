"""Platform faces projected onto JT, metres. © OpenStreetMap contributors."""
import numpy as np

# East Kanagawa inner faces stay on the existing JH tracks.
# Outer faces from 190141649/651; Shin-Koyasu 136094833; Tsurumi 191187120.
FACES = {
    1295: ([1295,1343,1468,1510],[9.55,9.6,9.85,9.93],[30.9,34.56,34.81,31.55]),
    3514: ([3514,3557,3607,3729],[9.65,9.55,10.30,9.0],[14.38,15.88,16.78,13.78]),
    6808: ([6808,6850,6937,6965,6997,7023],[-15.79,-15.56,-15.72,-15.52,-14.57,-13.29],
           [-6.46,-6.39,-6.26,-6.22,-6.18,-6.14]),
}


def approach(s,a,sign):
    stations,left,right=FACES[a]
    face=left if sign<0 else right
    # Carry the end tangent into the throat and ease back into the mapped track.
    result=np.interp(s,stations,face)
    for k,n in ((0,1),(-1,-2)):
        d=s-stations[k]
        slope=(face[n]-face[k])/(stations[n]-stations[k])
        outside=d<0 if k==0 else d>0
        result[outside]+=slope*32*np.tanh(d[outside]/32)
    return result+sign*1.76
