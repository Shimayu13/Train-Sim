"""Commuter cab surface in metres. Positive lateral is viewer left on the nose."""
from math import cos,sin,pi
STEEL=13<<24
GLASS=14<<24
LED=8<<24

def cab_face(code,s,low,high,verts,box):
    early=code=='231'
    navy=code.startswith('235')
    trim=0x203c80 if navy else 0xe4e4de
    black=0x10151c
    silver=STEEL|0xbabec2
    # Crown, rake and wrap are shared by glazing and applique layers.
    def v(x,y,d):
        z=9.865-.066*x*x-.065*max(0,y-2.12)
        return x,y,s*(z+d)
    def panel(points,c):
        for i in (0,1,2,0,2,3):verts.append((*points[i],c))
    def band(y,t,w,u,c,d=0,arch=0):
        def p(i,h,r):
            a=i/8
            return v(a*r,h-(arch*a*a if h==t else 0),d)
        for i in range(-8,8):
            panel([p(i,y,w),p(i+1,y,w),p(i+1,t,u),p(i,t,u)],c)
    def patch(x,y,w,h,c,d):
        panel([v(x+a*w/2,y+b*h/2,d) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))],c)
    # Loft a closed shoulder into the car body.
    outline=[(-1.27,1.03),(-1.39,1.44),(-1.39,3.42),(-1.34,3.61),(-1.21,3.73)]
    outline+=[(i*.15,3.84-.11*(i/8)**2) for i in range(-8,9)]
    outline+=[(1.21,3.73),(1.34,3.61),(1.39,3.42),(1.39,1.44),(1.27,1.03)]
    def back(x,y):
        if y<=1.03:return (1.35 if x>0 else -1.35,1.03,s*9.24)
        if y>=3.73:return (max(-1.21,min(1.21,x)),3.86,s*9.24)
        return (1.44 if x>0 else -1.44,1.34 if y<2 else 3.63 if y>3.5 else y,s*9.24)
    for a,b in zip(outline,outline[1:]+outline[:1]):
        panel([back(*a),back(*b),v(*b,0),v(*a,0)],trim)
        verts.extend([(*v(*a,0),trim),(*v(*b,0),trim),(*v(0,2.3,-.23),trim)])
    band(1.03,1.47,1.26,1.385,trim if navy else silver,.008)
    band(1.47,3.43,1.39,1.39,trim,.008)
    band(3.43,3.61,1.39,1.34,trim,.008)
    band(3.61,3.73,1.34,1.205,trim,.008)
    band(3.73,3.84,1.2,1.2,trim,.008,.11)
    bottom=1.94 if early else 1.86
    w=1.29 if early else 1.34 if navy else 1.12
    band(bottom,3.39,w,1.31,black,.019)
    band(3.39,3.61,1.31,1.27,black,.019)
    band(3.61,3.755,1.27,1.21,black,.019,.114)
    band(2.23,3.23,1.25 if early else 1.145 if not navy else 1.295,1.285,GLASS|0x1f3441,.029)
    band(3.23,3.32,1.285,1.29,GLASS|0x142331,.029)
    if navy:
        band(1.33,1.88,1.26,1.34,high,.025)
        for j in range(9):
            r=.027*(1-j/9)
            for i in range(-22,23):
                x=i*.056+.028*(j%2)
                y=1.355+j*.044
                panel([v(x+dx,y+dy,.032) for dx,dy in [(r,0),(0,r),(-r,0),(0,-r)]],trim)
    else:
        a=1.31 if early else 1.41
        b=1.35 if early else 1.065
        band(a,a+.265,b,w-.02,low,.023)
        band(a+.265,a+.41,w-.02,w,high,.023)
        if early:band(1.045,1.22,1.18,1.23,black,.021)
        else:band(1.18,1.21,1.22,1.24,0xe2e2df,.022)
    for side in (-1,1):
        x=side*(.91 if early else .97)
        for radius,color,d in [(.123,0x252b31,.031),(.086,0x899397,.036),(.068,LED|(0xfff7d8 if s>0 else 0xd12218),.041)]:
            for i in range(12):
                verts.append((*v(x,3.495,d),color))
                for j in (i,i+1):
                    verts.append((*v(x+radius*cos(j*pi/6),3.495+radius*sin(j*pi/6),d),color))
        # Diagonal cutouts on the lower guard.
        pts=[(.24,.26),(1.19,.26),(1.31,.72),(.66,.72)]
        panel([(side*a,b,s*9.79) for a,b in pts],silver)
        for a,b in zip(pts,pts[1:]+pts[:1]):
            panel([(side*u,y,s*z) for (u,y),z in [(a,9.79),(b,9.79),(b,9.5),(a,9.5)]],0x646b70)
        for y in (.55,.63):box(side*1.05,y,s*9.8,.22,.037,.016,black)
        box(side*.85,.88,s*9.51,.69,.34,.22,0x25282a)
    box(0,.34,s*9.62,.79,.18,.22,0x383d40)
    box(0,.86,s*9.75,.27,.27,.44,0x272b30)
    box(0,.9,s*9.97,.18,.11,.035,0x808485)
    for x in (-.94,-.25):
        panel([v(x+dx,y,.054) for dx,y in [(0,2.04),(.024,2.04),(.49,2.27),(.45,2.27)]],black)
        patch(x+.53,2.274,.59,.024,0x0c1215,.06)
    display(code,patch,high)

def display(code,patch,high):
    early=code=='231'
    navy=code.startswith('235')
    black=0x10151c
    patch(0,3.49,1.22,.255,0x080f14,.028)
    patch(.39,3.49,.34,.169,high|LED,.034)
    # Static example display. Keep the same LED lattice on the three E233s.
    for i,rows in enumerate(((16,16,16,511,16,40,68,130,257),
                             (132,490,298,305,480,303,429,301,367))):
        for j,row in enumerate(rows):
            for k in range(9):
                if row & (256>>k):
                    patch(.096-i*.241-k*.023,3.57-j*.019,.021,.017,LED|(0xeb5226 if early else 0xf7eee0),.036)
    # Representative service IDs, not live timetable data.
    digits={'0':63,'1':6,'2':91,'3':79,'4':102,'5':109,'6':125,'8':127,'9':111,'E':121,'B':124,'S':109,'K':118}
    for i,ch in enumerate({'231':'1642E','233-1000':'1948B','233-6000':'1425K','233-3000':'1630E','235-1000':'2002S'}[code]):
        for j,(dx,dy) in enumerate([(0,2),(1,1),(1,-1),(0,-2),(-1,-1),(-1,1),(0,0)]):
            lamp=LED|(0xef5537 if early else 0xc6dfe3) if digits[ch]&(1<<j) else black
            patch(1.037-i*.069-dx*.022,(3.12 if navy else 2.125)+dy*.023,.008 if dx else .043,.042 if dx else .008,lamp,.056)
