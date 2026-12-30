"""Sotetsu station overbuild. Local coordinates from the centre buffer stop."""
import numpy as np

def build(ctx, block, shed):
    finish,strip,normal=(ctx[k] for k in ('finish','strip','normals'))
    origin=shed[-1]
    f=origin-shed[0]
    f/=np.linalg.norm(f)
    u=f[[1,0,2]]*[1,-1,0]
    # Move the JR-facing envelope with the Yokosuka up line. Leave the
    # Sotetsu track opening fixed and reserve space for the projecting fittings.
    jr=(ctx['tracks']['YU']-origin)@np.stack([u,f],1)
    def offset(y):
        return max(0.,np.interp(y,jr[:,1],jr[:,0])-4.4-11.35)
    def point(x,y):
        return origin+u*(x+offset(y)*np.clip((x-9)/2,0,1))+f*y
    def part(x,y,z,w,l,h,c):
        if x+w/2<=9:
            block(origin+x*u+y*f+[0,0,z],u,w,l,h,c)
            return
        cuts=np.linspace(y-l/2,y+l/2,1+int(np.ceil(l/5)))
        for a,b in zip(cuts,cuts[1:]):
            ctx['prism']([point(i,j)[:2] for i,j in
                          ((x-w/2,a),(x+w/2,a),(x+w/2,b),(x-w/2,b))],
                         origin[2]+z,origin[2]+z+h,c)
    # Keep the entire platform level open. A lower south wing steps up
    # towards the roof garden (OSM way 340589456) and west exit.
    for start,end,left,right,top in [(-205,-149,-13,11.35,14),(-149,-65,-15,11.35,19),
                                     (-65,0,-24,11.35,31),(0,78,-23,11.35,31)]:
        w=right-left
        l=end-start
        x=(left+right)/2
        y=(start+end)/2
        part(x,y,7.66,w,l,top-7.66,'cement')
        part(x,y,top,w+.6,l+.4,.35,'roof')
        for side,edge in [(-1,left),(1,right)]:
            part(edge,y,top+.35,.24,l,1.05,'wall')
            for z in np.arange(8,top-2,4):
                part(edge+side*.1,y,z,.32,l,.46,'wall')
                part(edge+side*.15,y,z+.48,.34,l,.18,'steel')
                part(edge+side*.08,y,z+1,.22,l,1.72,'glass')
                part(edge+side*.22,y,z+2.74,.54,l,.22,'wall')
            for j,a in enumerate(np.arange(start+1,end,2)):
                part(edge+side*.25,a,7.7,.38,.22 if j%4 else .58,top-7.5,'gray' if j%4 else 'wall')
            if start>=0:
                part(edge,y,-8,.6,l,15.7,'glass')
                for a in np.arange(start,end,5):part(edge,a,-8,1,1,15.7,'cement')
        if start<0:
            part((left-11.2)/2,y,-8,-11.2-left,l,15.68,'cement')
        else:
            part(x,end,-8,w,.45,15.7,'wall')
            part(x,y,-.35,w,l,1.42,'cement')
        for a in np.arange(left+1,right-1,3):
            part(a,start-.12,7.7,.34,.28,top-7.65,'wall')
        for z in np.arange(8,top,4):part(x,start-.2,z,w,.42,.34,'gray')
        for a in np.arange(start+8,end-5,12):
            part(left+3,a,top+.36,3,4,1.65,'gray')
            for b in range(-2,3):part(left+3,a+b*.4,top+1.98,2.7,.16,.09,'steel')
    # Roof promenade, planted beds and a fenced sports court.
    rng=np.random.default_rng(453)
    for x in (-15,5):
        part(x,16,31.36,7,113,.32,'tree')
        for j,y in enumerate(range(-37,72,5)):
            y+=rng.uniform(-.65,.65)
            v=origin+u*(x+rng.uniform(-1,1))+f*y
            ctx['box'](v+[0,0,31.65],.17,2,'tan')
            angle=np.arange(10)*np.pi/5
            radius=rng.uniform(1.25,2.2)
            height=rng.uniform(3.8,6.2)
            rings=[]
            for h,w in ((.2,.4),(.4,1),(.72,.86),(1,.04)):
                r=radius*w*rng.uniform(.8,1.2,10)
                rings.append(v+np.stack([r*np.cos(angle),r*np.sin(angle),31.65+height*h+rng.uniform(-.2,.2,10)],1))
            ctx['rows'](np.array(rings),'leaf' if j%3 else 'tree')
    part(-2,-107,19.37,18,36,.05,'tree')
    for a in (-9,9):
        part(-2+a,-107,19.43,.11,36,.04,'wall')
        for b in range(-125,-88,4):part(-2+a,b,19.4,.1,.1,4,'steel')
        part(-2+a,-107,23.35,.1,36,.1,'steel')
    for b in (-125,-107,-89):part(-2,b,19.43,18,.12,.04,'wall')
    # Mesh lettering survives the Metal export, unlike Blender text objects.
    glyphs=['111/010/010/010/110','111/101/101/101/111','111/010/010/010/111',
            '1001/1101/1011/1001/1001','101/101/101/101/111','111/100/111/001/111']
    part(12,-31,17,.6,20,5,'sotetsu')
    a=-39
    for letter in glyphs:
        for j,row in enumerate(letter.split('/')):
            for i,pixel in enumerate(row):
                if pixel=='1':part(12.36,a+i*.66,20.8-j*.66,.18,.68,.68,'wall')
        a+=(len(row)+1)*.66
    # Enclose the gap between the original station wall and the curved facade.
    d=np.arange(-188,1)
    inner=origin+np.outer(d,f)+11.15*u
    outer=np.array([point(11.35,y) for y in d])
    for z in (-6.25,7.66):
        ctx['rows'](np.stack([inner,outer],1)+[0,0,z],'cement')
    for z,h,c in [(-8,7,'cement'),(-1,5,'glass'),(4,3.67,'wall')]:
        part(11.35,-94,z,.28,188,h,c)
    for z in (-4.8,-4.4,-2.1,3.5):
        part(11.6,-55,z,.28,266,.15,'steel')
    for j in range(-187,78,6):
        part(11.55,j,-7,.32,.24,14.7,'gray')
    part(11.68,-55,3.9,.8,266,.22,'gray')
    # Ballast shoulder up to the wall, graded from the actual railhead.
    yu=ctx['tracks']['YU'][(jr[:,1]>=-187)&(jr[:,1]<=78)]
    strip(yu,1.55,-.51,'formation',-3.1,.65)
    strip(yu,.15,-.39,'cement',-3.62,.32)
    strip(yu,.095,-.38,'wire',-3.62,.02)
    finish('JOINUS Yokohama')
    # Handrails, maintenance ducts and expansion joints on the incline.
    for key,side in [('SO1',1),('SO3',-1)]:
        r=ctx['tracks'][key][974:-205]
        for z in (1.12,1.42):strip(r,.036,z,'steel',side*1.82,.07)
        strip(r,.12,-.14,'gray',side*1.52,.22)
        for j,(v,n) in enumerate(zip(r[::3],normal(r)[::3])):
            block(v+n*side*1.82+[0,0,.9],n,.075,.075,.52,'steel')
            if j%8==0:block(v+n*side*1.96-[0,0,1.6],n,.08,.17,2.5,'gray')
    finish('Sotetsu approach railings')
