"""E.4 cable ducts, drainage and grass on recessed intertrack beds."""
import numpy as np

def age(mat):
    tree=mat.node_tree
    shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    src=shader.inputs['Base Color'].links[0].from_socket
    link=tree.links.new
    coord=tree.nodes.new('ShaderNodeTexCoord')
    scale=tree.nodes.new('ShaderNodeVectorMath')
    scale.operation='MULTIPLY'
    metal=mat.name in ('steel','clip','oxide','clamp')
    scale.inputs[1].default_value=(3,3,.85) if metal else (1.7,1.7,.32)
    link(coord.outputs['Object'],scale.inputs[0])
    noise=tree.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=1.6
    noise.inputs['Detail'].default_value=4
    link(scale.outputs[0],noise.inputs[0])
    ramp=tree.nodes.new('ShaderNodeValToRGB')
    a,b=ramp.color_ramp.elements
    a.position=.52
    a.color=(1,1,1,1)
    b.position=.73
    b.color=(.66,.34,.18,1) if metal else (.52,.49,.41,1)
    link(noise.outputs['Fac'],ramp.inputs[0])
    tint=tree.nodes.new('ShaderNodeMixRGB')
    tint.name='E4 weather'
    tint.blend_type='MULTIPLY'
    tint.inputs[0].default_value=.68
    link(src,tint.inputs[1])
    link(ramp.outputs[0],tint.inputs[2])
    link(tint.outputs[0],shader.inputs['Base Color'])

def eligible(ctx,key,other,j):
    section=ctx['root'].name
    if key not in ('TU','YU','FU') or other not in ('TD','YD','FD','TU','YU','FU'):
        return False
    if section=='M453':
        if 'YD' in (key,other) and j<1050:return False
        return 190<j<3890 and not (1350<j<1490 or 2750<j<2840)
    if section=='C':
        if j<455 or j>4800:return False
        for k in (key,other):
            if k.startswith('F') and j>870:return False
            lo,hi=ctx['data']['tunnels'].get(k[0],(-50,-50))
            if lo-25<=j<=hi+25:return False
        return True
    return 610<j<2520

def build(ctx,runs):
    add=ctx['add']
    rng=np.random.default_rng(45304)
    for p,u,w in runs:
        # Centre channel and twin pipes on a narrow concrete footing.
        def profile(section,material):
            v=np.stack([p+x*u+[0,0,h] for x,h in section],axis=1)
            n=len(section)
            j=(np.arange(len(p)-1)[:,None]*n+np.arange(n-1)).ravel()
            add(v.reshape(-1,3).tolist(),np.stack([j,j+1,j+n+1,j+n],1).tolist(),material)
        profile([(-.31,-.06),(-.31,.08),(-.09,.08),(-.09,-.06)],'duct')
        profile([(-.07,-.05),(-.07,.06),(-.025,.06),(-.025,.012),
                 (.195,.012),(.195,.06),(.24,.06),(.24,-.05)],'drain')
        profile([(-.024,.016),(.194,.016)],'silt')
        for x in (-.255,-.15):
            profile([(x+.041*np.cos(a),.12+.041*np.sin(a))
                     for a in np.linspace(np.pi,-np.pi,9)],'cable')
        for j in range(1,len(p)-1,4):
            v=p[j]-.20*u[j]
            d=np.array([-u[j,1],u[j,0],0])
            strap=[v+x*u[j]+a*d+[0,0,z] for x,z in [(-.11,.08),(-.11,.17),(.11,.17),(.11,.08)] for a in (-.025,.025)]
            add(strap,[(a,a+2,a+3,a+1) for a in (0,2,4)],'clamp')
            if j%16==1:
                for k in range(7):
                    c=p[j]+.085*u[j]+k*.047*d+[0,0,.062]
                    add([c+a*u[j]+b*d for a,b in [(-.15,0),(.15,0),(.15,.02),(-.15,.02)]],[(0,1,2,3)],'clamp')
        # Sparse groups, with dry blades mixed in. Roots start below the stone surface.
        for j in range(1,len(p)-2,6):
            if w[j]<4.18 or rng.random()>.45:continue
            sign=rng.choice([-1,1])
            for k in range(9):
                t=rng.random()
                x=sign*rng.uniform(.39,min(.67,min(w[j:j+2])/2-1.58))
                v=p[j]*(1-t)+p[j+1]*t+x*u[j]
                h=rng.uniform(.09,.34)
                vertices=[]
                for a in np.arange(6)*np.pi/3:
                    d=np.array([np.cos(a),np.sin(a),0])
                    side=np.array([-d[1],d[0],0])*.013
                    root=v+d*.035
                    vertices.extend([root-side,root+side,root+d*h*.55+[0,0,h*rng.uniform(.6,1.2)]])
                add(vertices,[(i,i+1,i+2) for i in range(0,18,3)],rng.choice(['grass','olive','dry'],p=[.47,.35,.18]))
    ctx['finish']('E4 • line equipment')
