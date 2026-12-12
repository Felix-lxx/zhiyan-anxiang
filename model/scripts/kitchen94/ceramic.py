# Generate a new glaze set in real-world surface coordinates. Old portable maps remain independent.
from pathlib import Path
src=Path(__file__).resolve().parent
code=(src/'surface_data.py').read_text('utf-8-sig')
s=code[:code.index("if 'wall' in sys.argv:")]
s=s.replace("fumes=bulb(1.689,1.32,.212,.405)*.75+bulb(1.296,1.194,.182,.311)*.43+bulb(1.57,1.505,.452,.235)*.37","fumes=bulb(1.669,1.41,.162,.336)*.43+bulb(1.29,1.204,.164,.245)*.27+bulb(1.54,1.556,.452,.162)*.48")
s=s.replace("for j in range(8900)","for j in range(10540)").replace("min(8,int(rng.exponential(.97)))","min(6,int(rng.exponential(.84)))")
s=s[:s.index("    patina=sat")] + """
    # Grease running below the hood lip, spreading along grout, partly wiped off with a rag
    tear=np.zeros_like(x)
    for k in range(37):
        X=rng.normal(1.58,.237)
        Z=rand(1.579,1.613) if k<20 else rand(1.139,1.493)
        h=rand(.047,.254);diam=rand(.0009,.0037)
        path=[]
        for j in range(68):
            t=j/67; zz=Z-h*t
            xx=X+.0024*math.sin(X*12+t*6)+.0031*math.sin(X*153+t*2)+.002*math.cos(zz*68)+.00041*math.sin(j*.87)
            if j:
                val=.34+.17*math.cos(t*4)
                cv2.line(tear,path[-1],(int(xx*W/3.39),int((1-zz/1.65)*H)),val,max(1,int(1500*diam*(.55+.79*(1-t)))))
            path.append((int(xx*W/3.39),int((1-zz/1.65)*H)))
        cv2.ellipse(tear,path[-1],(max(1,int(1500*diam)),int(3460*diam)),0,0,360,.53,-1)
    tear=cv2.GaussianBlur(tear,(7,7),1.25)
    chip=np.zeros_like(x);crack=np.zeros_like(x)
    for j in range(72):
        a=rand(.21,3.24);b=rand(.86,1.63)
        if j%2:a=round(a/.15)*.15+rand(-.002,.002)
        else:b=round(b/.15)*.15+rand(-.002,.002)
        a0=int(a*W/3.39);b0=int((1-b/1.65)*H)
        cv2.ellipse(chip,(a0,b0),(int(rand(2,8)),int(rand(2,6))),rand(0,180),0,360,rand(.3,.9),-1)
        if j%6==0:
            dr=rand(-2.7,2.7);pts=[(a0,b0)]
            for k in range(int(rand(5,28))):
                dr+=rand(-.55,.55)
                pts.append((pts[-1][0]+int(math.cos(dr)*4),pts[-1][1]+int(math.sin(dr)*4)))
            cv2.polylines(crack,[np.int32(pts)],False,.62,1)
    chip=sat(cv2.GaussianBlur(chip,(5,5),.83)*(1+.33*base))
    stain=bulb(1.467,1.548,.094,.115)*.71+bulb(1.72,1.60,.137,.083)*.39
    draped=bulb(1.469,1.498,.257,.199)*sat(.4+f*.181+smear*.44)
    patch=sat(.48*f+.16*base+.113*n(450,333)+.46)
    dirty=sat(splash*(.104+f*.042)+fumes*(.313+.166*f+smear*.41-wiper*.62)+lip*(.39+.29*f)+skirt*(.368+.24*f)+
        drips*.42+tear*.64+dots*.59*(.21+.79*sat(splash))+edge*(.128+.142*f)+.043*f+stain*patch*.66+draped*.262)
    carbon=sat((fumes*(.43+f*.194+smear*.49)+stain*.37+lip*.43+.14*dots+.22*drips+.17*base-.532)*1.69)
    grit=sat(base*.58+grain*.25+f*.164+.53)
    ivory=np.float32([231,218,194])+tone(tile,[7,6,5])+tone(f*4.2+grain*1.75,[1,1,1])
    glaze=ivory*(1-tone(dirty,[.786,.882,.928]))+tone(dirty*(1-dirty),[84,22,-22])
    glaze=glaze*(1-tone(carbon,[.643,.58,.51]))-tone(chip,[88,82,76])-tone(crack,[83,86,74])
    jpg('glaze',glaze)
    jpg('glaze_r',255*sat(.267+.039*tile+.047*f+.026*grain+.172*dirty+.14*carbon-.207*dots-.235*tear+.32*chip+.27*crack))
    norm('glaze',-.96*chip+.47*drips+.31*dots+.75*tear+.14*dirty+.041*base-.34*crack+n(108,60)*.112)
    grout=np.float32([159,144,124])+tone(grit-.5,[28,25,26])+tone(f,[10,9,8])-tone(sat(dirty*1.34+lip*.29+skirt*.18),[78,74,69])
    jpg('grout',grout);norm('grout',grit*.56+base*.23)
tiled()
"""
exec(compile(s,'glazed_surface','exec'))
