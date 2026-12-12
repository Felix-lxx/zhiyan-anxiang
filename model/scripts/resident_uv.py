"""Extract physical-space masks for selectively refinishing CC0 car and bin textures."""
import sys,json,struct
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from resident_sources import models
out=Path(tempfile.gettempdir())/'zhiyan-reference-detail'
for key in ('family','luxury','wheelie'):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(models[key]))
    ob=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    mesh=ob.data;mesh.calc_loop_triangles();uv=mesh.uv_layers.active
    positions=np.array([tuple(ob.matrix_world@v.co) for v in mesh.vertices],dtype='float32')
    lo=positions.min(0);hi=positions.max(0)
    print(key,'min',lo,'max',hi,flush=True)
    positions=(positions-lo)/(hi-lo)
    tc=[];xyz=[];normal=[]
    transform=ob.matrix_world.to_3x3().inverted().transposed()
    for tri in mesh.loop_triangles:
        tc.append([tuple(uv.data[i].uv) for i in tri.loops])
        xyz.append(positions[list(tri.vertices)].mean(axis=0))
        normal.append(tuple((transform@tri.normal).normalized()))
    np.savez_compressed(out/(key+'-spatial.npz'),uv=np.asarray(tc,'f'),xyz=np.asarray(xyz,'f'),normal=np.asarray(normal,'f'))
