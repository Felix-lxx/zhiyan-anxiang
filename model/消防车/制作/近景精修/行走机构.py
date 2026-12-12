C=collection('二 车架和四轴')
ch=sub('承载底盘')
group('纵梁横梁',ch)
for s,L in sides:
 box((4.117,s*.437,.923),(7.834,.091,.251),base,.009)
 for z in [.805,1.04]:box((4.122,s*.432,z),(7.85,.136,.022),iron,.004)
for x in [.35,1.86,2.45,3.68,4.42,5.07,6.02,7.15,7.92]:box((x,0,.935),(.123,.799,.162),base,.006)
if stage>=3:
 group('动力传动',ch)
 box((1.133,0,.848),(1.29,.721,.56),iron,.055)
 box((1.22,0,.578),(.834,.54,.104),base,.025)
 lathe((1.752,0,.721),X,[(0,.247),(.171,.249),(.206,.196),(.68,.173),(.794,.08)],iron,40,.007)
 for i in range(7):cyl((1.998+i*.069,0,.721),.19,.018,metal,X)
 for a,b in [((2.534,0,.721),(5.405,0,R)),((5.405,0,R),(6.625,0,R))]:
  rod(a,b,.061,metal,36)
  for t in [.05,.94]:
   v=V(a).lerp(V(b),t);cyl(v,.099,.075,iron,V(b)-V(a))
 for s,L in sides:
  box((4.194,s*.593,.749),(1.008,.286,.48),metal,.054)
  for x in [3.858,4.53]:box((x,s*.596,.753),(.062,.298,.5),base,.009)
  pipe([(1.127,s*.359,.643),(1.723,s*.29,.409),(3.455,s*.279,.427),(4.684,s*.267,.44),(4.887,s*.667,.443)],.042,iron,.19)
  cyl((4.041,s*.277,.435),.114,.686,metal,X)
steers={};wheels=[];links=[]
for i,x in enumerate(axles):
 group('第%d桥'%(i+1),ch)
 box((x,0,R),(.143,2.027,.116),iron,.021)
 if stage>=3:
  if i>1:
   lathe((x,0,R),Y,[(-.956,.079),(-.299,.094),(-.191,.155),(-.086,.216),(.092,.216),(.202,.154),(.297,.094),(.956,.079)],iron,48,.007)
   cyl((x+.18,0,R),.151,.073,base,X)
   for k in range(12):cyl((x+.218,.124*cos(k*pi/6),R+.124*sin(k*pi/6)),.015,.024,metal,X,6)
  for s,L in sides:
   group(L+str(i+1)+'钢板簧及吊架',ch)
   y=s*.491
   for j in range(5):
    h=(.566 if i<2 else .489)-.058*j
    slab([(x+d*h/9,.711+.092*(d*h/4.9)**2-.023*j+q) for q,seq in [(0,range(-9,10)),(.019,range(9,-10,-1))] for d in seq],y-.06,y+.06,iron,.003)
   for u in [-1,1]:
    xx=x+u*(.566 if i<2 else .489)
    box((xx,y,.851),(.097,.161,.155),base,.009);cyl((xx,y,.804),.049,.201,metal,Y)
    pipe([(x+u*.074,y-.081,.741),(x+u*.074,y-.081,.433),(x+u*.074,y+.081,.433),(x+u*.074,y+.081,.741)],.013,metal)
   box((x,y,.597),(.233,.159,.086),base,.009)
   a=(x+.067,s*.562,.502);b=(x+.299,s*.514,.966)
   rod(a,b,.027,chrome);rod(V(a).lerp(V(b),.39),b,.048,black)
   for p in [a,b]:cyl(p,.057,.17,iron,Y)
   if i<2:
    cyl((x,s*.858,R),.066,.282,base)
    ln=sub(L+str(i+1)+'横拉杆',(x+.205,0,.465),ch)
    links.append((ln,i,s));group('横拉杆',ln);rod((x+.205,0,.465),(x+.205,s*.83,.465),.026,metal)
    cyl((x+.205,0,.465),.035,.177,iron,Y)
 for s,L in sides:
  tag=L+str(i+1)
  steer=sub(tag+'转向节' if i<2 else tag+'后桥座',(x,s*1.063,R),ch)
  if i<2:steers[i,s]=steer
  group(tag+'制动与主销',steer)
  if stage>=3:
   cyl((x,s*.902,R),.221,.051,metal,Y,48)
   box((x+.17,s*.919,R+.076),(.122,.106,.171),iron,.019)
   if i<2:
    rod((x,s*1.063,R),(x+.205,s*.83,.465),.036,iron)
    cyl((x+.205,s*.83,.465),.05,.093,base)
  rotor=sub(tag+'滚动',(x,s*1.063,R),steer);wheels.append((i,s,rotor))
  group(tag+'轮组',rotor)
  for uid,y0 in enumerate([1.063] if i<2 else [1.063,.73]):
   c=(x,s*y0,R);A=(0,s,0)
   prof=[(-.126,.301),(-.149,.336),(-.156,.389),(-.151,.441),(-.139,.475),(-.12,.497),(-.099,.504),(.099,.504),(.12,.497),(.139,.475),(.151,.441),(.156,.389),(.149,.336),(.126,.301)]
   if stage<3:prof[6:8]=[(-.099,R),(.099,R)]
   lathe(c,A,prof,tire,96,0,True)
   if stage>=3:
    for d,r in [(.153,.424),(.149,.459),(.143,.469),(.155,.367),(.152,.351),(.154,.379),(.141,.321),(.149,.443)]:tor((x,s*(y0+d),R),r,.0027,rub,Y,80,7)
    for row in range(5):
     n=64 if row in [0,4] else 72
     for j in range(n):
      shift=(row%2)*.37+.052*sin(j*2*pi/9);a=(j+shift)*2*pi/n
      u=(row-2)*.051
      t=(1 if row<2 else -1)*(.004 if row in (0,4) else .008)
      pts=[(-.022,-.016-t),(-.017,-.018-t),(.021,-.018+t),(.022,.014+t),(.016,.018+t),(-.022,.018-t)]
      if row in (0,4):
       dr=1 if row==4 else -1
       pts=[(-.022*dr,-.022),(.014*dr,-.022),(.026*dr,-.017),(.026*dr,.019),(.016*dr,.022),(-.022*dr,.022)]
      rows=[]
      for r in [.49,.516 if row in [1,2,3] else .513]:
       rows.append([(x+(r-max(abs(u+w)-.103,0)*.34)*sin(a+v/.514),s*(y0+u+w),R+(r-max(abs(u+w)-.103,0)*.34)*cos(a+v/.514)) for w,v in pts])
      loft(rows,tire,.0014)
   lathe(c,A,[(-.147,.288),(-.143,.311),(-.116,.314),(-.104,.302),(.113,.302),(.142,.314),(.163,.311),(.163,.298),(.147,.287),(.116,.28),(.111,.269),(-.122,.27)],silver,72,.002,True)
   if uid==1:cyl(c,.274,.144,iron,Y)
  depth=.13 if i<2 else -.061
  c=(x,s*1.063,R)
  # 冲压盘过渡到开孔带，后双胎使用反装深碗
  lathe(c,A,[(depth-.034,.066),(depth-.029,.189),(depth+.004,.19),(depth+.015,.167),(depth+.016,.112),(depth+.006,.071)],rim,100,.001,True)
  lathe(c,A,[(depth-.028,.266),(depth+.007,.264),(.123,.279),(.149,.292),(.152,.303),(.139,.308),(.095,.293),(depth-.035,.28)],rim,100,.001,True)
  for k in range(10):
   alpha=k*pi/5+.157
   def patch(t,rr,dd):return (x+rr*cos(t+alpha),s*(1.063+depth+dd),R+rr*sin(t+alpha))
   rect=[]
   for j in range(8):rect.append((.187+.082*j/8,-pi/10))
   for j in range(8):rect.append((.269,-pi/10+j*pi/40))
   for j in range(8):rect.append((.269-.082*j/8,pi/10))
   for j in range(8):rect.append((.187,pi/10-j*pi/40))
   shell=[]
   for rr,t in rect:
    a=atan2(.227*t,rr-.227)
    def hole(r,d):return patch(sin(a)*r/.227,.227+r*cos(a),d)
    shell.append([patch(t,rr,-.016),patch(t,rr,.001),hole(.037,.006),hole(.032,.004),hole(.029,-.002),hole(.029,-.015),hole(.034,-.021)])
   loft(shell,rim,0,True,True)
  cyl((x,s*(1.063+depth-.052),R),.269,.031,gap,Y,64)
  for r,h,d in [(.315,.004,.157),(.293,.004,.151),(.182,.002,depth+.013),(.106,.004,depth+.044)]:
   tor((x,s*(1.063+d),R),r,h,chrome,Y,88)
  cyl((x,s*(1.063+depth),R),.116,.085,iron,Y,48,.006)
  cyl((x,s*(1.121+depth),R),.086,.048,black,Y,48,.005)
  if stage>=3:
   for j in range(10):
    a=j*pi/5
    for r,d,rr,m,n in [(.149,.016,.024,metal,24),(.149,.033,.017,chrome,6),(.149,.046,.01,iron,20),(.096,.048,.009,metal,6)]:
     q=a+(.157 if r>.2 else 0)
     loc=(x+r*cos(q),s*(1.063+depth+d),R+r*sin(q))
     cyl(loc,rr,.023,m,Y,n,.002)
     if r==.149 and d==.033:tor(loc,.018,.002,metal,Y,24,6)
   rod((x+.265,s*1.184,R),(x+.256,s*1.231,R),.006,black)
   for j in range(96):
    a=j*pi/48
    for ww,hh,rr,dy in [(.014,.03,.473,.14),(.006,.012,.352,.153)]:
     box((x+rr*sin(a),s*(1.063+dy),R+rr*cos(a)),(ww,.006,hh),tire,.001,Matrix.Rotation(a,3,'Y'))
   for r,d in [(.062,.081),(.091,.042),(.125,.026)]:
    tor((x,s*(1.063+depth+d),R),r,.003,iron,Y,48)
   for t1 in range(8):
    ang=t1*pi/4
    cyl((x+.071*cos(ang),s*(1.063+depth+.081),R+.071*sin(ang)),.007,.01,iron,Y,8)
   for k,t in enumerate('RADIAL'):
    a=pi+(k-2.5)*.088
    txt(t,(x-s*.403*sin(a),s*1.222,R+.403*cos(a)),.028,.037,rub,A,(-s*sin(a),0,cos(a)))
   # 轮胎侧壁凸字按圆弧排布
   for k,t in enumerate('315/80 R22.5'):
    if t==' ':continue
    a=(k-5.5)*.061
    txt(t,(x-s*.403*sin(a),s*1.22,R+.403*cos(a)),.018,.031,rub,A,(-s*sin(a),0,cos(a)))
flush()
