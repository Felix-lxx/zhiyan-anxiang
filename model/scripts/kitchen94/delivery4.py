B.context.view_layer.update()
print('hall ready',len(S.objects),flush=True)
if 'try' in sys.argv:
    S.cycles.samples=7;S.cycles.max_bounces=5;S.cycles.use_denoising=True
    S.render.resolution_percentage=100;S.render.use_persistent_data=True
    for item in D.collections:
        if item.name.startswith(('08','09')):item.hide_render=True
    def proof(n,loc,pivot,lens,w,h):
        S.camera=cam(n,loc,pivot,lens)
        S.render.resolution_x=w; S.render.resolution_y=h
        S.render.filepath=str(pic/(n+'.png'));B.ops.render.render(write_still=True)
    proof('衣帽与木门',(-.093,-2.367,1.474),(-1.073,.11,1.397),52,794,976)
    proof('入户',(.89,-2.407,1.304),(.04,-4.827,1.09),42,680,922)
    proof('衣架',(-.844,-.543,1.612),(-1.177,.421,1.531),38,720,812)
    proof('从餐桌看',(.052,-4.695,1.088),(-1.02,-.21,1.357),91,655,813)

if 'inspect' in sys.argv:include('checkhall')
include('playback4')
if 'export4' in sys.argv:
    surface_maps()
    faux=next(c for c in D.collections if c.name.startswith('09b'))
    smokec=next(c for c in D.collections if c.name.startswith('09 ·'))
    clean=S.view_layers[1]
    import textwrap
    exp=(base/'finish.py').read_text('utf-8-sig')
    exp=textwrap.dedent(exp[exp.index('    # Re-route'):])
    exec(compile(exp,'export4','exec'),globals())
