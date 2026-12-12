exec(open('materials.py',encoding='utf-8-sig').read().split('for src,name')[0])
# bake edge wear and splash marks in part UV space
for i in range(5):
    H,W=1280,752
    y,x=np.mgrid[0:H,0:W].astype('f')/np.array([H,W])[:,None,None]
    edge=np.minimum.reduce([x,1-x,y*1.6,(1-y)*1.6])
    f=noise(6)*.32+noise(18)*.32+noise(90)*.32+noise(350)*.23+noise(520)*.16+noise(900)*.21
    base=np.array([220,204,182]) if i!=4 else np.array([203,187,155])
    reach=np.exp(-((np.minimum(x,1-x)/.085)**2+((y-.188)/.16)**2))
    dust=np.exp(-edge*33)*.59+.64*np.exp(-(1-y)*9)+.34*reach
    smudge=sat(.61*f+.8*dust+.34*noise(310,36)*sat(1.21-y*2)-.52)
    peel=sat(6*(f*.47+noise(680)*.17+noise(68,177)*.15+1.09*dust+.48*np.exp(-edge*178)-1.05))
    scratch=np.zeros((H,W),dtype='f')
    for j in range(230):
        a=int(rng.uniform(0,W));b=int(rng.uniform(0,H))
        cv2.line(scratch,(a,b),(a+int(rng.uniform(-20,20)),b+int(rng.uniform(-45,45))),rng.random()*.7,1)
    aging=sat(.55*peel+.31*smudge+.21*dust+.28*scratch)
    put('cream'+str(i),base+(f*11+noise(870)*3+noise(7)*3)[:,:,None]-aging[:,:,None]*[145,156,151])
    if i==0:normals('cream',f-.94*peel,.32)
H=W=1400
x,y=np.meshgrid(np.arange(W)/W,np.arange(H)/H)
f=noise(9)*.39+noise(27)*.34+noise(173)*.29+noise(670)*.22+noise(970)*.21
for name in ['dirt','leak','scuff','soot','stain']:
    if name=='dirt':g=sat(.68*f+.66*noise(61,11)+.18*noise(5)-.01)*np.exp(-6*(1-y))*.57
    if name=='leak':g=sat(f*.47+noise(43,9)*.44-.13)*np.exp(-4*y)*.36
    if name=='scuff':g=sat(.45+f*.61+noise(137,24)*.36)*np.exp(-3.6*(1-y))
    if name=='soot':g=sat(.68+noise(17)*.16+f*.3+noise(413,42)*.1)*sat(1.38-((x-.5+.05*f)**2*6+1.89*(y-.24)**2))
    if name=='stain':g=sat(noise(65,10)*.22+.64*f+.12+noise(2)*.24)*sat(1-4*(x-.5)**2-4*(y-.5)**2)
    a=sat(g*.84*(.39 if name=='stain' else 1))
    if name in ['soot','stain']:a*=sat(np.minimum.reduce([x,1-x,y,1-y])*15)
    Image.fromarray((np.dstack((a*0+.177,a*0+.111,a*0+.061,a))*255).astype('uint8')).save(name+'.png')
