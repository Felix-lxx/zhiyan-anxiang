from pathlib import Path
import bpy as b,traceback
p=Path(__file__).with_name('review5_status.txt')
p.write_text(b.data.filepath+'\n',encoding='utf8')
def log(t):
    with p.open('a',encoding='utf8') as f:f.write(str(t)+'\n')
def go():
    try:
        win=b.context.window_manager.windows[0]
        if win.workspace.name!='餐区验收':
            win.workspace=b.data.workspaces['餐区验收']
            return .28
        for ws in b.data.workspaces:
            if ws.name not in ['餐区验收','烟火动画','入户门','门廊衣物','全屋漫游','挂具']:continue
            if hasattr(ws,'object_mode') and not ws.is_property_readonly('object_mode'):ws.object_mode='OBJECT'
            for screen in ws.screens:
                for a in screen.areas:
                    if a.type!='VIEW_3D':continue
                    sp=a.spaces.active;sp.lock_camera=False;sp.region_3d.view_perspective='PERSP'
                    if ws.name in ['餐区验收','烟火动画','入户门','门廊衣物']:
                        sp.shading.type='RENDERED'
                        sp.shading.use_scene_lights_render=True
                        sp.shading.use_scene_world_render=True
                    a.tag_redraw()
                    log([ws.name,sp.shading.type,sp.region_3d.view_perspective,sp.lock_camera])
        log(('READY',win.screen.is_animation_playing,win.workspace.name,win.scene.eevee.taa_samples))
    except Exception:log(traceback.format_exc())
b.app.timers.register(go,first_interval=.35)
