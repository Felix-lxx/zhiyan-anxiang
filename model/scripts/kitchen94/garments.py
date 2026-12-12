# Joined sleeve pattern. The body and two sleeves share the armhole edges and underarm seams.
layer('01e · 衣物 | Laundry')
for j in range(4):
    m=mat('洗旧棉布'+str(j),'926354',.85,0,'workshirt%d.jpg'%j,nrm='workshirt')
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Sheen Weight'].default_value=.19
    p.inputs['Specular IOR Level'].default_value=.21
mat('贝扣','b9af91',.45)
mat('旧棉线','9e7c65',.83)
def shirt(j,pos,ang,length,slen):
    m='洗旧棉布'+str(j)
    head=group(['砖红开衫','旧格衬衣','蓝工作服'][j],ward,(0,pos,0))
    cloth=group('肩缝',head,O,ang)
    arc=[(.021*cos(t),0,-.003+.021*sin(t)) for t in [pi*(.04+.99*i/16) for i in range(17)]]
    line(head,'弯钢丝挂钩',arc+[(-.017,0,-.02),(-.004,0,-.036),(.0,0,-.048),(0,0,-.088)],.00225,'锌',10)
    # wire runs below neckline, inside shoulder panels
    for k in range(4):ring(head,(0,0,-.064-k*.0036),.0029,.00113,'铜旧')
    line(cloth,'包胶衣撑',[(x,0,z) for x,z in [(0,-.083),(-.052,-.121),(-.138,-.162),(-.17,-.195),(-.171,-.206),(-.161,-.213),(0,-.216),(.161,-.213),(.171,-.206),(.17,-.195),(.138,-.162),(.052,-.121)]],.0028,'锌',9,True)
    seed=1.45*j+.31
    def x0(t):return .005*sin(t*5+seed)+.009*t*sin(seed*4)
    def wave(x,t):
        return .011*sin(54*x+.6*sin(11*t+seed)+3*seed)+.006*sin(131*x-4.3*t+seed)+.002*sin(263*x+4*t)+.0036*sin(21*x-46*t+2*seed)*sin(pi*t)
    pts=[];faces=[];uv=[]
    def vert(x,y,z,u,v):
        pts.append((x,y,z));uv.append((u,v));return len(pts)-1
    def linkrings(a,b):
        assert len(a)==len(b)
        for i in range(len(a)):faces.append((a[i-1],b[i-1],b[i],a[i]))
    # Shoulder yoke with rising back and dropped neckline.
    for h in range(25):
        t=h/24;row=[]
        for i in range(160):
            x=1-abs(i/40-2)
            s=-1 if i<80 else 1
            q=sin(min(1,t*2.0)*Q)
            w=.061+.169*q
            xx=x*w
            edge=min(1,sqrt(max(0,1-abs(x)**6)))
            neck=-.058-(.067 if s<0 else .009)*sqrt(max(0,1-x*x))-.017*abs(x)
            dz=neck+(-.261-neck)*t-.028*(1-(2*t-1)**2)*x*x
            depth=.037*sqrt(max(0,1-x*x))*(1-q)+.042*q*edge
            yy=depth*s+wave(xx,t*.29)*q-.009*t
            row.append(vert(x0(t*.29)*q+xx,yy,dz,(xx+.24)/.46,1+dz/.49))
        if h:linkrings(prev,row)
        else:neckline=row
        prev=row
    def at(i):return V(pts[i])
    def inner(a,b):
        mm=[]
        for k in range(1,10):
            x,y,z=at(a).lerp(at(b),k/10)
            mm.append(vert(x,y,z,(x+.24)/.46,1+z/.49))
        return mm
    # k=14,66 correspond to the two underarm seams
    l=inner(row[14],row[146]);rr=inner(row[66],row[94])
    belt=row[14:67]+rr+row[94:147]+l[::-1]
    cuffs=[row[146:]+row[:15]+l,row[66:95]+rr[::-1]]
    def body(f):
        return .1495+.004*f**2-.018*sin(f*pi)**.63
    rows=[belt]
    for h in range(1,55):
        f=h/54;t=.29+.71*f;row=[]
        for i,k in enumerate(belt):
            x,y,z=at(k)
            s=-1 if i<=52 else 1
            blend=min(1,f*6.5)
            xx=(x-x0(.29))/.1495
            x=xx*body(f)+x0(t)
            ds=.5-.5*cos(pi*min(1,abs(xx)))
            y1=s*(.043-.017*ds+.006*sin(14*t+seed+xx*6))+wave(x,t)-.009+.014*sin(f*4+seed)*f
            if 52<i<62 or i>114:
                frac=(i-52 if i<62 else i-114)/10
                y1=(2*frac-1)*(.026 if i<62 else -.026)+wave(x,t)-.009+.014*sin(f*4+seed)*f
                x+=.0028*sin(pi*frac)*(1 if i<62 else -1)
            y=y*(1-blend)+blend*y1
            z=-.261-(length-.261)*f+f*(.014*sin(2.6*xx+seed)+.007*sin(9*xx+seed-.5*f)+.003*sin(16*xx+seed))
            row.append(vert(x,y,z,(x+.24)/.46,1+z/.49))
        linkrings(rows[-1],row);rows.append(row)
    def edge(name,indices,rad=.0012,material=m,closed=False):
        line(cloth,name,[at(i) for i in indices],rad,material,7,closed)
    edge('双层下摆',rows[-1],.0023,closed=True)
    edge('领口包滚',neckline,.0023,closed=True)
    for side,hole in enumerate(cuffs):
        s=-1 if side==0 else 1
        prev=hole;seam=[prev[0]]
        for h in range(1,42):
            row=[]
            f=h/41;dz=(slen-.261)*f
            blend=min(1,f*4.4)
            for i,k in enumerate(hole):
                old=at(k)
                a=tau*(i/38+(.36 if side==0 else -.13))
                # phase from the actual position around the shoulder
                a=atan2(old.y+.009-wave(old.x-x0(.29),.29),old.x-x0(.29)-.19*s)
                a+=.38*sin(f*2.6+side)*f
                rad=(.033-.005*f+.0035*sin(f*28+seed+cos(a)*2)+.0027*sin(a*6-f*3.2))
                if f>.89:rad=.032+.002*sin(4*a)
                x=x0(.29+.71*f)+s*(.201-.007*sin(pi*f)-.009*f)+cos(a)*rad
                y=-.008-.06*f+.026*sin(f*4.2+seed+side)*f+sin(a)*rad*1.17
                z=-.261-dz+f*(.006*cos(a-seed)+s*.007+.002*sin(a*4+2))
                row.append(vert(old.x*(1-blend)+x*blend,old.y*(1-blend)+y*blend,z,.32+.49*(i/38),1+z/.49))
            linkrings(prev,row);prev=row;seam.append(row[0])
            if h==37:edge('袖口接线',row,.0012,closed=True)
        edge('卷边袖口',row,.002,closed=True)
        edge('双针袖迹',seam,.00096)
        p=min(map(at,row),key=lambda v:v.y)
        if j!=1:cy(cloth,'袖扣',p+V((0,-.002,.015)),.0046,.0027,'贝扣',16,(Q,0,0))
    garment=mesh('连肩棉衣',cloth,pts,faces,m,uv=uv,sm=True,thin=True)
    def stripe(title,patch,off=.0016,matname=m):
        vs=[at(idx)+V((0,-off,0)) for sub in patch for idx in sub]
        tx=[uv[idx] for sub in patch for idx in sub]
        ob=mesh(title,cloth,vs,grid(len(patch[0]),len(patch))[::-1],matname,uv=tx,sm=True,thin=True)
        for p in ob.data.polygons:p.flip()
        return vs
    top=[list(range(160*k,160*k+80)) for k in range(25)]
    mid=[q[38:43] for q in top]+[q[24:29] for q in rows[1:]]
    stripe('双折门襟',mid,.0022)
    for k in (0,-1):line(cloth,'锁边',[at(q[k])+V((0,-.0022,0)) for q in mid],.00096,m,6)
    for k in range(6,len(mid)-1,12):
        p=at(mid[k][2])+V((0,-.0045,0))
        cy(cloth,'四眼扣',p,.006,.0026,'贝扣' if j!=2 else '乌木扣',18,(Q,0,0),.0006)
        for x in [-.0017,.0017]:cy(cloth,'扣眼',p+V((x,-.00136,0)),.00064,.00022,'褐',8,(Q,0,0))
    patch=[q[32:49] for q in rows[1:13]]
    stripe('斜纹贴袋',patch,.0026)
    line(cloth,'袋口滚边',[at(i)+V((0,-.003,0)) for i in patch[0]],.0018,m,8)
    for s in (-1,1):
        # folded collar leaves conform to the yoke, curling out at each point
        vs=[];tx=[]
        for k in range(13):
            for i in range(13):
                t=k/12;u=i/12
                h=round(3+12*t);ix=(.09+.67*u)*(1-.55*t)+.235*t
                v=at(top[h][40+round(s*ix*39)])
                v.y-=.006+.017*sin(pi*u)*(.51+.49*t)+.003*t
                v.z+=.014*(1-t)+.032*t*(1-u)
                vs.append(v);tx.append((u*.21,t*.22))
        fs=grid(13,13)
        mesh('折领',cloth,vs,[q[::-1] for q in fs] if s>0 else fs,m,sm=True,uv=tx,thin=True)
        line(cloth,'翻领边',vs[-13:],.0015,m,8)
    cloth.scale=(.87+.03*j,.92,1)
    return head
laundry=[shirt(0,.438,-1.015,.756,.684),shirt(1,.734,-.994,.679,.417),shirt(2,.964,-1.013,.799,.758)]
