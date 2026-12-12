from pathlib import Path
import bpy as B,sys
exec(Path(__file__).with_name('dining5.py').read_text('utf-8-sig'))
assert not any(a.name.startswith('露木') for a in S.objects)
assert not any(a.source=='FILE' and a.users and not a.packed_file for a in D.images)
assert len(D.scenes)==2 and S.render.fps==24 and S.frame_preview_start==1 and S.frame_preview_end==288
assert sum(len(a.data.uv_layers)>1 for a in S.objects if a.type=='MESH')>=137
for key in ['黄玻璃','青玻璃','白玻璃','褐玻璃','绿玻璃','杯','老玻璃','玻璃']:
    assert D.materials[key].surface_render_method=='BLENDED'
    for engine in ('CYCLES','EEVEE'):
        assert D.materials[key].node_tree.get_output_node(engine)
print('saved file clean',B.data.filepath,flush=True)
if 'recheck' in sys.argv:
    shot('餐区验收',(1.007,-2.758,1.123),(-1.124,-2.596,.997),24.6,1,32,1536)
    for frame in [1,71,289]:
        shot('回环%03d'%frame,(-.032,-2.004,1.541),(1.52,-1.57,1.266),31,frame,6,608)
if 'cycles5' in sys.argv:
    S=D.scenes[1];B.context.window.scene=S
    S.cycles.samples=12;S.cycles.use_denoising=True
    shot('餐区渲染',(1.007,-2.758,1.123),(-1.124,-2.596,.997),24.6,1,16,1296)
