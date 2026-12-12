# Run on a visible Blender window with the packed scene already loaded.
import bpy as b, traceback
from pathlib import Path
d=Path(__file__).resolve().parent
p=d/'review4_status.txt'
p.write_text(b.data.filepath+'\n',encoding='utf-8')
def log(msg):
    with p.open('a',encoding='utf-8') as f:f.write(str(msg)+'\n')
phase=0
def step():
    global phase
    try:
        win=b.context.window_manager.windows[0]
        if phase==0:
            if win.workspace.name!='烟火动画':
                win.workspace=b.data.workspaces['烟火动画']
                return .4
            for ws in b.data.workspaces:
                if ws.name not in ['烟火动画','门廊衣物','入户门','全屋漫游','挂具']:continue
                if hasattr(ws,'object_mode') and not ws.is_property_readonly('object_mode'):ws.object_mode='OBJECT'
                for scr in ws.screens:
                    for a in scr.areas:
                        if a.type!='VIEW_3D':continue
                        v=a.spaces.active
                        v.lock_camera=False;v.region_3d.view_perspective='PERSP'
                        if ws.name in ['烟火动画','门廊衣物','入户门']:
                            v.shading.type='RENDERED'
                            v.shading.use_scene_world_render=True
                            v.shading.use_scene_lights_render=True
                        a.tag_redraw()
                        log((ws.name,v.shading.type,v.region_3d.view_perspective,v.lock_camera))
            log((win.scene.name,win.scene.render.engine,win.scene.frame_preview_start,win.scene.frame_preview_end))
            phase=1
            return 1.6
        if phase==1:
            if win.workspace.name!='烟火动画':
                log('Workspace changed by user')
                return None
            if not win.screen.is_animation_playing:
                with b.context.temp_override(window=win,screen=win.screen):
                    log(str(b.ops.screen.animation_play(sync=True)))
            phase=2
            return 1.45
        log(('PLAY',win.screen.is_animation_playing,win.scene.frame_current,win.workspace.name))
        if win.workspace.name=='烟火动画' and phase in (3,6):
            area=max((a for a in win.screen.areas if a.type=='VIEW_3D'),key=lambda a:a.width*a.height)
            if area.spaces.active.shading.type=='RENDERED':
                reg=next(r for r in area.regions if r.type=='WINDOW')
                with b.context.temp_override(window=win,screen=win.screen,area=area,region=reg):
                    try:b.ops.screen.screenshot_area(filepath=str(d/('viewport4_%d.png'%phase)))
                    except Exception:log(traceback.format_exc())
        phase+=1
        if phase<=7:return 1.17
        log('READY')
    except Exception:log(traceback.format_exc())
b.app.timers.register(step,first_interval=.38)
