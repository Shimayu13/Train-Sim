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
        # Reduce harsh card-on-card shadows without losing the visible silhouette.
        path=node('LightPath',-850,-220)
        weight=node('Math',-630,-250)
        weight.operation='MULTIPLY_ADD'
        link(path.outputs['Is Shadow Ray'],weight.inputs[0])
        weight.inputs[1].default_value=-.68
        weight.inputs[2].default_value=1
        alpha=node('Math',-410,-250)
        alpha.operation='MULTIPLY'
        link(tex.outputs['Alpha'],alpha.inputs[0])
        link(weight.outputs[0],alpha.inputs[1])
        # Thin leaves scatter light through both sides. Keep the silhouette
        # outside the scattering mix, so holes stay fully transparent.
        shader.inputs['Roughness'].default_value=.95
        shader.inputs['Specular IOR Level'].default_value=.08
        link(tex.outputs[0],shader.inputs['Emission Color'])
        shader.inputs['Emission Strength'].default_value=.58
        back=node('BsdfTranslucent',-140,380)
        link(tex.outputs[0],back.inputs['Color'])
        scatter=node('MixShader',330,130)
        scatter.inputs[0].default_value=.46
        link(shader.outputs[0],scatter.inputs[1])
        link(back.outputs[0],scatter.inputs[2])
        cutout=node('MixShader',540,130)
        link(alpha.outputs[0],cutout.inputs[0])
        link(node('BsdfTransparent',310,-120).outputs[0],cutout.inputs[1])
        link(scatter.outputs[0],cutout.inputs[2])
        output=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
        output.location=(790,130)
        link(cutout.outputs[0],output.inputs['Surface'])
        return
    if k in (23,24):
        if mesh is not None:
            uv=mesh.uv_layers.new()
            tile=np.column_stack((colors&4095,(colors>>12)&4095))/256
            uv.data.foreach_set('uv',tile.astype('f').ravel())
        tex=image('HouseBays' if k==23 else 'CityBays')
        link(node('TexCoord',-1120,80).outputs['UV'],tex.inputs['Vector'])
        color=tex.outputs[0]
        # Cool panes have a positive blue-red difference in linear RGB.
        sep=node('SeparateColor',-640,410)
        link(color,sep.inputs[0])
        delta=node('Math',-460,410)
        delta.operation='SUBTRACT'
        link(sep.outputs[2],delta.inputs[0])
        link(sep.outputs[0],delta.inputs[1])
        mask=node('MapRange',-250,460)
        link(delta.outputs[0],mask.inputs[0])
        for i,v in enumerate((.018,.075,.74,.17),1):
            mask.inputs[i].default_value=v
        link(mask.outputs[0],shader.inputs['Roughness'])
        rough=.74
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
        if k==27:
            # Narrow seams and broad weathering in metre coordinates.
            wave=node('TexWave',-830,370)
            wave.bands_direction='X'
            wave.inputs['Scale'].default_value=2.1
            link(coord,wave.inputs['Vector'])
            ramp=node('ValToRGB',-590,370)
            link(wave.outputs[0],ramp.inputs[0])
            ramp.color_ramp.elements[0].color=(.52,.49,.46,1)
            ramp.color_ramp.elements[1].position=.065
            color=product(color,ramp.outputs[0],.85)
            patch=node('TexNoise',-860,650)
            patch.inputs['Scale'].default_value=.63
            patch.inputs['Detail'].default_value=5
            link(coord,patch.inputs[0])
            color=product(color,patch.outputs[0],.45)
            amount=.026
            rough=.63
        if k==26:
            shader.inputs['Coat Weight'].default_value=.62
            rough=.22
            amount=.022
        color=product(color,noise.outputs[0],.32)
    bump=node('Bump',-240,-270)
    bump.inputs['Distance'].default_value=amount
    bump.inputs['Strength'].default_value=.59
    link(ramp.outputs[0] if k==27 else color if k in (23,24,6,2) else noise.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],shader.inputs['Normal'])
    link(color,shader.inputs['Base Color'])
    shader.inputs['Roughness'].default_value=rough
