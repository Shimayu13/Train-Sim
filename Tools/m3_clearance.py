"""Probe the static Blender scene. Reports candidates for visual review only."""
import bpy,json,csv,sys
from pathlib import Path
from mathutils import Vector
root=Path('Local/M3')
tracks=json.loads((root/'tracks.json').read_text())
scene=bpy.context.scene
graph=bpy.context.evaluated_depsgraph_get()
out=root/'M4' if '--m4-review' in sys.argv else root/'Comparison' if '--comparison-review' in sys.argv else root/'Margin' if '--margin-review' in sys.argv else root/'Weathering' if '--wear-review' in sys.argv else root/'Skyline' if '--skyline-review' in sys.argv else root/'Grove' if '--grove-review' in sys.argv else root/'Lots' if '--lots-review' in sys.argv else root/'Homes' if '--homes-review' in sys.argv else root
with (out/'clearance.csv').open('w',newline='') as f:
    log=csv.writer(f)
    log.writerow(['line','m','side','height','distance','mesh'])
    for line,rows in tracks.items():
        count=0
        for m in range(5351):
            x,y,z,e,n,g,b,k=rows[m+50]
            pos=Vector((x,y,z))
            F=Vector((e,n,g)).normalized()
            R=F.cross(Vector((0,0,1))).normalized()
            U=R.cross(F)
            R,U=(R+b*U).normalized(),(U-b*R).normalized()
            def probe(origin,axis,limit,side,height):
                hit,where,_,_,obj,_=scene.ray_cast(graph,origin,axis,distance=limit)
                if hit:
                    log.writerow([line,m,side,height,round((where-origin).length,3),obj.name])
                return int(hit)
            for h in (.7,1.2,2.65,3.7):
                for side in (-1,1):
                    count+=probe(pos+h*U,side*R,1.46,side,h)
            for dx in (-1.25,0,1.25):
                count+=probe(pos+dx*R+.35*U,U,3.6,'up',dx)
        print('PROBE',line,count)
