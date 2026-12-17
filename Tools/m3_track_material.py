"""Blender node groups for metre-scale track materials."""
from m3_track import BALLAST,CROWN,OXIDE,CONCRETE,PLATE

def configure(k,tree,shader,paint):
    def node(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    link=tree.links.new
    coord=node('TexCoord',-1540,-150).outputs['Object']
    def noise(scale,y):
        n=node('TexNoise',-1240,y)
        link(coord,n.inputs['Vector'])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=3.
        n.inputs['Roughness'].default_value=.68
        return n.outputs['Fac']
    def ramp(source,lo,hi,a,b,x,y):
        n=node('ValToRGB',x,y)
        for e,pos,value in zip(n.color_ramp.elements,(lo,hi),(a,b)):
            e.position=pos
            e.color=(value,value,value,1)
        link(source,n.inputs[0])
        return n.outputs[0]
    def combine(a,b,factor,x,y,mode='MULTIPLY'):
        n=node('MixRGB',x,y)
        n.blend_type=mode
        n.inputs[0].default_value=factor
        link(a,n.inputs[1])
        link(b,n.inputs[2])
        return n.outputs[0]
    def bump(height,distance,strength):
        n=node('Bump',-230,-380)
        n.inputs['Distance'].default_value=distance
        n.inputs['Strength'].default_value=strength
        link(height,n.inputs['Height'])
        link(n.outputs['Normal'],shader.inputs['Normal'])
    if k==BALLAST:
        # Cell pigment and distance to the fracture edge share the same seeds.
        def stone(feature,y):
            n=node('TexVoronoi',-1240,y)
            n.feature=feature
            n.inputs['Scale'].default_value=22.
            link(coord,n.inputs['Vector'])
            return n
        edge=stone('DISTANCE_TO_EDGE',-200)
        shape=ramp(edge.outputs['Distance'],.005,.235,.04,1,-940,-200)
        cells=stone('F1',220)
        tint=node('RGBToBW',-1010,220)
        link(cells.outputs['Color'],tint.inputs[0])
        shades=ramp(tint.outputs[0],.15,.85,.22,1,-800,220)
        fine=noise(115,-680)
        height=combine(shape,fine,.35,-580,-360)
        bump(height,.018,.82)
        pigment=combine(shades,shape,.57,-520,80)
        color=combine(paint,pigment,.88,-210,180)
        shader.inputs['Roughness'].default_value=.91
    else:
        # Scale, roughness, metallic, relief in metres, colour variation.
        scale,rough,metal,relief,mix={
            CROWN:(155,.225,.88,.00008,.15),
            OXIDE:(17,.78,.19,.0018,.74),
            CONCRETE:(52,.84,0,.0028,.51),
            PLATE:(43,.69,.52,.0008,.43)
        }[k]
        grain=noise(scale,-60)
        broad=noise(2.6,-520)
        height=combine(grain,broad,.18,-865,-320,'MIX')
        tint=ramp(height,.28,.72,.16,1,-620,-100)
        color=combine(paint,tint,mix,-240,170)
        bump(height,relief,.56)
        shader.inputs['Roughness'].default_value=rough
        shader.inputs['Metallic'].default_value=metal
    link(color,shader.inputs['Base Color'])
