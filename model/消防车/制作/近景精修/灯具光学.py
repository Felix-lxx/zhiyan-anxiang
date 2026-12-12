# 单侧灯腔内部。局部深度相对于前围，面罩内表面位于 -142 mm。
def lens_stack(cy,cz,rad0,off,proj=True):
 def ring(d,r,n=48):
  return [(nose(cy+r*cos(i*2*pi/n),cz+r*sin(i*2*pi/n))+off+d,s*(cy+r*cos(i*2*pi/n)),cz+r*sin(i*2*pi/n)) for i in range(n)]
 def solid(profile,m):loft([ring(d*rad0,r*rad0) for d,r in profile],m,0,True,True)
 solid([(.69,.63),(.39,.94),(.14,1.02),(.07,1.005),(.055,.934),(.09,.924),(.29,.87),(.655,.55)],grid)
 solid([(.13,1.008),(.077,1.023),(.048,1.013),(.036,.951),(.049,.938),(.073,.941),(.098,.994)],chrome)
 solid([(.13,.90),(.086,.901),(.072,.892),(.06,.855),(.077,.847),(.12,.85)],metal)
 # 灯芯置于遮光圈深处，保留投射透镜的双曲面
 solid([(.54,.488),(.41,.513),(.33,.568),(.27,.607),(.244,.646),(.26,.677),(.367,.653),(.54,.526)],chrome)
 if proj:
  loft([ring(d*rad0,r*rad0) for d,r in [(.223,.09),(.217,.461),(.2,.812),(.163,.851),(.113,.856),(.092,.799),(.05,.674),(.014,.442),(-.005,.214),(-.009,.068)]],lens,0,False,True)
  solid([(.18,.836),(.156,.846),(.14,.835),(.156,.825)],chrome)
 for dx0 in [-.19,.19]:
  lampface([(cy+rad0*(dx0+u),cz+rad0*v) for u,v in [(-.15,-.108),(.15,-.108),(.15,.108),(-.15,.108)]],s,cream,off+rad0*.48,.0012,.00018)
if idx==0:
 rr=.064 if j==0 else .071
 cy0=.868 if j==0 else 1.012;cz0=.891+.011*j
 def bowl(d,scale,shape,flute=0):
  q=[]
  for h in range(64):
   a=h*pi/32;u=cos(a);v=sin(a)
   def shp(t):return math.copysign(abs(t)**shape,t)
   yy=cy0+rr*scale*shp(u)+.012*scale*shp(v)
   zz=cz0+.063*scale*shp(v)+.004*scale*shp(u)
   q.append((nose(yy,zz)+d+flute*(h%2),s*yy,zz))
  return q
 loft([bowl(*t) for t in [(-.092,.17,1),(-.096,.32,.91,.0004),(-.099,.41,.73,.0009),(-.105,.56,.68,.0001),(-.109,.61,.65,.0009),(-.113,.73,.54,.0003),(-.121,.83,.5,.0006),(-.129,.96,.42),(-.132,1,.35),(-.132,1.08,.35),(-.121,1.08,.35),(-.093,.844,.45),(-.089,.164,1)]],chrome,0,True,False)
 for scale,thick,d in [(1.026,.007,-.1325),(1.073,.013,-.132)]:
  loft([bowl(d,scale,.35),bowl(d-.0007,scale+thick,.35),bowl(d+.002,scale+thick,.35),bowl(d+.002,scale,.35)],metal,0,True,True)
 if j:
  lens_stack(cy0,cz0,.042,-.137)
 else:
  for k in [-1,1]:
   for a0 in [.027,.035,.043,.051]:
    y0=cy0+a0*.19*k;z0=cz0+k*a0
    lampface([(y0+u,z0+v+u*.06) for u,v in [(-.043,-.0015),(.044,-.0015),(.04,.0016),(-.043,.001)]],s,chrome,-.124+.17*(.05-a0),.002,.00042)
  lampface([(cy0-.025,cz0-.008),(cy0+.022,cz0-.006),(cy0+.026,cz0+.007),(cy0-.019,cz0+.009)],s,grid,-.117,.009,.0018)
  for xx in range(3):
   yy=cy0+(xx-1)*.012
   lampface([(yy+a0,cz0+b0) for a0,b0 in [(-.004,-.0025),(.004,-.0025),(.004,.0025),(-.004,.0025)]],s,cream,-.12,.003,.0005)
  lampface([(cy0-.045,cz0-.016),(cy0+.036,cz0-.011),(cy0+.042,cz0-.006),(cy0-.037,cz0-.009)],s,chrome,-.128,.004,.0008)
else:
 if idx==2:r=.022;z+=.005
 lathe((x,s*y,z),X,[(.012,r*.19),(-.002,r*.52),(-.01,r*.76),(-.026,r),(-.03,r*.94),(-.019,r*.77),(-.011,r*.569),(.005,r*.13)],chrome,48,0,True,False)
 tor((x-.03,s*y,z),r,.002,metal,X)
 if idx==1:
  lens_stack(y,z,r*(.65 if j else .56),-.134,j==1)
 else:
  cyl((x-.013,s*y,z),r*.34,.016,prism,X)
  lampface([(y+du,z+dv) for du,dv in [(-.006,-.003),(.006,-.003),(.006,.003),(-.006,.003)]],s,cream,-.121,.004,.0003)
