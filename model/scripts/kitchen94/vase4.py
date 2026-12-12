mat('橘','ce701d',.55)
layer('07f · 瓷器与花束 | Cut flowers')
vase=D.objects['插花']
clear_parts(*pick(vase,'贴花','花瓶','卷边'))
mat('青花折枝菊','d4d4c7',.246,tex='chrysanthemum.jpg')
profile=[(.053,.000),(.061,.0009),(.062,.005),(.061,.011),(.064,.017),(.07,.036),(.075,.065),(.078,.094),(.078,.124),(.076,.144),(.07,.159),(.06,.169),(.049,.175),(.043,.18),(.041,.186),(.041,.197),(.044,.217),(.048,.231),(.051,.236),(.055,.237),(.056,.241),(.054,.244),(.049,.244),(.043,.23),(.038,.214),(.035,.19),(.038,.176),(.047,.168),(.066,.148),(.07,.123),(.07,.077),(.052,.014)]
ob=lat(vase,'青花釉瓷瓶',O,profile,'青花折枝菊',80)
maps=ob.data.uv_layers.new(name='UVMap')
for f in ob.data.polygons:
    for l in f.loop_indices:
        i=ob.data.loops[l].vertex_index;idx=i%80
        if idx==0 and f.index%80==79:idx=80
        maps.data[l].uv=(idx/80+.105,profile[i//80][1]/.244)
random.seed(445)
for i,c in enumerate(a for a in vase.children if a.type=='EMPTY' and a.name.startswith('花')):
    prev=pick(c,'花瓣');m=prev[0].active_material.name;clear_parts(*prev)
    vs=[];uv=[];fs=[]
    for j in range(21):
        theta=j*2.39996;L=r(.021,.03) if j<12 else r(.012,.018);w=r(.004,.007)
        curl=r(-.014,.012) if j<12 else .014;phase=r(0,tau);start=len(vs)
        for k in range(9):
            u=k/8
            for f in range(5):
                q=f/2-1
                v=w*(.13+.87*sin(2.75*u)**.8)*q
                d=.007+L*u+.002*sin(7*q+phase)*u*u
                z=.004+.006*sin(pi*u*.82)+curl*u*u+.002*q*q*u+.002*sin(2*phase+u*6)*u
                vs.append((d*cos(theta)-v*sin(theta),d*sin(theta)+v*cos(theta),z));uv.append((f/4,u))
        fs.extend([tuple(start+k for k in f[::-1]) for f in grid(5,9)])
    mesh('花冠',c,vs,fs,m,sm=True,uv=uv,thin=True)
    for k in range(8):
        t=2.39*k;rad=.0028*sqrt(k)
        ball(c,'花粉',(rad*cos(t),rad*sin(t),.0109),(.0024,.0024,.0028),'黄' if k%2 else '橘',8)
