"""Totsuka north, local ENU metres. OSM ways 26321732 and 160105556."""
import numpy as np

def crossing(ctx):
    add,strip,finish=ctx['add'],ctx['strip'],ctx['finish']
    # The roadway bends immediately east of the concrete opening.
    path=np.array([[563,6633.4],[601.7,6632.1],[659.9,6630.2],[694.2,6628.9],
                   [727.4,6628.7],[760.2,6632.2],[790.3,6638.9]])
    floor=ctx['data']['tracks']['TU'][1457][2]+8.74
    p=np.c_[path,floor+np.array([-1.25,0,0,0,-.5,-1.45,-2.36])]
    strip(p,6.6,0,'road',depth=.72)
    for sign in (-1,1):
        strip(p,.2,1.04,'cement',6.42*sign,1.75)
        strip(p,.07,1.24,'steel',6.42*sign,.09)
        strip(p,.065,.02,'wall',5.87*sign)
    strip(p,.075,.02,'edge',1.72)
    for x in range(565,789,9):
        q=np.column_stack([[x,x+4],*[np.interp([x,x+4],p[:,0],a) for a in p.T[1:]]])
        strip(q,.06,.02,'wall',-1.78)
    def girder(a,b,w,d,mat):
        a,b=np.asarray(a),np.asarray(b)
        axis=b-a
        side=np.cross(axis,[0,0,1])
        side=side/np.linalg.norm(side) if np.linalg.norm(side) else np.array([0,1,0])
        up=np.cross(axis,side)/np.linalg.norm(axis)
        v=[q+i*w*.5*side+j*d*.5*up for q in (a,b) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        add(v,[(0,1,2,3),(7,6,5,4)]+[(i,(i+1)%4,4+(i+1)%4,4+i) for i in range(4)],mat)
    # Open-top through truss over freight and Yokosuka tracks.
    def pt(x,y,z):return np.array([x,np.interp(x,p[:,0],p[:,1])+y,floor+z])
    for sign in (-1,1):
        def chord(x,z):return pt(x,sign*6.85,z)
        for h in (-.54,4.76):
            girder(chord(601.7,h),chord(659.9,h),.56,.64,'mint')
        for i in range(10):
            x=601.7+5.82*i
            a,b=(-.54,4.76) if i%2==0 else (4.76,-.54)
            girder(chord(x,a),chord(x+5.82,b),.41,.47,'mint')
            girder(chord(x,-.54),chord(x,4.76),.28,.26,'mint')
            girder(chord(x,-.5),pt(x,0,-.5),.28,.62,'mint')
        girder(chord(659.9,-.54),chord(659.9,4.76),.39,.38,'mint')
    for x in (601.7,659.9):
        girder(pt(x,-7.45,-1.18),pt(x,7.45,-1.18),2.35,.75,'cement')
        for y in (-4,4):
            girder(pt(x,y,-14),pt(x,y,-1.5),2.65,2.25,'cement')
    # Portal walls run parallel to JT. Keep the two skew faces outside both roads.
    r=np.array(ctx['data']['tracks']['TU'])
    anchor=r[1457,:2]
    forward=r[1458,:2]-anchor
    side=forward[::-1]*[1,-1]
    def corner(l,y,z):
        q=anchor+l*side
        q=q+forward*((6629.72+y-q[1]-.038*(q[0]-672.68))/(forward[1]+.038*forward[0]))
        return np.r_[q,floor+z]
    for l in (-3.92,8.04):
        girder(corner(l,-6.7,-6.85),corner(l,6.7,-6.85),1.25,11.8,'cement')
        girder(corner(l,-6.7,-1.72),corner(l,6.7,-1.72),2.04,1.36,'cement')
    for y in (-6.57,6.57):
        girder(corner(-4.55,y,.13),corner(8.67,y,.13),.39,2.93,'cement')
    # Continuous lintel under the road.
    girder(pt(659.9,0,-.94),pt(694.2,0,-.94),13.2,.58,'cement')
    finish('National Route 1')

def riverdeck(ctx,key,r):
    # The railway crosses Kashio River before passing beneath Route 1.
    strip=ctx['strip']
    for side in (-1,1):
        strip(r,.135,.73,'beam',1.69*side,1.55)
        strip(r,.18,.79,'steel',1.69*side,.08)
        for i in range(0,len(r)-1,3):
            ctx['box'](r[i]+ctx['normals'](r)[i]*side*1.82-[0,0,.74],.066,1.46,'steel')
    strip(r,1.76,-1.69,'beam')
    for i in (0,-1):
        ctx['box'](r[i]-[0,0,6.4],1.69,4.75,'cement')
