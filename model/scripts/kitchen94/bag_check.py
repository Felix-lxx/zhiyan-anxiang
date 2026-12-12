import bpy,bmesh,mathutils
from mathutils.bvhtree import BVHTree
from mathutils import Vector
a=bpy.data.objects['袋身']
bm=bmesh.new()
bm.from_mesh(a.data)
bmesh.ops.triangulate(bm,faces=list(bm.faces))
bm.faces.ensure_lookup_table()
tr=BVHTree.FromBMesh(bm)
bad=[(i,j) for i,j in tr.overlap(tr) if i<j and not set(bm.faces[i].verts).intersection(bm.faces[j].verts)]
print('BAG_SELF',len(bad),[tuple(round(x,4) for x in bm.faces[i].calc_center_median()) for i,j in bad[:4]])
print('BAG_SEAL',a.name,sum(e.is_boundary for e in bm.edges),sum(not e.is_manifold for e in bm.edges),bm.calc_volume(signed=True))
bm.free()
