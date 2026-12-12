"""Keep the accepted courtyard and refine its green entrance paint and sports equipment."""
from pathlib import Path
import sys,tempfile,bpy
from mathutils import Vector
here=Path(__file__).resolve().parent;sys.path.insert(0,str(here))
from courtyard_mesh import M
from courtyard_park_sports import park
from courtyard_pavement_canopy import replace_map
cache=Path(tempfile.gettempdir())/'zhiyan-amenities'
s=bpy.context.scene;M.update({m.name:m for m in bpy.data.materials})
for leaf,kind in [('宽扇','main'),('子扇','side')]:
    m=M['老单元门 · '+leaf+'绿漆'];replace_map(m,'Base Color',cache/('subdued-green-'+kind+'.jpg'))
park(s,cache)
studio=bpy.data.collections['展示相机与日光']
def cam(n,p,target,lens,scale=None):
    data=bpy.data.cameras.new(n);ob=bpy.data.objects.new(n,data);studio.objects.link(ob);ob.location=p
    ob.rotation_euler=(Vector(target)-Vector(p)).to_track_quat('-Z','Y').to_euler()
    data.lens=lens
    if scale:data.type='ORTHO';data.ortho_scale=scale
cam('验收 · 健身区全貌',(-16.2,-11.3,16.1),(-6.41,-26.5,.62),37,19.8)
cam('验收 · 漫步机踏板和轴承',(-7.33,-21.88,1.57),(-9.80,-24.01,.89),39)
cam('验收 · 球台边角和网架',(-7.50,-26.12,2.26),(-4.65,-29.62,.94),43)
dest=Path(bpy.data.filepath).with_stem('小区场景_全区自由浏览_设施精修_门色与健身区')
s.render.filepath='//../images/'+dest.stem+'_全景.png'
bpy.context.preferences.filepaths.save_version=0
bpy.data.orphans_purge(do_recursive=True);bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
print('SPORTS SAVED',dest,flush=True)
