"""M3.1. Metres along RailCL-derived running path. Local control points are estimates."""
import numpy as np

roads=(-11.2,0,4.4,15.6,20,31.2,35.6,46.8)
freight=(-21.2,-16.7)
up=roads[4]
ends={roads[0]:236,roads[3]:452,roads[7]:480,roads[6]:680}
def active(s):
    return freight+tuple(r for r in roads if s<ends.get(r,6000))

def sample(a,s):
    u=s+50
    i=int(u)
    return a[i]+(u-i)*(a[i+1]-a[i])

def alignment(line):
    d=np.arange(len(line))-50
    def ramp(a,b):
        t=np.clip((d-a)/(b-a),0,1)
        return t**3*(10+t*(-15+6*t))
    def spline(*knots):
        y=np.full(len(d),float(knots[0][1]))
        for (a,x),(b,z) in zip(knots,knots[1:]):
            y+=(z-x)*ramp(a,b)
        return y
    # Each road has its own horizontal and vertical profile; end on parent tangent.
    lateral={
        freight[0]:spline((100,-21.2),(675,-15),(1480,-18),(2550,-16),(4110,-17),(4980,-21.5)),
        freight[1]:spline((100,-16.7),(675,-10.5),(1480,-13.5),(2550,-11.5),(4110,-12.5),(4980,-17)),
        roads[0]:spline((16,-11.2),(236,0)),
        roads[1]:np.zeros(len(d)),
        roads[2]:spline((480,4.4),(1250,4.65),(2400,4.4),(4210,4.65),(4900,4.4)),
        roads[3]:spline((84,15.6),(452,4.4)),
        up:spline((84,20),(530,12),(1640,11),(2080,-6),(4570,-6),(4820,-6),(5000,-12)),
        roads[5]:spline((84,31.2),(530,17),(1660,16),(2400,9.3),(4210,9.3),(4560,13.3),(4730,12.8),(4980,16.4)),
    }
    for i,a,b in [(6,520,680),(7,320,480)]:
        road=spline((84,roads[i]),(415,22.4 if i==6 else 27))
        lateral[roads[i]]=road+(lateral[roads[i-1]]-road)*ramp(a,b)
    lift=spline((1270,0),(1710,10),(1990,10),(2460,0))
    height=spline((280,0),(1120,1.65),(2410,.25),(3530,2.4),(4800,0))
    tangent=np.gradient(line,axis=0)
    angle=np.unwrap(np.arctan2(tangent[:,0],tangent[:,1]))
    kernel=np.hanning(105)
    curvature=np.convolve(np.gradient(angle),kernel/kernel.sum(),'same')
    bank=-np.clip(curvature*28,-.068,.068)*ramp(245,430)*(1-ramp(4050,4180))
    profile=np.column_stack((height,np.gradient(height),bank,curvature))
    for road,end in ends.items():
        parent={roads[0]:0,roads[3]:4.4,roads[6]:31.2,roads[7]:35.6}[road]
        assert abs(lateral[road][end+50]-lateral[parent][end+50])<1e-6
    assert np.isfinite(profile).all() and abs(profile[:,1]).max()<.006
    for i in range(50,5401):
        live=active(i-50)
        assert len(live)==6 or i<730
        for j,x in enumerate(live):
            for y in live[j+1:]:
                if x in ends or y in ends: continue
                if abs(lateral[x][i]-lateral[y][i])<3.9:
                    assert up in (x,y) and lift[i]>=9.5,(i-50,x,y)
    print('ALIGNMENT peak grade/cant',abs(profile[:,1]).max(),abs(bank).max())
    return lateral,lift,profile
