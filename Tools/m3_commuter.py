"""Imported exterior data for the Negishi and Yokosuka traffic."""
from functools import lru_cache
from pathlib import Path
import numpy as np

PROFILES={
    '233-1000': (tuple(9.82+20*i for i in range(10)),set(),{0,9}),
    '233-6000': (tuple(9.82+20*i for i in range(8)),set(),{0,7}),
    '235-1000': ((9.82,29.82,49.82,69.82,89.948,109.948,129.948,150.198,170.698,190.948,210.948,230.948,250.948,270.948,290.948),{7,8},{0,3,4,14}),
}

def members(series,n):
    count=len(PROFILES[series][0])
    assert n==count or (series,n)==('235-1000',11)
    cars=[f'{series}:{i:02}' for i in range(count-n+1,count+1)]
    if n==11:cars[0]+='lead'
    return cars

@lru_cache(None)
def mesh(model):
    with np.load(Path(__file__).with_name('passing_stock_commuter.npz'),allow_pickle=False) as data:
        from m3_stock_finish import finish_commuter
        series,role=model.split(':')
        i=int(role[:2])
        body=finish_commuter(data[series+':'+role[:2]],series,i)
        bulbs=body[:,3]>>24==8
        body=body[~bulbs]
        if i==1 or role=='05lead' or i==len(PROFILES[series][0]):
            first=data[series+':01']
            lamps=first[first[:,3]>>24==8].copy()
            rear=i==len(PROFILES[series][0])
            lamps.view('<f4')[:,2]=(9.8 if series=='235-1000' else 9.65)*(-1 if rear else 1)
            lamps[:,3]=0x08ff2010 if rear else 0x08fff8dc
            return body.tobytes()+lamps.tobytes()
        return body.tobytes()
