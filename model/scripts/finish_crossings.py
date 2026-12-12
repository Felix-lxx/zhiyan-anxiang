"""Apply the glazing, highway and walk surfaces and replace all four ramps on the approved assembly."""
from pathlib import Path
from mathutils import Vector
import bpy,sys,math,tempfile,random,json
from math import sin,cos,pi
sys.path.insert(0,str(Path(__file__).parent))
from courtyard_mesh import Batch, M, mat
from courtyard_fixture_repair import maps
from courtyard_pavement_canopy import replace_map
cache=Path(tempfile.gettempdir())/'zhiyan-aged-surfaces'
sc=bpy.context.scene
src=Path(bpy.data.filepath)
title='小区场景_全区自由浏览_设施精修_岗亭玻璃与路面'
dest=src.with_name(title+'.blend')
M.update({v.name:v for v in bpy.data.materials})
rng=random.Random(43571)
args=sys.argv[sys.argv.index('--')+1:]
mode=args[0]
def glazing():
    o=sc.objects['西侧入口 · 值班岗亭']
    me=o.data;uv=me.uv_layers.active
    glass=mat('岗亭 · 边缘积灰的透明窗玻璃','f3faf9',.086,0,rt=cache/'cx-pane-r.jpg')
    bs=glass.node_tree.nodes.get('Principled BSDF')
    bs.inputs['IOR'].default_value=1.465
    bs.inputs['Transmission Weight'].default_value=1.0
    bs.inputs['Alpha'].default_value=1.
    idx=me.materials.find('岗亭 · 积灰玻璃')
    assert idx>=0
    me.materials[idx]=glass
    # Both physical surfaces of each 4-mm pane share a single seal-to-seal roughness chart.
    panes={}
    for f in me.polygons:
        if f.material_index!=idx or f.area<.106:continue
        col=1 if abs(f.normal.x)>.8 else 0
        sign=1 if f.center[1-col]>0 else -1
        key=col,sign,round(f.center[col],3)
        tile=panes.setdefault(key,len(panes))
        pts=[me.vertices[me.loops[li].vertex_index].co for li in f.loop_indices]
        u0,u1=min(p[col] for p in pts),max(p[col] for p in pts)
        v0,v1=min(p.z for p in pts),max(p.z for p in pts)
        for p,li in zip(pts,f.loop_indices):
            a=(p[col]-u0)/(u1-u0);b=(p.z-v0)/(v1-v0)
            uv.data[li].uv=((tile%3+.004+.992*a)/3,1-(tile//3+.997-.994*b)/2)
    assert len(panes)==6
    o['独立窗玻璃']=6
    me.update()
    sc.objects['岗亭 · 值班照明'].data.energy=6.3
    inner=M['岗亭 · 旧米色内衬']
    inner.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.277,.282,.225,1)
    # Keep daylight through the closed windows even with the low viewport sample count.
    sc.cycles.max_bounces=9;sc.cycles.transmission_bounces=9
    print('GLASS',panes,flush=True)

def ground():
    for key,label in [('street','小区道路与消防车道'),('walk','人行道及楼门铺装')]:
        obj=sc.objects[label];m=obj.data.materials[0];nt=m.node_tree
        for chan,tail in [('Base Color',''),('Normal','-n'),('Roughness','-r')]:
            nd=replace_map(m,chan,cache/(('cx-finished-' if not tail else 'cx-')+key+tail+'.jpg'))
            if nd.inputs['Vector'].links:nd.inputs['Vector'].links[0].from_node.uv_map='场地'
            else:
                u=nt.nodes.new('ShaderNodeUVMap');u.uv_map='场地';nt.links.new(u.outputs['UV'],nd.inputs['Vector'])
        nt.nodes.get('Principled BSDF').inputs['Normal'].links[0].from_node.inputs['Strength'].default_value=.49 if key=='walk' else .34
    for key in ['01','02','04','05']:
        m=M['住宅散水 · '+key+'号楼浇筑缝与落水印']
        replace_map(m,'Base Color',cache/('cx-court-apron-'+key+'.jpg'))
    o=sc.objects['拼缝水泥路缘与种植池收边']
    for j,key in enumerate(['curb','landing']):
        m=o.data.materials[j].copy()
        m.name=['路侧缘石 · 泥水印与起砂','路侧缘石 · 老化压面'][j]
        o.data.materials[j]=m
        replace_map(m,'Base Color',cache/('cx-court-'+key+'.jpg'))
    print('GROUND',len(o.data.polygons)//5,flush=True)
    spalled_curb(o)

def spalled_curb(o):
    local=random.Random(236541)
    me=o.data;uv=me.uv_layers.active
    for m in me.materials:M[m.name]=m
    side,top=[m.name for m in me.materials]
    b=Batch();count=0
    for k in range(0,len(me.polygons),5):
        f=me.polygons[k]
        q=[me.vertices[i].co.copy() for i in f.vertices]
        if (q[1]-q[0]).length<(q[2]-q[1]).length:q=q[1:]+q[:1]
        L=min((q[1]-q[0]).length,(q[2]-q[3]).length)
        if L<.33 or local.random()>.24:
            for j in range(k,k+5):
                g=me.polygons[j]
                b.face([me.vertices[i].co for i in g.vertices],me.materials[g.material_index].name,[uv.data[i].uv[:] for i in g.loop_indices])
            continue
        count+=1
        if local.random()>.5:q=q[2:]+q[:2]
        cx=local.choice([.026,.98,local.uniform(.18,.8)])
        chip=local.uniform(.011,.041)
        area=local.uniform(.038,.11)/L
        cuts=sorted(set([0,1]+[min(1,max(0,cx+area*a)) for a in [-1,-.7,-.53,-.16,.14,.28,.51,.86,1.07]]))
        offset=local.uniform(.05,.74);v=local.uniform(.04,.91);prev=None
        for t in cuts:
            a=q[0].lerp(q[1],t);d=q[3].lerp(q[2],t)
            across=(d-a).normalized()
            drop=chip*max(0,1-abs(t-cx)/area)*local.uniform(.63,1.25)
            down=Vector((0,0,1))
            dep=min(.052,.003+drop)
            hull=[a-down*(a.z-.001),a-down*dep,a+across*dep*.33-down*dep*.49,a+across*dep,d-across*.003,d-down*.003,d-down*(d.z-.001)]
            def coat(pt):
                return (offset+t*L/6.4,v+(pt-a).dot(across)/3.4)
            def skin(pt):
                return (offset+t*L/7.45,.014+.96*pt.z/a.z)
            row=[(p,coat(p),skin(p)) for p in hull]
            if prev is not None:
                for j in range(6):
                    faces=[prev[j],row[j],row[j+1],prev[j+1]]
                    use=1 if j in (2,3,4) else 2
                    b.face([pt[0] for pt in faces],top if use==1 else side,[pt[use] for pt in faces])
            if t in (0,1):
                g=hull if not t else hull[::-1]
                b.face(g,side,[(offset+(p-a).dot(across)/7.45,.014+.96*p.z/a.z) for p in g])
            prev=row
    tmp=b.build('路沿 · 表层剥落',o.users_collection[0])
    o.data=tmp.data;bpy.data.objects.remove(tmp,do_unlink=True)
    o['局部崩角石段']=count
    print('CURB',count,flush=True)

def office():
    o=sc.objects['西侧入口 · 值班岗亭']
    b=Batch()
    face=mat('岗亭 · 发黄钟面','c3bda4',.66).name
    black='岗亭 · 旧胶条';steel='岗亭 · 斑驳铝框';blue='岗亭 · 旧蓝文件夹'
    ochre=mat('岗亭 · 牛皮纸','8a6e52',.77).name
    cx=-.796;y=-.128;z=1.928
    b.tube([(-.836,y,z),(cx,y,z)],.127,black,44)
    b.tube([(cx,y,z),(cx+.004,y,z)],.112,face,44)
    for j in range(12):
        a=j*pi/6
        b.tube([(cx+.005,y+r*sin(a),z+r*cos(a)) for r in (.087 if j%3==0 else .094,.103)],.003,black,6)
    for a,r in [(2.18,.069),(-1.06,.091)]:
        b.tube([(cx+.008,y,z),(cx+.008,y+r*sin(a),z+r*cos(a))],.0048,black,7)
    b.tube([(cx+.006,y,z),(cx+.016,y,z)],.009,steel,12)
    b.box((-.689,.447,1.163),(.289,.467,.025),steel)
    for q in (.268,.63):
        b.beam((-.823,q,.967),(-.59,q,1.15),.023,.019,steel)
    for i,col in enumerate((ochre,blue,blue,black,ochre)):
        base=.314+i*.071;height=[.29,.31,.31,.302,.279][i]
        b.box((-.68,base,1.1755+height*.5),(.228,.065,height),col)
        b.box((-.565,base,1.1755+height*.69),(.0025,.039,.085),face)
        b.tube([(-.565,base,1.227),(-.562,base,1.227)],.009,black,12)
    ob=b.build('岗亭 · 挂钟和交接班档案',o.users_collection[0]);ob.parent=o

def ramps():
    rubber=maps(cache,'cx-rubber','交通 · 旧硫化橡胶及褪色黄胶','72603b').name
    dark=mat('交通 · 拼缝侧面','292722',.89).name
    hole=mat('交通 · 沉孔积泥','191816',.92).name
    iron=mat('交通 · 氧化垫圈','635446',.65,.64).name
    steel=mat('交通 · 发暗锚栓','877663',.51,.71).name
    atlas=0
    for o in sorted([o for o in sc.objects if o.name.startswith('黑黄减速带 ')],key=lambda o:o.name):
        b=Batch()
        xx=sorted(set(round(v.co.x,6) for v in o.data.vertices))
        pitch=xx[2]-xx[0];n=len(xx)//2
        for j in range(n):
            # Crown flattens slightly under pressure at the two main wheel paths.
            a=xx[2*j]-(.004 if j else 0)
            c=xx[2*j+1]+(.004 if j<n-1 else 0)
            L=c-a;x0=.5*(a+c)
            R=.1685
            tire=math.exp(-((abs(x0)-.87)/.44)**2)
            h=.0495+rng.uniform(-.0014,.0013)-.0026*tire
            atlas=(atlas+1)%64
            if atlas%2!=j%2:atlas=(atlas+1)%64
            def panel(pts):
                uv=[((atlas%8+.011+.978*(p[0]-a)/L)/8,1-(atlas//8+.5-.97*p[1]/(R*2))/8) for p in pts]
                b.face(pts,rubber,uv)
            yh=.052
            # A crowned moulding with rounded shoulders and four mm of exposed base.
            def shape(x,y):
                t=abs(y)/R
                z=h if abs(y)<=yh else .005+(h-.005)*max(0,1-((abs(y)-yh)/(R-yh))**1.54)
                over=max(0,1-min(x-a,c-x)/.006)
                z-=over*.0038*min(1,z/.01)
                if j==0 or j==n-1:
                    end=(x-a if j==0 else c-x)
                    z*=.24+.76*min(1,end/.067)
                return (x,y,z)
            btm=-.0005
            ylist=[yh,.065,.083,.107,.131,.148,.161,R]
            xs=[a,a+.006]
            if j==0:xs.extend([a+.035,a+.068])
            if j==n-1:xs.extend([c-.068,c-.035])
            xs.extend([c-.006,c]);xs=sorted(xs)
            for s in (-1,1):
                for l,r in zip(xs,xs[1:]):
                    for y1,y2 in zip(ylist,ylist[1:]):
                        pts=[shape(l,s*y1),shape(r,s*y1),shape(r,s*y2),shape(l,s*y2)]
                        panel(pts if s>0 else pts[::-1])
                    pts=[shape(l,s*R),shape(r,s*R),(r,s*R,btm),(l,s*R,btm)]
                    b.face(pts if s>0 else pts[::-1],dark)
                x=a if s<0 else c
                ys=[-v for v in ylist[::-1]]+ylist
                for yl,yr in zip(ys,ys[1:]):
                    pts=[(x,yl,btm),(x,yr,btm),shape(x,yr),shape(x,yl)]
                    b.face(pts if s>0 else pts[::-1],dark)
            b.face([(a,-R,btm),(a,R,btm),(c,R,btm),(c,-R,btm)],dark)
            # Keep the fasteners below the tread. Each socket is built down into the crest.
            for l,r in zip(xs,xs[1:]):
                if r-l<.128:
                    panel([shape(l,-yh),shape(r,-yh),shape(r,yh),shape(l,yh)])
                    continue
                for left,right in [(l,x0),(x0,r)]:
                    cx=(left+right)*.5
                    boundary=[]
                    corners=[(left,-yh),(right,-yh),(right,yh),(left,yh)]
                    for p,q in zip(corners,corners[1:]+corners[:1]):
                        for ii in range(4):
                            f=ii/4;boundary.append((p[0]+(q[0]-p[0])*f,p[1]+(q[1]-p[1])*f,h))
                    def circle(rad,ht):
                        return [(cx+rad*cos(-.75*pi+i*pi/8),rad*sin(-.75*pi+i*pi/8),ht) for i in range(16)]
                    rings=[boundary,circle(.023,h),circle(.0191,h-.0028),circle(.018,h-.012)]
                    for no,(outer,inner) in enumerate(zip(rings,rings[1:])):
                        for ii in range(16):
                            jj=(ii+1)%16
                            face=[outer[ii],outer[jj],inner[jj],inner[ii]]
                            if no==0:panel(face)
                            else:b.face(face,dark if no==1 else hole)
                    b.face(rings[-1],hole)
                    b.tube([(cx,0,h-.0118),(cx,0,h-.0095)],.0152,iron,14)
                    b.tube([(cx,0,h-.0095),(cx,0,h-.0041),(cx,0,h-.0034)],[.0106,.0106,.009],steel if rng.random()>.2 else iron,6)
            # Low moulded herringbone on both slopes. It wears out first in a wheel path.
            for sign in (-1,1):
                for k in range(6):
                    x=a+L*(.119+k*.152)
                    if (j==0 and k==0) or (j==n-1 and k==5):continue
                    if rng.random()<tire*.12:continue
                    lift=rng.uniform(.002,.0034)*(1-.6*tire)
                    row=None
                    for v in [.067,.071,.083,.107,.131,.141,.145]:
                        x1=x+sign*(1 if k<3 else -1)*(v-.106)*.35
                        y=sign*v
                        fac=.18 if v<.07 or v>.142 else 1.
                        shape_row=[]
                        for off,dz in [(-.008,0),(-.005,1),(.005,1),(.008,0)]:
                            p=shape(x1+off,y);shape_row.append((p[0],p[1],p[2]+lift*dz*fac+.00006))
                        if row:
                            for r in range(3):
                                pts=[row[r],row[r+1],shape_row[r+1],shape_row[r]]
                                panel(pts if sign>0 else pts[::-1])
                        row=shape_row
        tmp=b.build(o.name+' · 组装',o.users_collection[0]);o.data=tmp.data;bpy.data.objects.remove(tmp,do_unlink=True)
        o['分块数']=n;o['沉头螺栓数']=2*n
        print('RAMP',o.name,n,len(o.data.polygons),flush=True)
        assert not o.data.validate(verbose=False)
    bpy.context.view_layer.update()

def cameras():
    for key,eye,at,lens in [
        ('车道与步道',(18.14,-42.3,4.82),(13.19,-35.16,.11),51),
        ('减速带',(-8.25,-11.14,4.04),(-2.39,-8.13,.07),44),
        ('减速块细节',(-4.36,-8.2,1.15),(-2.4,-8.24,.046),54),
        ('沿街铺装',(14.5,-38.25,1.76),(11.52,-34.73,.101),43)]:
        n='现场 · '+key
        cam=bpy.data.cameras.new(n);cam.lens=lens;cam.clip_start=.046
        o=bpy.data.objects.new(n,cam);bpy.data.collections['展示相机与日光'].objects.link(o)
        o.location=eye;o.rotation_euler=(Vector(at)-Vector(eye)).to_track_quat('-Z','Y').to_euler()

if mode!='proof':
    if mode!='before':
        glazing();office();ground();ramps()
        bpy.data.orphans_purge(do_recursive=True)
    cameras();bpy.context.view_layer.update()
if mode=='save':
    assert src!=dest and not dest.exists()
    assert all(im.packed_file for im in bpy.data.images if im.users and im.source=='FILE')
    sc['本次精修']='岗亭玻璃、四处减速带、沥青车行道及人行铺装'
    sc.camera=sc.objects['参考图二 · 入口鸟瞰']
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
else:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='CUDA';prefs.get_devices()
    if any(d.type=='CUDA' for d in prefs.devices):
        for d in prefs.devices:d.use=d.type=='CUDA'
        sc.cycles.device='GPU'
    final=mode=='proof'
    sc.render.engine='CYCLES';sc.cycles.samples=26 if final else 8
    sc.cycles.use_denoising=True;sc.cycles.use_adaptive_sampling=True
    sc.render.resolution_percentage=100 if final else 52
    sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB'
    sc.render.use_persistent_data=True
    sizes={'保安亭':(1240,1080),'减速带':(1460,810),'减速块细节':(1280,820),'岗亭值班窗':(1220,890),'沿街铺装':(1440,860),'入口鸟瞰':(1920,1080)}
    for tag in args[1:]:
        sc.camera=sc.objects['现场 · '+tag if tag!='入口鸟瞰' else '参考图二 · 入口鸟瞰']
        sc.render.resolution_x,sc.render.resolution_y=sizes.get(tag,(1540,850))
        path=src.parents[1]/'images'/(title+'_'+tag+'.png') if final else cache/('cx-'+mode+'-'+tag+'.png')
        sc.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        print('PROOF',path,flush=True)
