# Furniture finish and physical props. Work in cabinet/stool-local metres.
layer('07e · 生活细节 | Home')
clear_parts(*[a for a in list(D.objects) if (a.type=='MESH' and a.name.startswith(('墙根潮气','渗痕','灰斑','溅痕','柜脚积垢','水印','水迹','门顶积灰','门套'))) or (a.type=='EMPTY' and a.name.startswith('搭巾'))],bag,*pick(cal,'挂历纸','山水'),*list(fug.children))
B.context.view_layer.update()
def refinish():
    floor=D.objects['磨旧陶砖']
    floor.data.materials[0]=surface('水磨陶砖','kitchenfloor',normal=.72)
    for l in floor.data.loops:
        v=floor.data.vertices[l.vertex_index].co
        floor.data.uv_layers.active.data[l.index].uv=(.5+v.x/3.12,.5+v.y/4.83)
    paintset=[mat('老漆面'+str(i),'c6b493',.48,tex='distress%d.jpg'%i,nrm='distress') for i in range(6)]
    k=0
    for a in list(D.objects):
        if a.type!='MESH':continue
        if a.name.startswith(('地脚','底脚')) and a.parent in (right,back):
            a.data.materials[0]=mats['锈咬钢']
        if not a.name.startswith(('门扇','屉面')) or not a.active_material.name.startswith('漆') or a.matrix_world.translation.z>1:continue
        a.data.materials[0]=paintset[k%6];k+=1
        for l in a.data.uv_layers.active.data:
            if a.location.x<0:l.uv.x=1-l.uv.x
            if a.name.startswith('屉面'):l.uv.y=.48+l.uv.y*.52
    p=mats['老玻璃'].node_tree.nodes.get('Principled BSDF')
    for key,t in [('Transmission Weight',0),('Coat Weight',0),('Specular IOR Level',.041),('Alpha',.068)]:p.inputs[key].default_value=t
refinish()
mat('年纸','a22b20',.69,tex='redpaper.jpg');mat('六月','ddd3ba',.79,tex='june.jpg');mat('纸页','b9a884',.82);mat('折痕','c79450',.61)
def printed():
    def page(n,z0,z1,t0,t1,y0,m,bend=0):
        vs=[];uv=[]
        for j in range(35):
            t=j/34
            for i in range(39):
                u=i/38; x=(u-.5)*.378;z=z0+t*(z1-z0)
                curl=max(0,u-t-.728)**2*bend
                y=y0-.0023*(.4+.5*sin(13*u+z*6)+.25*cos(27*u+z*8))*(1.09-(z/.41)**2)-.003*exp(-((z+.11)/.072)**2)-curl
                vs.append((x-curl*.18,y,z+curl*.27));uv.append((u,t0+t*(t1-t0)))
        mesh(n,cal,vs,grid(39,35),m,uv=uv,sm=True,thin=True)
    page('山水纸本',-.396,.396,0,1,-.003,'山水挂历')
    for j in range(4):page('月历纸边',-.395,-.06+.00036*j,0,1,-.0034-j*.00052,'纸页',.016*j)
    page('甲戌年六月',-.395,-.057,0,1,-.00558,'六月',.187)
    vs=[];uv=[]
    for j in range(57):
        for i in range(57):
            a=i/28-1;b=j/28-1;x=(a+b)*.13;z=(b-a)*.13
            y=-.0012-.00087*cos(a*7+b*6)-.00065*sin(a*18-b*5)-.0011*exp(-abs(a)*44)-.0008*exp(-abs(b)*55)-.006*max(0,-z/.26)**11-.003*max(0,x/.26)**12
            vs.append((x,y,z));uv.append((.5+x/.524,.5+z/.524))
    mesh('洒金福字',fug,vs,grid(57,57),'年纸',uv=uv,sm=True,thin=True)
    fug.rotation_euler.y=.024
printed()
for j in range(2):
    fmat=mat('抹布'+str(j),'e5ccb4',.9,tex='dishrag%d.jpg'%j,nrm='dishrag%d'%j)
    fmat.node_tree.nodes.get('Principled BSDF').inputs['Sheen Weight'].default_value=.22
mat('包边线','b79880',.87)
def drape(parent,loc,kind):
    g=group('灶下棉巾' if kind else '洗碗巾',parent,loc)
    nx=83;vs=[];uv=[]
    # s is distance along the cloth, from the inner hem to the outer hem
    rad=.0243 if kind else .009
    path=[(-1+i/26,0) for i in range(26)]+[(i/24,1) for i in range(25)]+[(i/49,2) for i in range(1,50)]
    for j,(t,part) in enumerate(path):
        for i in range(nx):
            u=i/(nx-1);q=2*u-1
            d=abs(t) if part!=1 else 0
            phase=u*14.7+.85*sin(u*6.6+.28)+d*(.26+.49*q)+kind*.8
            ripple=.59*cos(phase)+.32*sin(phase*1.79+.2)+.18*sin(u*41+1.1+d*2.65)
            w=(.146 if kind else .127)*(1+d*(.49 if kind else .44))
            x=w*q*.5+d*(.024 if kind else -.017)+.005*sin(u*9.8+d*.85)
            edge=(.032*sin(3*u+.62)+.026*q+.007*sin(12*u-.7))*d
            offset=.0035+.004*ripple+.0012*sin(31*u)
            if part==0:
                if kind:
                    y=rad+offset+.006*d*ripple;z=-d*.224-.79*edge
                else:
                    y=d*(.134+.012*sin(3*u));z=rad+offset+.002*d*cos(phase)
            if part==1:
                angle=(t-.5)*pi if kind else t*Q
                y=-(rad+offset)*sin(angle);z=(rad+offset)*cos(angle)
            if part==2:
                y=-rad-offset-.0088*d-(.009+.016*d)*ripple*min(1,5.9*d)-.017*d*d*q*q
                z=-(.29 if kind else .324)*d-edge+.007*sin(7*d+u*3)*d+.007*d*q*q
            vs.append((x,y,z));uv.append((u,1-j/(len(path)-1)))
    mesh('重力褶边',g,vs,[f[::-1] for f in grid(nx,len(path))],'抹布'+str(kind),sm=True,uv=uv,thin=True)
    for i in (0,nx-1):line(g,'包边',vs[i::nx],.00127,'包边线',7)
    for row in (0,-1):line(g,'折缝',[vs[row*nx+i] for i in range(nx)],.00137,'包边线',7)
drape(right,(1.645,-.656,.692),1)
drape(back,(.902,-.611,.822),0)
