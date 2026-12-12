C=collection('一 驾驶室与前围')
cab=sub('双排驾驶室')
group('驾驶室骨架',cab)
def txt(body,pos,width,height,m,normal,up=Z,font='ARIALNB.TTF'):
 f=bpy.data.curves.new('字模','FONT');f.body=body;f.align_x='CENTER';f.align_y='CENTER';f.extrude=.002;f.resolution_u=5
 fp=Path('C:/Windows/Fonts')/font
 if fp.exists():
  if font not in fonts:fonts[font]=bpy.data.fonts.load(str(fp))
  f.font=fonts[font]
 obj=bpy.data.objects.new('标识',f);C.objects.link(obj)
 o=bpy.context.evaluated_depsgraph_get();me=bpy.data.meshes.new_from_object(obj.evaluated_get(o))
 v=np.array([v.co[:] for v in me.vertices]);v-=.5*(v.max(0)+v.min(0));v*=np.array([width,height,.002])/np.maximum(np.ptp(v,axis=0),1e-6)
 a=V(up).cross(V(normal)).normalized()
 mesh((v@np.array([a,up,normal])+np.array(pos)).tolist(),[list(p.vertices) for p in me.polygons],m)
 bpy.data.objects.remove(obj,do_unlink=True);bpy.data.curves.remove(f);bpy.data.meshes.remove(me)
fonts={}
def nose(y,z):return .008+.055*(abs(y)/1.21)**2+.115*(abs(y)/1.21)**9+max(0,z-1.86)*.115
def face(rows,m,b=.003,depth=.025,offset=0,n=32):
 # 每截面为高、半宽、纵向偏移，可选边部抬升
 rings=[]
 for z,w,d,*extra in rows:
  row=[]
  for i in range(n+1):
   t=2*i/n-1;y=w*t;zz=z+(extra[0] if extra else 0)*abs(t)**5
   row.append((nose(y,zz)+d+offset,y,zz))
  rings.append(row+[(x+depth,y,z) for x,y,z in row[::-1]])
 loft(rings,m,b,sm=True)
def lampface(poly,s,m,off,thick,b=.003):
 loft([[(nose(y,z)+off+k,s*y,z) for y,z in poly] for k in (0,thick)],m,b)
# 驾驶室结构，车轮区域留空
box((1.39,0,1.232),(2.44,2.38,.16),base,.035)
box((1.39,0,1.368),(2.46,2.39,.18),inside,.045)
box((2.59,0,2.08),(.094,2.394,1.336),red,.037)
box((2.53,0,2.092),(.023,2.332,1.244),inside,.009)
part('驾驶室顶盖')
face([(1.05,1.19,.049),(1.4,1.223,.014),(1.88,1.219,.018),(1.98,1.212,.026)],red,.012,.136)

# 中心风挡单独曲面，边框环绕开口

face([(1.837,1.197,-.005,.053),(1.941,1.193,-.009,.04)],black,.003,.085)
face([(1.937,1.152,-.006,.045),(2.035,1.158,-.004,.013),(2.61,1.121,.001),(2.695,1.097,.005,-.012)],glass,.002,.009)

# 保险杠和中央分层前脸
face([(.365,1.132,.025),(.398,1.215,-.015),(.53,1.231,-.034),(.71,1.22,-.012)],red,.012,.36)
face([(.703,1.215,-.01),(.75,1.228,-.046),(1.025,1.222,-.029),(1.095,1.197,-.007)],black,.01,.32)
face([(1.065,.865,-.022),(1.19,.894,-.026),(1.462,.949,-.026),(1.811,1.011,-.012,.059)],black,.008,.07)
face([(1.45,.633,-.052,.15),(1.51,.708,-.06,.105),(1.79,.818,-.048,.063),(1.858,1.136,-.03,.062)],red,.008,.056)
face([(1.388,.657,-.064,.086),(1.45,.643,-.068,.14)],metal,.004,.025)
for z0,z1,w in [(1.156,1.384,.69),(.737,.978,.582)]:
 face([(z0,w-.054,-.055),(z1,w,-.054)],gap,.003,.026)
 if fine:
  group('贯通蜂窝与散热片',cab)
  for j in range(6):
   for i in range(-16,17):
    r=.023;y=(i+.5*(j%2))*r*sqrt(3);z=z0+.021+1.5*r*j
    if abs(y)>w-.07:continue
    x=nose(y,z)-.069
    lathe((x,y,z),X,[(-.003,.023),(.01,.023),(.01,.0195),(-.003,.0195)],grid,6,0,True,False)
  group('前围',cab)
face([(1.062,.85,-.065),(1.112,.9,-.075),(1.157,.71,-.065)],grid,.005,.04)
face([(.995,.74,-.065),(1.038,.864,-.06)],metal,.004,.039)
if fine:
 group('救援字样',cab)
 txt('FIRE & RESCUE',(-.069,0,1.668),1.148,.119,white,(-1,0,0))
group('前置绞盘',cab)
face([(.372,1.094,-.033),(.433,1.191,-.056),(.458,1.203,-.062),(.481,1.199,-.055)],red,.004,.088)
face([(.35,1.047,-.01),(.373,1.124,-.037)],base,.004,.104)
if fine:
 for z in [.534,.662]:
  for y in [-.232,.232]:cyl((-.255,y,z),.011,.015,metal,X,8)
 for j in range(4):
  x=.14+.101*j
  rod((x,-.54,.363),(x,.54,.363),.011,base)
 for s,L in sides:
  for j in range(4):
   yy=s*(.283+j*.099)
   cyl((-.221,yy,.465),.01,.018,metal,X,8)
  for i in range(2):cyl((-.271,s*(.414+i*.118),.631),.027,.021,brass,X,8)
box((-.091,0,.59),(.251,1.39,.263),base,.026)
box((-.229,0,.604),(.035,.58,.189),black,.012)
cyl((-.139,0,.763),.077,.51,iron,Y,40)
if fine:
 for y in [-.634,.634]:
  box((-.099,y,.59),(.222,.172,.274),black,.022)
  for z in [.501,.667]:cyl((-.218,y,z),.015,.016,iron,X,8)
 for strand in range(3):
  rows=[]
  for j in range(29*48+1):
   t=j/48;a=t*2*pi;phi=t*2*pi*7+strand*2*pi/3
   row=[]
   for h in range(6):
    b=h*2*pi/6;d=.078+.00275*cos(phi)+.00268*cos(b)
    row.append((-.139+d*cos(a),-.17+.0117*t+.00275*sin(phi)+.00268*sin(b),.763+d*sin(a)))
   rows.append(row)
  loft(rows,metal if strand==0 else rim,0,False,True)
 for s,_ in sides:
  cyl((-.139,s*.206,.763),.101,.044,red,Y)
  box((-.137,s*.266,.757),(.189,.085,.165),black,.017)
  box((-.234,s*.473,.61),(.08,.142,.139),iron,.01)
  cyl((-.288,s*.473,.63),.025,.173,chrome,Y)
  pipe([(-.289,s*.422,.635),(-.307,s*.408,.482),(-.309,s*.473,.446),(-.307,s*.538,.482),(-.289,s*.524,.635)],.017,red,.049)
  for y in [.32,.635]:
   for z in [.528,.663]:cyl((-.224,s*y,z),.014,.02,chrome,X,6)
for s,L in sides:
 group(L+'围板',cab)
 # 立柱与侧门基准

 box((1.508,s*1.181,2.345),(.172,.092,.749),black,.013)
 box((2.523,s*1.171,2.186),(.153,.114,.977),red,.035)

 # 从前格栅侧缘至门框的连续包角。几条肩线随高度转折。
 corner=[]
 for z,dy,x0,y0,dx in [(1.064,0,.032,.847,0),(1.094,.008,.008,.854,-.012),(1.135,.005,.034,.861,-.011),(1.188,0,.053,.869,0),(1.45,.006,.057,.927,0),(1.627,.014,.069,.953,0),(1.746,.016,.077,.979,0),(1.817,.014,.091,1.001,0),(1.889,.006,.114,1.049,.017),(1.957,-.004,.142,1.095,.031)]:
  q=[(x0,y0),(x0+.005,y0+.031),(.089+dx,1.117+dy),(.109+dx,1.163+dy),(.142+dx,1.202+dy),(.192+dx,1.226+dy),(.251+dx,1.24+dy),(.297+dx,1.242+dy)]
  corner.append([(xx,s*yy,z) for xx,yy in q]+[(xx+.015,s*(yy-.016),z) for xx,yy in reversed(q)])
 loft(corner,red,.004,sm=True)
 slab([(.162,.395),(.43,.403),(.475,1.091),(.176,1.033)],s*1.084,s*1.213,red,.024)
 for k,(u,v) in enumerate([(.269,1.516),(1.53,2.561)]):
  door=sub(L+('前门' if not k else '乘员门'),(u,s*1.227,1.833),cab)
  group(door.name,door)
  top=[(u,1.965),(v-.09,2.057),(v,2.018)] if not k else [(u,1.986),(v-.177,2.071),(v,2.162)]
  bottom=[(u,1.095),(.803,1.082),(.893,1.168),(v,1.181)] if not k else [(u,1.181),(1.94,1.16),(2.039,1.026),(v,1.053)]
  poly=bottom+top[::-1]
  # 门外板按腰线和轮罩分成横截面
  skin=[]
  for q,d in [(0,.0),(.054,.008),(.138,.016),(.201,.013),(.222,.01),(.263,.001),(.323,.0004),(.381,.001),(.491,.005),(.638,.007),(.664,.002),(.694,-.002),(.732,.009),(.773,.014),(.824,.012),(.868,.01),(.929,.008),(.957,.006),(.984,.001),(1,-.002)]:
   row=[]
   for xx,zz in bottom:
    t=(xx-u)/(v-u)
    ztop=top[0][1]*(1-t)+top[-1][1]*t
    height=zz+(ztop-zz)*q
    row.append((xx,s*(1.235+d-.006*(2*t-1)**2),height))
   skin.append(row+[(xx,s*1.17,zz) for xx,yy,zz in row[::-1]])
  loft(skin,red,.0026,sm=True)
  rod((v+.002,s*1.232,bottom[-1][1]+.007),(v+.002,s*1.232,top[-1][1]),.005,seal)
  if k:
   slab([(2.013,1.116),(v-.008,1.081),(v-.008,1.126),(2.013,1.169)],s*1.257,s*1.259,gold,0)
  rod((u,s*1.24,top[0][1]-.002),(v,s*1.24,top[-1][1]),.005,metal)
  # 环绕车窗与钣金压边，弧角截面连续到玻璃
  a=u+.025;b=v-.018
  def win(t):
   l=a+t+(.095 if k else .014);r=b-t-(.043 if k else .031)
   bot=top[0][1]+t+.003
   topz=2.657-t
   def quadrant(cx,cz,r0,ax,ay):
    return [(cx+r0*cos(rad(ax+(ay-ax)*j/6)),cz+r0*sin(rad(ax+(ay-ax)*j/6))) for j in range(7)]
   rr=.121-.55*t if k else .061-.42*t;rr2=.088-.49*t
   return quadrant(l+.043,bot+.043,.043,180,263)+quadrant(r-rr,bot+.09+rr,rr,277,360)+quadrant(r-rr2,topz-rr2,rr2,0,90)+quadrant(l+.055+rr2,topz-rr2,rr2,90,175)
  outer=win(0);inner=win(.039)
  loft([[(x,s*1.184,z),(x,s*1.234,z),(ix,s*1.233,iz),(ix,s*1.185,iz)] for (x,z),(ix,iz) in zip(outer,inner)],black,.003,True,True)
  slab(inner,s*1.208,s*1.216,glass,.001)
  # 门窗胶条及中柱回边
  for j in range(len(inner)):
   rod((inner[j-1][0],s*1.222,inner[j-1][1]),(inner[j][0],s*1.222,inner[j][1]),.007,seal,10)
  slab([(u,top[0][1]-.004),(a+.033+( .096 if k else .017),top[0][1]),(a+.113+(.095 if k else 0),2.649),(u,2.669)],s*1.176,s*1.225,black,.007)
  slab([(b-.099,top[-1][1]),(v,top[-1][1]-.062),(v,2.682),(b-.111,2.682)],s*1.181,s*1.224,black,.007)
  for i in range(1,7):
   if k:continue
   x1=.491+i*.117
   cyl((x1,s*1.236,2.652),.004,.008,metal,Y,8,.0007)
  if fine:
   z=1.672 if k==0 else 1.339
   slab([(v-.302,z-.092),(v-.069,z-.092),(v-.053,z-.066),(v-.053,z+.115),(v-.223,z+.105),(v-.255,z+.078)],s*1.235,s*1.267,seal,.009)
   slab([(v-.271,z-.068),(v-.083,z-.068),(v-.083,z+.089),(v-.211,z+.078)],s*1.261,s*1.273,gap,.005)
   box((v-.14,s*1.279,z),(.038,.051,.164),black,.012)
   for h in [1.285,1.818]:cyl((u+.017,s*1.242,h),.015,.106,red,Z,16)
   line=[(u+.007,v-.01)] if not k else [(u+.007,1.829),(2.165,v-.01)]
   for l,r in line:
    slab([(l,1.59),(r-.06 if k and l<2 else r,1.611),(r,1.735),(l+.062 if k and l>2 else l,1.714)],s*1.252,s*1.255,gold,0)
   if k:
    slab([(1.89,1.633),(2.04,1.641),(2.137,1.751),(1.984,1.745)],s*1.254,s*1.256,white,0)
   else:
    group(L+'门徽',door)
    cyl((.762,s*1.25,1.659),.178,.013,wine,Y,32)
    tor((.762,s*1.258,1.659),.173,.004,white,Y)
    for j in range(4):
     a=j*pi*.5
     slab([(.762+x*cos(a)-z*sin(a),1.659+x*sin(a)+z*cos(a)) for x,z in [(-.065,.029),(.065,.029),(.093,.171),(0,.208),(-.093,.171)]],s*1.256,s*1.263,wine)
     line=[(.762+x*cos(a)-z*sin(a),s*1.265,1.659+x*sin(a)+z*cos(a)) for x,z in [(-.055,.08),(-.093,.171),(0,.208),(.093,.171),(.055,.08)]]
     pipe(line,.0045,white,.009)
    tor((.762,s*1.269,1.659),.082,.006,white,Y)
    for j in (-1,1):rod((.762-j*.055,s*1.277,1.596),(.762+j*.055,s*1.277,1.722),.009,gold)
    txt('FIRE',(.762,s*1.27,1.788),.113,.042,white,(0,s,0))
    txt('RESCUE',(.762,s*1.27,1.531),.143,.035,white,(0,s,0))
 group(L+'前轮罩和踏步',cab)
 arch(1.41,s,.666,.593,seal,1.24,.702)
 def flare(angle,r,w):
  return (1.41+r*cos(rad(angle)),s*w,.516+r*sin(rad(angle)))
 loft([[flare(a,r,w) for r,w in [(.582,1.228),(.586,1.271),(.599,1.286),(.624,1.281),(.653,1.266),(.672,1.235),(.679,1.21),(.629,1.197)]] for a in range(0,181,3)],black,.002,sm=True)
 box((1.413,s*1.272,1.158),(.122,.032,.029),amber,.009)
 for xx in [.768,2.05]:box((xx,s*1.253,.664),(.029,.034,.076),amber,.006)
 # 填补弧形轮拱与门板之间的侧围
 slab([(.756,.516)]+arc(1.41,.653,lo=175,hi=5)+[(2.064,.516),(2.094,1.041),(1.956,1.186),(.867,1.186),(.756,1.06)],s*.89,s*1.223,red,.004)
 for a,b in [(.346,.79),(2.03,2.39)]:
  box(((a+b)/2,s*.946,.746),(b-a,.31,.705),black,.024)
  for xx in [a+.016,b-.017]:
   slab([(xx-.018,.383),(xx+.019,.383),(xx+.025,.751),(xx+.014,1.057),(xx-.022,1.057)],s*1.018,s*1.227,base,.005)
  box(((a+b)/2,s*1.094,.739),(b-a,.098,.676),black,.021)
  for z in [.423,.697,.953]:
   box(((a+b)/2,s*1.121,z),(b-a,.255,.046),plate,.005)
   for j in range(12):
    box((a+(b-a)*((j+.5)/12),s*1.249,z),(.018,.005,.018),silver,.001,Matrix.Rotation(.785,3,'Y'))
   box(((a+b)/2,s*1.134,z-.041),(b-a,.227,.043),base,.006)
  if fine:
   for j in range(3):
    box((b-.037,s*1.226,.53+j*.22),(.046,.034,.077),base,.008)
    box((b-.037,s*1.245,.53+j*.22),(.027,.014,.051),amber,.005)
 group(L+'后视镜',cab)
 for z in [2.009,2.601]:
  slab(rounded(.283,.445,z-.042,z+.042,.021),s*1.198,s*1.258,seal,.004)
  slab(rounded(.294,.434,z-.036,z+.036,.017),s*1.253,s*1.266,black,.003)
  for x in [.313,.414]:
   cyl((x,s*1.269,z),.008,.009,metal,Y,10,.0007)
   cyl((x,s*1.274,z),.004,.003,base,Y,6,.0004)
  cyl((.363,s*1.282,z),.033,.05,black,Y,32,.003)
 pipe([(.363,s*1.261,2.601),(.363,s*1.33,2.601),(.332,s*1.389,2.651),(.31,s*1.462,2.651),(.31,s*1.471,2.019),(.363,s*1.346,2.009),(.363,s*1.261,2.009)],.020,black,.043,20)
 for z,h in [(2.224,.361),(2.53,.204)]:
  # 镜面法线平分驾驶员眼点方向与后部车侧方向
  yaw=-s*rad(26.2 if s<0 else 37.6)
  orient=Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(rad((4.1 if s<0 else 2.4) if h>.3 else (12.5 if s<0 else 7.2)),3,'Y')
  def local(x,y,t):return tuple(V((.31,s*1.435,z))+orient@V((x-.31,s*y,t)))
  def casing(x,width,height,r):
   return [local(x,y,t) for y,t in rounded(-width/2,width/2,-height/2,height/2,r,9)]
  loft([casing(*q) for q in [(.219,.12,h-.142,.022),(.221,.169,h-.102,.03),(.228,.206,h-.067,.034),(.24,.239,h-.038,.041),(.255,.259,h-.017,.045),(.28,.275,h-.005,.047),(.306,.28,h,.048),(.356,.278,h-.001,.047),(.364,.276,h-.004,.046),(.367,.272,h-.008,.044)]],black,0,False,True)
  loft([casing(.365,.274,h-.006,.045),casing(.372,.276,h-.005,.045),casing(.393,.271,h-.01,.044),casing(.397,.266,h-.014,.042),casing(.397,.238,h-.039,.036),casing(.377,.235,h-.042,.035)],seal,0,True,True)
  # 轻微外凸的主镜和上广角镜。面内均匀采样，避免跨越整片的大面扰动反射法线
  vu=48;vv=58;hw=.119;hh=(h-.038)*.5;rr=.035;radius=1.88 if h>.3 else .833
  skin=[];faces=[];stride=vu+1;n=(vu+1)*(vv+1)
  for side in [0,1]:
   for j in range(vv+1):
    t=(j*2/vv-1)*hh
    w=hw-rr+sqrt(max(0,rr**2-max(0,abs(t)-hh+rr)**2))
    for i in range(vu+1):
     y=(i*2/vu-1)*w
     x=.394+sqrt(radius**2-t*t-y*y)-radius-side*.004
     skin.append(local(x,y,t))
     a=i+j*stride+side*n
     if i and j:faces.append([a-stride-1,a-stride,a,a-1])
  loop=[i for i in range(vu)]+[vu+j*stride for j in range(vv)]+[vv*stride+i for i in range(vu,0,-1)]+[j*stride for j in range(vv,0,-1)]
  for k,a in enumerate(loop):
   c=loop[k-1];faces.append([c,a,a+n,c+n])
  mesh(skin,faces,mirror,0,True)
 for z in [2.04,2.418,2.637]:cyl((.31,s*1.471,z),.036,.048,seal,Z,32,.004)
 if s==1:
  pipe([(.146,1.114,2.639),(.019,1.348,2.626),(-.028,1.496,2.574)],.022,base)
  box((-.042,1.519,2.533),(.098,.24,.144),black,.04,Matrix.Rotation(-.42,3,'Y'))
 part('双侧警灯')
 group(L+'主灯和转向灯',cab)
 # 保险杠在灯座后形成一体的侧向折返
 for za,zb,material in [(.397,.70,red),(.708,1.049,black)]:
  rows=[]
  for z,dx in [(za,.024),(za+.029,0),(zb-.023,0),(zb,.015)]:
   line=[(nose(yy,z)-.043+dx,yy) for yy in [.725,.875,1.047,1.171,1.207,1.228]]+[(.199,1.231),(.356,1.229)]
   rows.append([(xx,s*yy,z) for xx,yy in line]+[(xx+.034,s*(yy-.03),z) for xx,yy in line[::-1]])
  loft(rows,material,.006,sm=True)
 lampface([(.07,.392),(.74,.405),(.744,.492),(.071,.485)],s,red,-.095,.104)
 for y,z in [(1.062,.495),(1.074,.662),(.82,.821),(.84,.975)]:
  cyl((nose(y,z)-.145,s*y,z),.007,.008,metal,X,8)
 if fine:
  lampface([(.696,1.502),(.942,1.543),(.966,1.751),(.752,1.674)],s,black,-.066,.035)
  lampface([(.739,1.441),(.894,1.471),(.898,1.486),(.742,1.459)],s,led,-.081,.008)
  for z in [.501,.677,.757,1.035]:
   lampface([(.751,z-.008),(1.181,z+.006),(1.182,z+.014),(.754,z+.002)],s,seal,-.073,.03)
  for y,z in [(1.156,.435),(1.159,1.146),(1.073,1.823)]:
   cyl((nose(y,z)-.05,s*y,z),.012,.024,chrome,X,8)
 for idx,poly in enumerate([[(.733,.774),(1.172,.806),(1.151,1.011),(.811,.983)],[(.784,.501),(1.134,.523),(1.13,.665),(.807,.65)],[(.693,1.533),(.908,1.586),(.929,1.711),(.783,1.66)]]):
  def inset(k):
   cy=sum(p[0] for p in poly)/4;cz=sum(p[1] for p in poly)/4
   return [(cy+(y-cy)*k,cz+(z-cz)*k) for y,z in poly]
  lampface(inset(1.14),s,seal,-.077,.095)
  lampface(poly,s,chrome,-.088,.018)
  lampface(inset(.928),s,grid,-.091,.01)
  if stage>=6:
   for j in range(2):
    y=[.864,.883,.788][idx]+j*[.143,.117,.078][idx];z=[.883,.581,1.598][idx]+.012*j;r=[.071,.052,.029][idx];x=nose(y,z)-.097
    part('灯具光学')
   if idx==0:
    lampface([(1.083,.827),(1.139,.835),(1.122,.985),(1.083,.979)],s,amber,-.128,.025,.003)
    for kpr in range(14):
     z0=.839+kpr*.010
     yend=1.135-kpr*.001
     lampface([(1.085,z0),(yend,z0+.001),(yend,z0+.004),(1.085,z0+.003)],s,prism,-.134,.004,.0006)
    lampface([(.77,.79),(.795,.825),(1.068,.846),(1.068,.829)],s,cream,-.132,.009,.0015)
    for hh in [.859,.88,.901,.922,.943,.964]:lampface([(1.088,hh),(1.128,hh+.002),(1.128,hh+.006),(1.088,hh+.004)],s,brass,-.13,.004,.0004)
    for yy in [.877,1.044]:
     for zz in [.839,.968]:cyl((nose(yy,zz)-.132,s*yy,zz),.006,.008,iron,X,8)
    lampface([(.804,.947),(.837,.972),(1.052,.992),(1.067,.964)],s,chrome,-.133,.006)
   lampface(inset(.976),s,lens,-.147,.005)
   for a2,b2 in zip(inset(.954),inset(.954)[1:]+inset(.954)[:1]):
    rod((nose(*a2)-.139,s*a2[0],a2[1]),(nose(*b2)-.139,s*b2[0],b2[1]),.0017,seal,8)
   if idx<2:
    for kc in range(11):
     yk=(.810 if idx==1 else .854)+.008*kc
     zk=(.514 if idx==1 else .797)+.00056*kc
     lampface([(yk,zk),(yk+.003,zk),(yk+.005,zk+.01),(yk+.002,zk+.01)],s,prism,-.141,.001,.00015)
   # 外饰圈凹座与保险杠连续收口
   for j in range(4):
    a,b=inset(1.018),inset(1.102)
    lampface([a[j-1],a[j],b[j],b[j-1]],s,red if idx==1 else black,-.135 if idx<2 else -.121,.087,.002)
    a,b=inset(.985),inset(1.019)
    lampface([a[j-1],a[j],b[j],b[j-1]],s,chrome,-.15,.017,.001)
  else:lampface(inset(.909),s,silver,-.104,.014)
 if fine:
  box((-.073,s*.576,1.277),(.058,.169,.104),black,.018)
  for j in range(4):
   for k in range(2):
    yy=.737+j*.039;zz=1.503+.007*j+k*.029
    lathe((nose(yy,zz)-.089,s*yy,zz),X,[(-.004,.017),(.007,.017),(.007,.013),(-.004,.013)],grid,6,0,True,False)
  box((-.11,s*.576,1.277),(.023,.147,.073),blue,.009)
  for j in range(4):
   for zz in [1.264,1.289]:box((-.125,s*(.523+j*.034),zz),(.009,.021,.017),led,.002)
  group(L+'雨刮',cab)
  box((-.031,s*.446,1.889),(.073,.258,.056),black,.022)
  box((-.019,s*.446,1.927),(.063,.136,.035),seal,.009)
  y=s*.447
  start=(nose(y,1.91)-.055,y,1.91)
  elbow=(nose(y-.111,1.974)-.059,y-.111,1.974)
  end=(nose(y-.194,2.024)-.055,y-.194,2.024)
  beam(start,elbow,.023,.019,base,.003)
  beam(elbow,end,.016,.017,black,.002)
  for v in [elbow,end]:
   cyl(v,.016,.031,iron,X,20,.001)
   cyl((v[0]-.018,v[1],v[2]),.007,.01,metal,X,8,.001)
  yy0=y-.478
  for j in range(12):
   def blade(t,h):return (nose(t,2.017)-.021-h,t,2.017+.008*cos((t-y)*6)+.023*t)
   u=yy0+.071*j
   beam(blade(u,0),blade(u+.071,0),.014,.008,seal,.001)
   if 1<j<10:beam(blade(u,.012),blade(u+.071,.012),.011,.009,base,.001)
   if j in [2,5,8]:beam(blade(u,0),blade(u,.02),.014,.011,metal,.001)
  cyl((-.025,y,1.91),.031,.062,black,X)
  group(L+'驾驶室内',cab)
  for xx in [1.045,2.217]:
   for j in range(5):
    rod((xx+.122,s*.624-.196,1.804+j*.083),(xx+.122,s*.624+.196,1.804+j*.083),.0055,inside)
   for sign in [-1,1]:
    rod((xx+.208,s*.624+sign*.094,2.151),(xx+.208,s*.624+sign*.094,2.36),.013,chrome)
   beam((xx+.101,s*.819,2.21),(xx+.003,s*.427,1.671),.046,.013,black,.003)
   box((xx,s*.624,1.516),(.473,.514,.19),black,.043)
   box((xx,s*.624,1.654),(.495,.548,.136),seat,.064)
   box((xx+.194,s*.624,1.962),(.135,.536,.633),seat,.064,Matrix.Rotation(.1,3,'Y'))
   box((xx+.235,s*.624,2.331),(.134,.365,.228),seat,.047)
   for sign in [-1,1]:
    box((xx+.129,s*.624+sign*.222,1.983),(.151,.099,.47),black,.043)
  pipe([(1.609,s*1.087,1.674),(1.609,s*1.087,2.474),(1.731,s*1.087,2.474)],.018,gold,.082)
if fine:
 group('仪表台',cab)
 for s,L in sides:
  # 车顶长灯座和前脸连接件
  pipe([(.07,s*.929,1.906),(.166,s*1.128,1.946),(.275,s*1.206,1.979)],.008,seal,.058)
  for yy in [.351,.736,.987]:
   cyl((nose(yy,2.68)-.071,s*yy,2.676),.009,.014,metal,X,10)
  box((1.927,s*.849,2.675),(.658,.048,.021),cream,.005)
  for xx in [.344,.519,1.483,2.473]:
   cyl((xx,s*1.245,1.332),.011,.012,metal,Y,10)
  box((1.285,s*.837,2.312),(.047,.281,.124),black,.018)
  rod((1.29,s*.836,2.139),(1.29,s*.836,2.302),.019,base)
  # 窗边短立柱
  rod((1.395,s*1.105,1.921),(1.395,s*1.105,2.546),.018,gold)
  pipe([(1.395,s*1.105,2.546),(1.395,s*1.105,2.594),(1.395,s*.954,2.712)],.016,gold,.079)
  for xx in [.694,1.913]:box((xx,s*.758,2.682),(.606,.037,.021),cream,.004)
  for j in range(4):box((.318+.018*j,s*.535,1.949),(.009,.303,.004),gap,.001)
  box((.397,s*.129,1.955),(.187,.134,.037),seal,.006)
  for j in range(6):box((.342+.023*j,s*.129,1.977),(.014,.059,.008),metal,.001)
 for s,L in sides:
  pipe([(.261,s*1.04,1.901),(.283,s*1.04,2.363),(.352,s*1.04,2.408),(.46,s*1.094,2.408),(.46,s*1.094,2.687)],.014,gold,.061)
  box((.469,s*.357,2.658),(.281,.17,.048),base,.013)
  for j in range(5):box((.568,s*(.11+j*.049),1.821),(.024,.024,.028),metal,.005)
 box((.402,0,1.739),(.453,2.303,.407),inside,.073)
 for k in range(3):
  box((.289,-.63,1.97+k*.021),(.317-.044*k,.543-.035*k,.047),inside,.021)
 for s,_ in sides:
  pipe([(1.331,s*.99,1.604),(1.331,s*.99,2.372),(1.349,s*.991,2.418),(1.413,s*1.035,2.418),(1.413,s*1.035,2.68)],.013,gold,.055)
  rod((.244,s*.319,2.688),(.358,s*.319,2.5),.014,black)
  box((.351,s*.319,2.505),(.063,.234,.105),black,.028)
  box((.385,s*.319,2.505),(.008,.201,.088),metal,.002)
 box((.412,-.601,1.901),(.261,.57,.155),black,.058)
 for y in [-.724,-.52]:cyl((.545,y,1.896),.069,.014,metal,X)
 box((.321,.028,2.04),(.084,.268,.172),black,.019)
 box((.366,.028,2.04),(.009,.234,.136),glass,.004)
 rod((.452,-.624,1.545),(.692,-.624,1.977),.042,black)
 sw=sub('方向盘',(.692,-.624,1.977),cab);group('方向盘',sw)
 tor(piv[sw],.211,.019,seat,(.49,0,.872))
 for d in [(0,.209,0),(0,-.209,0),(.181,0,-.101)]:beam(piv[sw],piv[sw]+V(d),.047,.029,black)
 cyl(piv[sw],.072,.052,black,(.49,0,.872))
flush()
