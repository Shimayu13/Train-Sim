"""Offset Yokohama JR platform edges from the actual rendered centrelines."""
import numpy as np
from route_sections import island

ROADS={'3-4':('JK4','JK3'),'5-6':('TD','JT5'),'7-8':('JT8','TU'),'9-10':('YU','YD')}

def distance(p):
    return np.r_[0,np.cumsum(np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1))]

def station(p,point):
    delta=np.diff(p[:,:2],axis=0)
    gap=point[:2]-p[:-1,:2]
    t=np.clip((gap*delta).sum(1)/(delta*delta).sum(1),0,1)
    i=np.argmin(np.linalg.norm(gap-t[:,None]*delta,axis=1))
    return distance(p)[i]+t[i]*np.linalg.norm(delta[i])

def platform(name,g,tracks):
    if name not in ROADS:return g
    if name!='3-4':g=island(g)
    length=217 if name=='3-4' else 331
    output=[]
    for side,key in enumerate(ROADS[name]):
        p=tracks[key]
        d=distance(p)
        end=station(p,g[-1,side])
        start=end-length if name=='3-4' else station(p,g[0,side])
        assert 0<=start<end<=d[-1]
        tangent=np.gradient(p[:,:2],axis=0)
        normal=tangent[:,::-1]*[1,-1]/np.linalg.norm(tangent,axis=1)[:,None]
        # The outer concrete coping extends 65 mm beyond its centre.
        edge=p.copy()
        edge[:,:2]+=normal*(1-2*side)*1.765
        output.append(np.stack([np.interp(np.linspace(start,end,length+1),d,c) for c in edge.T],1))
    result=np.stack(output,1)
    result[:,:,2]=result[:,:,2].mean(1,keepdims=True)
    spans=[distance(e)[-1] for e in output]
    assert all(length-9<=v<=length+9 for v in spans)
    assert np.linalg.norm(result[:,0,:2]-result[:,1,:2],axis=1).min()>3.4
    return result
