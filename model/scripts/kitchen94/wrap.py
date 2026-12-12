# Phase wrap precedes trig evaluation to avoid growing floating point error
import bpy as b
from pathlib import Path
for mat in b.data.materials:
    if not mat.name.startswith(('油烟0','火焰体积')) or not mat.node_tree: continue
    nt=mat.node_tree
    for ph in list(nt.nodes):
        if ph.type!='MATH' or ph.operation!='ADD' or ph.inputs[1].is_linked:continue
        key=ph.inputs[1]
        b.context.scene.frame_set(1)
        first=key.default_value
        b.context.scene.frame_set(289)
        last=key.default_value
        if abs(first-last)<1:continue
        dist=round((first-last)/6.28318530718)
        wr=nt.nodes.new('ShaderNodeMath');wr.operation='FRACT';wr.location=(ph.location.x-335,ph.location.y-237)
        sc=nt.nodes.new('ShaderNodeMath');sc.operation='MULTIPLY_ADD';sc.location=(ph.location.x-167,ph.location.y-236)
        sc.inputs[1].default_value=-dist*6.283185307179586
        sc.inputs[2].default_value=first
        nt.links.new(wr.outputs[0],sc.inputs[0]);nt.links.new(sc.outputs[0],key)
        for i in range(289):
            wr.inputs[0].default_value=i/288
            wr.inputs[0].keyframe_insert('default_value',frame=i+1)
        print('Wrapped',mat.name,dist)
s=b.context.scene
s.frame_set(1);s.sync_mode='FRAME_DROP'
s.frame_preview_start=1;s.frame_preview_end=288;s.use_preview_range=True
s.cycles.use_animated_seed=False
s.render.filepath='//帧序列/厨房_'
b.context.preferences.filepaths.save_version=0
for a in b.data.screens:
    for area in a.areas:
        if area.type=='VIEW_3D':
            v=area.spaces.active
            v.shading.show_object_outline=False
            v.region_3d.view_camera_zoom=5
b.ops.wm.save_as_mainfile(filepath=b.data.filepath,compress=True)
