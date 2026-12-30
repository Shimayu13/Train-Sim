"""Run with Blender --background --factory-startup --python Tools/m453_preview.py"""
import bpy, json, csv
from pathlib import Path
root = Path(__file__).resolve().parents[1]/'Local/M453'
meta = json.loads((root/'alignment.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
for line,color in [('tokaido',(1,.32,.04,1)),('yokosuka',(.05,.4,1,1))]:
    with (root/(line+'.csv')).open() as f:
        rows = [list(map(float,row)) for row in list(csv.reader(f))[1:] if float(row[0])>=5350]
    mat = bpy.data.materials.new(line)
    mat.diffuse_color = color
    for side in (-1,1):
        curve = bpy.data.curves.new(line,'CURVE')
        curve.dimensions = '3D'
        curve.bevel_depth = .035
        curve.bevel_resolution = 0
        spline = curve.splines.new('POLY')
        spline.points.add(len(rows)-1)
        for point,(_,x,y,tx,ty,z,*_) in zip(spline.points,rows):
            point.co = (x+side*.5685*ty,y-side*.5685*tx,z,1)
        curve.materials.append(mat)
        bpy.context.collection.objects.link(bpy.data.objects.new(line,curve))
    for name,pair in list(meta[line]['platforms'].items())+[(f'Tunnel {i}',t) for i,t in enumerate(meta[line]['tunnels'])]:
        for s in pair:
            marker = bpy.data.objects.new(f'{line} {name} {s}m',None)
            row = rows[s-5350]
            marker.location = row[1],row[2],row[5]
            marker.empty_display_size = 4
            bpy.context.collection.objects.link(marker)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        view = area.spaces.active
        view.clip_end = 50000
        view.region_3d.view_location = (4300,9000,0)
        view.region_3d.view_distance = 12500
        view.region_3d.view_rotation = (1,0,0,0)
        view.region_3d.view_perspective = 'ORTHO'
        view.shading.color_type = 'MATERIAL'
bpy.data.texts.new('Sources').write(meta['credit'])
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Totsuka-Yokohama.blend'))
