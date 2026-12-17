"""Cycles counterparts for the shared landscape atlas and metre-scale ground maps."""
import bpy
import numpy as np

def configure(k,tree,shader,mesh,root,coords,colors,paint):
    def node(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    link=tree.links.new
    def product(a,b,amount):
        mul=node('MixRGB',-360,60)
        mul.blend_type='MULTIPLY'
        mul.inputs[0].default_value=amount
        link(a,mul.inputs[1])
        link(b,mul.inputs[2])
        return mul.outputs[0]
    def image(name):
        tex=node('TexImage',-840,80)
        tex.image=bpy.data.images.load(str((root/(name+'.png')).resolve()),check_existing=True)
        if not tex.image.packed_file:tex.image.pack()
        return tex
    if k==28:
        uv=mesh.uv_layers.new()
        tile=np.column_stack(((colors>>16)&255,(colors>>8)&255))/255
        uv.data.foreach_set('uv',tile.astype('f').ravel())
        tex=image('LeafSpray')
        link(node('TexCoord',-1120,80).outputs['UV'],tex.inputs['Vector'])
        link(tex.outputs[0],shader.inputs['Base Color'])
        link(tex.outputs['Alpha'],shader.inputs['Alpha'])
        link(tex.outputs[0],shader.inputs['Emission Color'])
        shader.inputs['Emission Strength'].default_value=.18
        return
    if k in (23,24):
        uv=mesh.uv_layers.new()
        tile=np.column_stack((colors&4095,(colors>>12)&4095))/256
        uv.data.foreach_set('uv',tile.astype('f').ravel())
        tex=image('HouseBays' if k==23 else 'CityBays')
        link(node('TexCoord',-1120,80).outputs['UV'],tex.inputs['Vector'])
        color=tex.outputs[0]
        rough=.54
        amount=.008
    else:
        coord=node('TexCoord',-1400,50).outputs['Object']
        noise=node('TexNoise',-880,-350)
        link(coord,noise.inputs[0])
        noise.inputs['Scale'].default_value={2:.46,6:12,25:5,26:2.5,27:8}[k]
        noise.inputs['Detail'].default_value=4
        color=paint
        rough=.87
        amount=.016
        if k in (2,6):
            scale=node('VectorMath',-1120,70)
            scale.operation='SCALE'
            scale.inputs['Scale'].default_value=1/(2.5 if k==6 else 8)
            link(coord,scale.inputs[0])
            tex=image('CrownLeaves' if k==6 else 'VergeSoil')
            tex.projection='BOX'
            tex.projection_blend=.32
            link(scale.outputs[0],tex.inputs['Vector'])
            color=product(paint,tex.outputs[0],.66) if k==6 else tex.outputs[0]
            amount=.048 if k==6 else .021
        if k==26:
            shader.inputs['Coat Weight'].default_value=.62
            rough=.22
            amount=.022
        color=product(color,noise.outputs[0],.32)
    bump=node('Bump',-240,-270)
    bump.inputs['Distance'].default_value=amount
    bump.inputs['Strength'].default_value=.59
    link(color if k in (23,24,6,2) else noise.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],shader.inputs['Normal'])
    link(color,shader.inputs['Base Color'])
    shader.inputs['Roughness'].default_value=rough
