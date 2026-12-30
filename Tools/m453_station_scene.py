"""Render section E on the D scenery, without replacing the D output."""
from pathlib import Path
import runpy
import numpy as np
from mathutils import Vector,Matrix
import bpy

def build_station(ctx):
    tracks=ctx['tracks']
    box,strip,rows,finish,normal,prism,camera=[ctx[k] for k in ('box','strip','rows','finish','normals','prism','camera')]
    def block(v,u,w,l,h,c):
        a=u*w/2
        b=np.array([-u[1],u[0],0])*l/2
        prism([(v+x)[:2] for x in (-a-b,a-b,a+b,-a+b)],v[2],v[2]+h,c)
    def label(v,u,caption):
        txt=bpy.data.curves.new(caption,'FONT')
        txt.body=caption
        txt.align_x=txt.align_y='CENTER'
        txt.size=.45
        txt.extrude=.006
        txt.materials.append(bpy.data.materials['wall'])
        obj=bpy.data.objects.new('Platform '+caption,txt)
        bpy.context.scene.collection.objects.link(obj)
        obj.location=v
        obj.rotation_euler=Matrix([u,(0,0,1),(u[1],-u[0],0)]).transposed().to_euler()
    # Viaducts and the elevated terminal approach.
    for k in ('JK3','JK4','SO1','SO3','SO2'):
        r=tracks[k]
        if k.startswith('JK'):r=r[:415]
        if k in ('SO1','SO3'):r=r[974:]
        strip(r,1.79,-.58,'beam',depth=1.23)
        from m453_support import bridge
        bridge(ctx,k,r,1.81,25)
        if k in ('SO1','SO3'):
            side=1 if k=='SO1' else -1
            strip(r[:-205],.12,.85,'cement',side*1.82,1.6)
            strip(r[:-205],.14,.9,'steel',side*1.82,.05)
        finish(k+' • elevated deck')
    # Fill the widening fan without crossing the running surfaces.
    fan=tracks['SO1'][1120:-202]
    other=tracks['SO3']
    opposite=np.array([other[np.argmin(np.linalg.norm(other[:,:2]-v[:2],axis=1))] for v in fan])
    rows(np.stack([opposite,fan],1)-[0,0,.61],'beam')
    finish('Sotetsu turnout slab')
    # Tramway-style local supports for the separated approaches.
    for key,side in [('SO1',1),('SO3',-1),('KK1',1),('KK2',-1),('JK4',-1),('JK3',1),('TU',-1),('TD',1),('YU',-1),('YD',1)]:
        if ctx['finish_pass'].detailed:break
        r=tracks[key]
        start,end=(1440,2700) if len(r)>3000 else (0,len(r)-245)
        u=normal(r)
        for i in range(start,end,42):
            v=r[i]+u[i]*side*3
            if any(np.min(np.linalg.norm(q[:,:2]-v[:2],axis=1))<2.25 for q in tracks.values()):continue
            box(v-[0,0,1.7],.13,8.4,'steel')
            block(v-u[i]*side*1.7+[0,0,6.08],u[i],3.7,.12,.13,'steel')
            box(r[i]+[0,0,5.1],.033,1,'wire')
    if not ctx['finish_pass'].detailed:finish('Approach supports')
    islands={}
    for name,raw in ctx['ext']['platforms'].items():
        g=np.array(raw)
        from m4531_yokohama import platform
        g=platform(name,g,tracks)
        mid=g.mean(1)
        islands[name]=mid
        u=normal(mid)
        so=name.startswith('S')
        kk=name.startswith('KK')
        theme='sotetsu' if so else 'keikyu' if kk else 'jk' if name=='3-4' else 'jo' if name=='9-10' else 'jt'
        caption={'SH':'2   1','S1':'1','S12':'1  2','S23':'2  3','S3':'3','KK1':'1','KK2':'2'}.get(name,name.split('-')[1]+'   '+name.split('-')[0] if '-' in name else name)
        width=np.linalg.norm(g[:,1]-g[:,0],axis=1)
        if name=='3-4':
            for end in (0,-1):
                rows(np.stack([g[end]-[0,0,1.2],g[end]+[0,0,1.1]]),'cement')
        if so:
            for end in ((0,-1) if name=="SH" else (0,)):
                rows(np.stack([g[end]-[0,0,1.2],g[end]+[0,0,1.1]]),'cement')
                block(mid[end]+[0,0,1.1],u[end],width[end],.09,.95,'steel')
        if name in ('9-10','7-8','5-6'):
            for j in (0,-1):
                a,b=g[j]
                rows(np.stack([g[j]-[0,0,1.1],g[j]+[0,0,1.1]]),'cement')
                cross=(b-a)/width[j]
                span=width[j]-1.1
                for z in (1.52,2.12):
                    block(mid[j]+[0,0,z],cross,span,.055,.055,'steel')
                for x in np.linspace(-span/2,span/2,int(np.ceil(span/1.4))+1):
                    block(mid[j]+cross*x+[0,0,1.1],cross,.065,.065,1.08,'steel')
        # Stair shafts cut through the deck to the JR underground concourse.
        deck=np.ones(len(mid),bool)
        if not so:
            for frac in (.21,.5,.79):
                j=int(frac*len(mid))
                if min(width[j-7:j+7])<4.4:continue
                deck[j-6:j+7]=False
                for side in [-1,1]:
                    wall=mid[j-6:j+7]+u[j-6:j+7]*side*1.05
                    rows(np.stack([wall,g[j-6:j+7,int(side>0)]],1)+[0,0,1.1],'cement')
                    strip(wall,.08,2.18,'steel',depth=5.8)
                for m in range(36):
                    v=mid[j]+np.array([-u[j,1],u[j,0],0])*(m*.325-5.84)
                    block(v+[0,0,.92-.154*m],u[j],2.04,.35,.18,'gray')
                block(mid[j+6]+[0,0,-4.6],u[j],2.14,.13,6.68,'glass')
        for i in range(len(mid)-1):
            if deck[i] or deck[i+1]:rows(g[i:i+2]+[0,0,1.1],'cement')
        for side,edge in [(-1,g[:,0]),(1,g[:,1])]:
            strip(edge,.065,1.10,'cement',depth=2.3)
            strip(edge,.06,1.12,'wall',-side*.16)
            strip(edge,.145,1.124,'edge',-side*.48)
            # Closed platform screens. Do not put doors on the back of side platforms.
            served=not ((name in ('S1','KK1') and side==1) or (name in ('S3','KK2') and side==-1))
            if served and (so or kk or name=='3-4'):
                guide=edge-u*side*.22
                spacing=6 if kk else 5
                for j in range(0,len(guide)-spacing,spacing):
                    run=guide[j:j+spacing+1]
                    strip(run,.058,1.99,'glass',depth=.86)
                    strip(run,.07,2.04,theme,depth=.06)
                    strip(run[:spacing-1],.115,2.28,'wall',depth=1.16)
                    strip(run[:spacing-1],.123,2.16,theme,depth=.115)
                    strip(run[:spacing-1],.12,2.31,'steel',depth=.05)
            if not served:
                strip(edge,.06,2.19,'steel',depth=.06)
                for v in edge[::3]:box(v+[0,0,1.11],.045,1.04,'steel')
            strip(edge,.085,4.97,'wall',-side*.62,.08)
            strip(edge,.085,5.39,theme,-side*.1,.2)
        for panel in ([g[:146],g[157:]] if name=='SH' else [g]):
            rows(panel+[0,0,5.36],'gray')
            rows(panel+[0,0,5.13],'roof')
        for j in range(5,len(mid)-2,10):
            if not deck[j] or (name=="SH" and 143<=j<=156):continue
            v=mid[j]
            block(v+[0,0,1.1],u[j],.22,.28,4.05,'steel')
            block(v+[0,0,4.86],u[j],width[j]-.16,.19,.24,'steel')
            if j%40==5 and width[j]>3:
                block(v+[0,0,3.6],u[j],2.4,.17,.73,theme)
                tangent=np.array([-u[j,1],u[j,0],0])
                for sign in [-1,1]:label(v-tangent*sign*.093+[0,0,3.99],sign*u[j],caption)
            if width[j]>5 and j%30==5:
                block(v+u[j]*.72+[0,0,1.1],u[j],.56,2.7,.47,'beam')
            if width[j]>4 and j%30==15:
                # Suspended departure display and brackets
                block(v+[0,0,3.82],u[j],2.9,.23,.65,'glass')
                for x in [-1.05,1.05]:box(v+u[j]*x+[0,0,4.45],.042,.7,'steel')
                for h in (3.95,4.18):
                    for shift in (-.12,.12):
                        block(v+np.array([-u[j,1],u[j,0],0])*shift+[0,0,h],u[j],1.92,.016,.046,'edge')
            if j%40==15:
                block(v+[0,0,5.37],u[j],width[j]+3.6,.21,.2,'steel')
                for sign in (-1,1):
                    box(v+u[j]*sign*(width[j]/2+1.64)+[0,0,5.08],.047,.3,'wire')
        if name=='SH':
            # Bridge over both rail corridors, with stairs from the island.
            j=155
            v=mid[j]
            n=u[j]
            f=np.array([-n[1],n[0],0])
            for a,b in ((-14,-1),(1,34)):
                block(v+n*((a+b)/2)+[0,0,7.25],n,b-a,10,.65,'beam')
            block(v+f*2.5+[0,0,7.25],n,2,5,.65,'beam')
            for end in (-14,34):
                block(v+n*end+[0,0,7.9],n,.2,10,3.2,'glass')
            block(v+n*10+[0,0,11.1],n,49,11,.32,'roof')
            for side in (-1,1):
                face=v+n*10+side*f*5.05
                block(face+[0,0,9.23],n,48,.12,1.87,'glass')
                block(face+[0,0,8],n,48,.16,.9,'wall')
                block(face+[0,0,9],n,48,.18,.23,'sotetsu')
                for x in range(-24,25,3):
                    block(face+n*x+[0,0,7.85],n,.16,.2,3.3,'steel')
            for x in (-12,32):
                block(v+n*x-[0,0,2],n,3,7,9.3,'cement')
            for m in range(40):
                block(v+f*(m*.3-12)+[0,0,1.1+m*.17],n,1.65,.32,.18,'gray')
            finish('Sotetsu Hiranumabashi')
        else:finish('Yokohama • '+name)
    for key in ['SO1','SO2','SO3']:
        r=tracks[key]
        u=normal(r)[-1]
        block(r[-2],u,2.4,.46,1.12,'beam')
        block(r[-2]+[0,0,.76],u,2.45,.48,.22,'keikyu')
    v=tracks['SO2'][-1]
    u=normal(tracks['SO2'])[-1]
    forward=np.array([-u[1],u[0],0])
    block(v+forward*6-[0,0,.1],u,24,12,1.2,'cement')
    block(v+forward*6+[0,0,5.25],u,24,12,.45,'gray')
    for i in range(-5,6):block(v+forward*7+u*i*1.2+[0,0,1.1],u,.31,1.55,.95,'sotetsu')
    # Continuous concourse and train shed across the four platform roofs.
    shed=tracks['SO2'][-206:]
    strip(shed,11.2,7.65,'roof',depth=.48)
    for side in (-1,1):
        strip(shed,.16,7.3,'glass',side*11,3.1)
        strip(shed,.18,5.1,'sotetsu',side*11,.48)
        strip(shed,.18,4.2,'wall',side*11,4.85)
        strip(shed,.2,-.65,'beam',side*11,7.4)
        strip(shed,.22,7.6,'wall',side*11,.64)
        for v,n in zip(shed[::5],normal(shed)[::5]):
            block(v+n*side*11-[0,0,8],n,.5,.36,15.5,'steel')
    strip(shed,10.95,-.6,'beam',depth=1.3)
    for j in range(0,len(shed),15):
        block(shed[j]+[0,0,6.96],normal(shed)[j],22.3,.36,.35,'steel')
    finish('Sotetsu terminal and gates')
    from m453_joinus import build as build_joinus
    build_joinus(ctx,block,shed)
    def cab(name,key,i):
        r=tracks[key]
        camera(name,r[i]+[0,0,2.62],r[i+65]+[0,0,2.9])
    v=islands['7-8'][170]
    camera('overview',v+[360,-480,356],v)
    cab('sotetsu','SO2',129)
    cab('keikyu','KK2',545)
    cab('negishi','JK4',483)
    cab('yokosuka','YU',3078)
    cab('tokaido','TU',2900)

runpy.run_path(str(Path(__file__).with_name('m453_city_scene.py')),init_globals={'section_e':True,'build_station':build_station})
