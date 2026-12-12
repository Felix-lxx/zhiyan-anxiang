# 舱内细节以布置中心和有效门深为基准。向车外为正，x 沿车架向后。
def equipment(s,index,u,w):
 def pt(x,y,z):return (x,s*y,z)
 def cub(x,y,z,l,d,h,m,b=.002):box(pt(x,y,z),(l,d,h),m,b)
 def pin(x,y,z,r=.004,matl=chrome):
  cyl(pt(x,y,z),r,.006,matl,Y,8,.00045)
 def U(seq,r,ma,rr=.016):pipe([pt(*p) for p in seq],r,ma,rr,14)
 def baseplate(z,wd=None):
  wid=wd if wd else w-.132
  cub(u,.988,z-.015,wid,.406,.03,plate,.0035)
  cub(u,1.188,z-.013,wid,.018,.035,silver)
  cub(u,1.198,z-.022,wid-.008,.003,.008,metal,.0006)
  cub(u,1.012,z+.002,wid-.017,.338,.004,seal,.0009)
  for d in [-1,1]:
   x=u+d*(wid*.5-.015)
   cub(x,.975,z-.039,.028,.364,.024,metal)
   for y in (.849,1.09):
    cub(x,y,z-.049,.024,.038,.071,darkAl)
    pin(x,y+.021,z-.061)
   pin(x,1.197,z-.012,.0052)
 def toolcase(x,z,l,h,ma,y,deep,big=False):
  # 两片独立注塑半壳、压紧密封、提把、护角、铰扣和底脚
  r=.015 if big else .012
  cy=y-deep/2
  seam=z+h*(.644 if big else .603)
  for j in [-1,1]:
   for k in [-1,1]:
    cub(x+j*(l/2-.05),cy+k*(deep/2-.05),z+.006,.065,.069,.015,seal,.0032)
  for a,b in [(z+.012,seam-.004),(seam+.004,z+h)]:
   cub(x,cy,(a+b)/2,l,deep,b-a,ma,r)
   for j in [-1,1]:
    for q in (.107,.202):
     xx=x+j*l*(.5-q)
     cub(xx,y+.002,(a+b)*.5,.019,.013,b-a-.014,ma,.0041)
    xx=x+j*(l*.5-.022)
    cub(xx,y-.011,(a+b)*.5,.039,.037,b-a-.009,ma,.007)
    cub(xx,cy,(a+b)*.5,.028,deep+.005,b-a-.014,ma,.006)
  cub(x,cy,seam,l-.004,deep-.004,.011,seal,.004)
  for delta in [-.008,.008]:
   cub(x,cy,seam+delta,l+.005,deep+.008,.008,ma,.002)
  for j in [-1,1]:
   k=x+j*l*.334
   # 不锈钢搭扣，扣座和轴销错层
   cub(k,y+.009,seam,.044,.022,.09,base,.004)
   cub(k,y+.023,seam+.023,.036,.008,.029,silver,.002)
   cub(k,y+.023,seam-.021,.032,.011,.045,metal if ma!=caseDark else caseOrange,.0028)
   for zz in [seam-.031,seam+.011]:
    cyl(pt(k,y+.028,zz),.0047,.041,chrome,X,16,.0006)
   pin(k,y+.029,seam+.029,.0034)
   for kk in [-1,1]:cub(k+kk*.014,y+.033,seam,.0035,.006,.039,chrome,.0008)
   cub(k,cy-deep/2-.005,seam,.058,.017,.055,iron,.002)
   cyl(pt(k,cy-deep/2-.014,seam),.006,.06,metal,X,12,.001)
  handle=.094 if big else .061
  for j in [-1,1]:
   xx=x+j*handle
   cub(xx,y+.014,seam-.015,.029,.021,.037,base)
   pin(xx,y+.027,seam-.014,.005)
  U([(x-handle,y+.021,seam-.015),(x-handle,y+.049,seam-.048),(x+handle,y+.049,seam-.048),(x+handle,y+.021,seam-.015)],.0085,black,.014)
  cyl(pt(x,y+.049,seam-.048),.0125,handle*1.53,seal,X,24,.0015)
  for j in [-1,1]:cyl(pt(x+j*handle*.72,y+.049,seam-.048),.013,.004,black,X,24,.0007)
  # 箱盖加强筋、底部定位挡铁
  for q in [-.37,-.28,.28,.37]:
   cub(x+q*l,cy,z+h+.002,.02,deep-.061,.009,ma,.003)
  for j in [-1,1]:
   xx=x+j*(l*.5-.04)
   cub(xx,y+.013,z+.022,.062,.014,.044,darkAl,.0025)
   cub(xx,y+.021,z+.043,.062,.014,.01,seal,.002)
   pin(xx,y+.022,z+.02)
   cub(xx,y+.013,z+.004,.062,.061,.007,metal,.001)
  # 识别窗和空白铭牌
  cub(x,y+.003,z+h-.029,.076,.009,.025,black,.002)
  cub(x,y+.008,z+h-.029,.066,.003,.015,metal,.0007)
  for j in [-1,1]:pin(x+.029*j,y+.011,z+h-.029,.00185)
 def outlet(x):
  z=1.367;axis=(0,s,0)
  # 前缘卷边、橡胶密封圈、可见内筒和两道外台阶
  lathe(pt(x,.985,z),axis,[(-.143,.066),(-.114,.073),(-.06,.068),(.094,.068),(.098,.077),(.13,.077),(.137,.081),(.171,.081),(.176,.075),(.176,.066),(.165,.063),(.131,.063),(.123,.057),(-.141,.057)],silver,48,.0009,True)
  cyl(pt(x,.851,z),.056,.008,gap,Y,40,.002)
  tor(pt(x,1.152,z),.062,.0052,seal,Y,48,8)
  for yy,r in [(1.101,.077),(1.126,.081),(1.155,.077)]:tor(pt(x,yy,z),r,.0028,chrome,Y,48,8)
  for j in range(6):
   a=j*pi/3+.16
   box(pt(x+.082*cos(a),1.13,z+.082*sin(a)),(.011,.041,.023),metal,.002,Matrix.Rotation(-a,3,'Y'))
  # 压簧卡耳和侧销
  for sign in [-1,1]:
   xx=x+sign*.067;zz=z+.05
   cub(xx,1.085,zz,.025,.049,.025,iron,.004)
   pin(xx,1.112,zz,.008)
   U([(xx,1.104,zz),(xx-sign*.013,1.127,z+.083),(x+sign*.039,1.14,z+.093)],.0055,silver)
  for yy in [.899,1.049]:
   cub(x,yy,1.255,.151,.044,.025,darkAl)
   for j in [-1,1]:
    xx=x+j*.045
    beam(pt(x+j*.061,yy,1.26),pt(x+j*.036,yy,1.309),.026,.037,seal,.003)
   tor(pt(x,yy,z),.069,.004,metal,Y,40,8)
  cub(x,.963,1.245,.154,.301,.008,base,.002)
 def bottle_rack(c):
  # 呼吸气瓶底杯、后背鞍座、织物箍和扣带
  y=1.044
  cub(c,.831,1.435,.151,.047,.679,darkAl,.004)
  for zz in [1.219,1.604]:
   cub(c,.918,zz,.179,.136,.071,seal,.011)
   cub(c,.792,zz,.15,.119,.046,metal,.005)
  cyl(pt(c,y,1.086),.103,.045,base,Z,48,.004)
  tor(pt(c,y,1.105),.096,.007,seal,Z)
  lathe(pt(c,y,1.085),Z,[(0,.065),(.007,.077),(.021,.088),(.04,.093),(.076,.095),(.53,.095),(.556,.094),(.585,.088),(.609,.074),(.628,.057),(.636,.037),(.648,.027),(.677,.026)],bottle,48,0,False,True)
  for zz,h in [(1.212,.062),(1.481,.034),(1.59,.058)]:
   cyl(pt(c,y,zz),.098,h,strap,Z,48,.0018)
   for t in [-1,1]:tor(pt(c,y,zz+t*(h*.5-.003)),.098,.0014,black,Z,48,6)
   if zz!=1.481:
    cub(c+.023,1.139,zz,.054,.015,h+.003,iron,.002)
    cub(c+.023,1.149,zz,.034,.008,h-.008,metal,.002)
    for ax in [-.018,.018]:pin(c+.023+ax,1.155,zz,.003)
  # 气瓶标签、瓶肩保护和阀座
  for zz,h,matl in [(1.679,.012,base),(1.716,.02,iron),(1.735,.011,brass),(1.755,.023,metal)]:
   cyl(pt(c,y,zz),.036,h,matl,Z,16,.001)
  cyl(pt(c,y,1.768),.022,.125,brass,X,24,.002)
  cyl(pt(c-.063,y,1.768),.033,.041,black,X,16,.002)
  for i in range(4):cyl(pt(c-.08+.009*i,y,1.768),.035,.004,seal,X,24,.001)
  cyl(pt(c+.052,y,1.768),.026,.032,silver,X,8,.002)
  U([(c+.068,y,1.768),(c+.1,.987,1.781),(c+.101,.935,1.691),(c+.098,.931,1.44),(c+.056,.92,1.405)],.011,seal,.033)
  U([(c-.08,.897,1.686),(c-.08,1.007,1.818),(c+.08,1.007,1.818),(c+.08,.897,1.686)],.009,black,.038)
  cub(c,1.14,1.398,.057,.004,.08,white,.0015)
  for h,ma in [(1.422,wine),(1.408,base),(1.385,metal),(1.375,metal)]:cub(c,1.143,h,.044,.001,.009 if ma==wine else .003,ma,.0003)
 if index in [2,3]:
  baseplate(1.594)
  for j in range(2):
   x=u+(j-.5)*.47
   toolcase(x,1.597,.423,.224,caseDark if index==2 or not j else caseOrange,1.128,.302)
  if index==2:
   for j in range(5):outlet(u+(j-2)*.192)
  else:toolcase(u,1.242,.771,.273,caseYellow,1.141,.355,True)
 elif index==4:
  baseplate(1.06)
  for dx in [-.111,.123]:bottle_rack(u+dx)
  # 低位扁平编织水带，独立卷层和限位带
  z=.739;y=.981
  for j in [-1,1]:
   x=u+.244*j
   cyl(pt(x,y,z),.202,.011,silver,X,56,.002)
   tor(pt(x,y,z),.195,.007,metal,X,64,8)
   cub(x,1,z-.131,.027,.155,.258,metal,.003)
   cub(x,1,.486,.05,.33,.027,silver,.003)
   for k in [-1,1]:
    cyl(pt(x,1+k*.123,.503),.009,.012,iron,Z,8)
  cyl(pt(u,y,z),.16,.476,strap,X,64,.004)
  for i in range(6):
   x=u+(i-2.5)*.079
   lathe(pt(x,y,z),X,[(-.038,.156),(-.038,.177),(-.036,.183),(-.032,.186),(.032,.186),(.036,.183),(.038,.177),(.038,.156)],woven,64,0,True)
   for j in [-1,1]:tor(pt(x+j*.03,y,z),.1858,.0016,woven,X,60,8)
  for j in [-1,1]:
   x=u+j*.154
   cyl(pt(x,y,z),.19,.023,hose,X,56,.0017)
   cub(x,1.172,z+.017,.036,.014,.045,metal,.002)
   cub(x,1.181,z+.017,.021,.004,.029,darkAl,.001)
