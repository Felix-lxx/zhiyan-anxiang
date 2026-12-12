# Underglaze chrysanthemum and branch ornaments drawn in cylindrical UV.
from pathlib import Path
exec(Path('materials.py').read_text('utf-8-sig').split('for src,name')[0])
W=1456;H=768
a=np.zeros((H,W,3),np.uint8);a[:]=[222,224,206]
blue=(40,89,123);deep=(33,72,103);pal=(100,144,148);leaf=(76,117,110)
def spot(x,y,rx,ry,phi,ink,line=-1):
    cv2.ellipse(a,(round(x),round(y)),(round(rx),round(ry)),phi,0,360,ink,line,cv2.LINE_AA)
for row,r,h in [(11,3,blue),(20,1,blue),(91,4,deep),(98,2,pal),(138,3,blue),(153,1,deep),(619,3,pal),(626,1,deep),(696,5,blue),(708,2,blue),(739,6,deep)]:
    cv2.line(a,(0,row),(W,row),h,r)
for x in range(0,W,28):
    cv2.line(a,(x,108),(x+14,126),blue,2,16)
    cv2.line(a,(x+14,126),(x+28,108),blue,2,16)
for k in range(4):
    u=174+k*364
    for shift in [-1,1]:
        for i in range(9):
            t=i/9
            pos=(round(u+shift*143*t),round(548-136*t*t))
            cv2.line(a,pos,(round(u+shift*143*(t+.111)),round(548-136*(t+.111)**2)),deep,3,16)
            if i%2==1:
                for s in [1,-1]:
                    x,y=pos;ang=-43-43*t+s*43
                    spot(x+shift*24*np.cos(np.radians(ang)),y+24*np.sin(np.radians(ang)),27,8,ang*shift,leaf if s==1 else pal)
    for x,y,sc,ink in [(u-18,378,1,blue),(u+98,305,.52,pal),(u-109,445,.46,deep)]:
        cv2.line(a,(u,568),(x,y),leaf,4,16)
        for j in range(3):
            radius=(62-19*j)*sc
            for t in np.arange(0,6.283,6.284/(13-3*j)):
                t+=.16*j
                xy=(x+np.cos(t)*radius,y+np.sin(t)*radius)
                spot(*xy,32*sc,14*sc,np.degrees(t),ink if j!=1 else pal)
                spot(*xy,25*sc,9*sc,np.degrees(t),[202,214,196],2)
        spot(x,y,13*sc,13*sc,0,(173,109,52))
put('chrysanthemum',a.astype('f')+(noise(610)*4+noise(63)*2+noise(14)*2)[:,:,None])
