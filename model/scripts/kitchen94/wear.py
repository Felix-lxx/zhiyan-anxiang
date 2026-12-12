# IRREGULAR LACQUER WEAR MASKS; physical size baked into edges
exec(open('materials.py',encoding='utf-8-sig').read().split('for src,name')[0])
for i in range(5):
    W=1536;H=[155,218,401,678,1008][i]
    y,x=np.mgrid[:H,:W].astype('f')
    d=np.minimum.reduce([x,W-1-x,y,H-1-y])
    f=noise(45,19)*.28+noise(146,68)*.28+noise(335,159)*.26+noise(1510,H)*.31+noise(10,7)*.28
    dist=np.exp(-d/11)
    chips=sat(3.1*(dist*1.21+f*.7+.17*noise(240,186)-.99))
    scratches=np.zeros_like(x)
    for j in range(240):
        a=int(rng.uniform(0,W));b=int(rng.uniform(0,H))
        cv2.line(scratches,(a,b),(a+int(rng.normal(0,33)),b+int(rng.normal(0,12))),rng.random()*.83,int(rng.integers(1,4)))
    val=sat(chips*.78+scratches+dist*.47+sat(f-.34)*.25+.025)
    color=np.array([201,157,112])+(noise(560,26)*12+noise(25)*18+f*8)[:,:,None]
    Image.fromarray(np.dstack((color,val*255)).clip(0,255).astype('uint8')).save('chips'+str(i)+'.png')
H=W=1024
v,u=np.mgrid[:H,:W].astype('f')/W
edge=np.abs(u-.5)
f=noise(12)*5+noise(43)*4+noise(452)*3+noise(950)*2
vein=np.exp(-edge*96)*29+sat((np.sin(51*(v-edge*.45-edge**2*.33))-.81)*6)*11
put('pothos',np.array([79,97,34])+(f+vein+noise(6)*10+sat(noise(14,26)-.63)*34)[:,:,None])
