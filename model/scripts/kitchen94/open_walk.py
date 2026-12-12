from pathlib import Path
import bpy,traceback
from mathutils import Vector
log=Path(__file__).resolve().with_name("opened_walk.txt")
log.write_text(bpy.data.filepath+"\n",encoding="utf-8")
def write(s):
    with log.open("a",encoding="utf-8") as f:f.write(s+"\n")
def start():
    try:
        win=bpy.context.window_manager.windows[0]
        s=win.scene
        modes=[("灶台自由视角",(-.04,-2.39,1.486),(1.46,-1.825,1.236),40),
               ("全屋自由视角",(.052,-4.63,1.108),(.02,-1.29,1.11),43),
               ("挂具自由视角",(.805,-3.215,1.352),(1.538,-2.241,1.343),78)]
        others=[w for w in bpy.data.workspaces if w!=win.workspace and any(a.type=="VIEW_3D" for screen in w.screens for a in screen.areas)]
        others.sort(key=lambda w:0 if w.name in ("Modeling","建模") else (1 if w.name in ("Sculpting","雕刻") else 2))
        for w,(name,eye,pivot,lens) in zip([win.workspace]+others,modes):
            w.name=name
            for screen in w.screens:
                for a in screen.areas:
                    if a.type!="VIEW_3D":continue
                    v=a.spaces.active
                    v.lock_camera=False
                    v.lock_object=None
                    v.lock_cursor=False
                    v.clip_start=.006
                    v.clip_end=100
                    v.lens=lens
                    v.overlay.show_overlays=False
                    v.overlay.show_relationship_lines=False
                    v.shading.type="SOLID"
                    v.shading.color_type="TEXTURE"
                    v.shading.show_object_outline=False
                    v.show_gizmo=True
                    v.show_region_ui=False
                    v.show_region_toolbar=False
                    r=v.region_3d
                    r.view_perspective="PERSP"
                    r.view_rotation=(Vector(pivot)-Vector(eye)).to_track_quat("-Z","Y")
                    r.view_location=pivot
                    r.view_distance=(Vector(pivot)-Vector(eye)).length
                    a.tag_redraw()
                    write(f"{w.name} {a.type} {r.view_perspective} {r.view_distance} lock_camera={v.lock_camera}")
        write(f"READY {win.workspace.name} {len(s.objects)} objects {win.scene.name}")
    except Exception:write(traceback.format_exc())
bpy.app.timers.register(start,first_interval=0.42)
