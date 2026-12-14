"""Blender background script. Pass the supplied IMG_7090.PNG after -- to bake the facade UV tile."""
import bpy, sys
import numpy as np
from pathlib import Path

source=bpy.data.images.load(str(Path(sys.argv[sys.argv.index('--')+1]).resolve()))
assert tuple(source.size)==(2778,1940)
pixels=np.empty(2778*1940*4,np.float32)
source.pixels.foreach_get(pixels)
pixels=pixels.reshape(1940,2778,4)[::-1]
# Interior balcony bays, without map labels, roof or ground vegetation.
v,u=np.mgrid[0:128,0:256]/np.array([128,256])[:,None,None]
x=1211+u*185
y=179+u*17+v*(123+u*14)
i,j=x.astype(int),y.astype(int)
rgba=sum(pixels[j+b,i+a]*((1-abs(x-i-a))*(1-abs(y-j-b)))[:,:,None]
         for a in (0,1) for b in (0,1))
tile=bpy.data.images.new('OfunaBalcony',256,128,alpha=False,float_buffer=True)
tile.pixels.foreach_set(rgba[::-1].astype('f').ravel())
tile.filepath_raw=str(Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/OfunaBalcony.png').resolve())
tile.file_format='PNG'
tile.save()
