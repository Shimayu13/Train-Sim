"""Shared track cross sections in metres for the M3 pack and Blender."""
BALLAST, CROWN, OXIDE, CONCRETE, PLATE = 10,15,16,17,18
HALF_SPACING=.567
SLEEPER=((-1.12,-.19),(-1.12,-.143),(1.12,-.143),(1.12,-.19))
SLEEPER_LENGTH=.22

def bed_profile(wide=0):
    return [(-1.74-wide,-.445),(-1.23-wide,-.184),(1.23+wide,-.184),(1.74+wide,-.445)]

# Open underside, head width 67 mm. Keep the running plane at zero.
RAIL=((-0.064,-.142),(-.064,-.132),(-.009,-.118),(-.009,-.043),
      (-.0335,-.034),(-.0335,-.006),(-.024,0),(.024,0),(.0335,-.006),
      (.0335,-.034),(.009,-.043),(.009,-.118),(.064,-.132),(.064,-.142))
assert abs(2*HALF_SPACING-.067-1.067)<1e-9

class Track:
    def __init__(self,point,quad):
        self.point=point
        self.quad=quad

    def strip(self,path,a,b,section,surfaces,dx=0):
        def row(t):
            x,y,bank=path(t)
            return [self.point(x+dx+w,y+h+(dx+w)*bank,t) for w,h in section]
        start,end=row(a),row(b)
        for i,(color,kind) in enumerate(surfaces):
            self.quad(start[i],start[i+1],end[i+1],end[i],color,kind)

    def rails(self,path,a,b):
        for dx in (-HALF_SPACING,HALF_SPACING):
            self.strip(path,a,b,RAIL,RAIL_SURFACES,dx)

    def bed(self,path,a,b):
        # Keep the toe below the common formation, even on canted curves.
        self.strip(path,a,b,bed_profile(),
                   [(0x73675f,BALLAST),(0x867970,BALLAST),(0x73675f,BALLAST)])

    def sleeper(self,path,t):
        x,_,_=path(t)
        shade=(0x9d978e,0xa59e93,0x99938a,0xada69a)[(int(t*1009)^int(x*307))%4]
        # Long edges down into the stones. Use each endpoint's actual cant.
        def edge(u):
            c,h,k=path(u)
            return [self.point(c+w,h+k*w+z,u) for w,z in
                    SLEEPER]
        a,b=edge(t),edge(t+SLEEPER_LENGTH)
        self.quad(a[1],a[2],b[2],b[1],shade,CONCRETE)
        self.quad(*a,0x625b54,CONCRETE)
        self.quad(*reversed(b),0x625b54,CONCRETE)
        for i in (0,2):
            self.quad(a[i],a[i+1],b[i+1],b[i],0x726d66,CONCRETE)
        for dx in (-HALF_SPACING,HALF_SPACING):
            self.strip(path,t+.015,t+.205,[(-.128,-.141),(.128,-.141)],[(0x4b4038,PLATE)],dx)

RAIL_SURFACES=[(0xc5c5c0,CROWN) if i==6 else (0x98948e,CROWN) if i in (5,7)
               else (0x73452f,OXIDE) if i in (2,10) else (0x89563e,OXIDE)
               for i in range(len(RAIL)-1)]
