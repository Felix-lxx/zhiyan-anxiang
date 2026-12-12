import bpy as b
from pathlib import Path
import traceback
here=Path(__file__).resolve().parent
pics=here.parents[2]/'images'/'厨房火灾'
marker=here/'opened.txt'
def log(s):
    with marker.open('a',encoding='utf8') as f:f.write(str(s)+'\n')
def setup():
    try:
        win=b.context.window_manager.windows[0]
        marker.write_text(b.data.filepath+'\n',encoding='utf8')
        ws=win.workspace;ws.name='模型编辑'
        names=[]
        for orig,title,pic in [('Modeling','绿萝近景','绿萝'),('Sculpting','厨房全景','日常全景'),('Texture Paint','灶台细节','灶墙无烟'),('Shading','调料瓶','调料特写'),('Animation','餐桌器物','餐桌器物'),('Rendering','窗边','窗边')]:
            try:
                w=b.data.workspaces.get(orig)
                if not w:continue
                screen=w.screens[0]
                a=max((a for a in screen.areas if a.type in ('VIEW_3D','IMAGE_EDITOR')),key=lambda a:a.width*a.height)
                a.type='IMAGE_EDITOR';sp=a.spaces.active;sp.image=b.data.images.load(str(pics/(pic+'.png')),check_existing=True)
                sp.show_region_ui=False;sp.show_region_toolbar=False;sp.use_image_pin=True
                w.name=title;names.append(w);log(title+' '+sp.image.name)
            except:log(traceback.format_exc())
        if names:win.workspace=names[0]
        b.app.timers.register(fit,first_interval=.65)
    except:log(traceback.format_exc())
def fit():
    try:
        win=b.context.window_manager.windows[0]
        a=max((a for a in win.screen.areas if a.type=='IMAGE_EDITOR'),key=lambda a:a.width*a.height)
        r=next(r for r in a.regions if r.type=='WINDOW')
        with b.context.temp_override(window=win,screen=win.screen,area=a,region=r):b.ops.image.view_all(fit_view=True)
        log('READY '+win.workspace.name+' '+a.spaces.active.image.name+' '+str(len(b.context.scene.objects)))
    except:log(traceback.format_exc())
b.app.timers.register(setup,first_interval=.65)
