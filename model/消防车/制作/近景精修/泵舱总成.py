# 两扇帘共用上部内腔。左下为第二轴轮罩，向后接卷盘舱。
def pump(s,idx,out):
 def pt(x,y,z):return (x,s*y,z)
 def bend(seq,r,m,rr=.083):pipe([pt(*q) for q in seq],r,m,rr,24)
 def stand(x,y,z,h,r,m):cyl(pt(x,y,z),r,h,m,Z,40,.002)
 def dial(x,y,z,r= .063):
  cyl(pt(x,y,z),r,.062,black,Y,48)
  tor(pt(x,y+.035,z),r*.9,.007,chrome,Y)
  cyl(pt(x,y+.034,z),r*.817,.006,white,Y,48)
  for j in range(41):
   a=rad(226-j*6.75)
   rod(pt(x+(.54 if j%4==0 else .654)*r*cos(a),y+.039,z+(.54 if j%4==0 else .654)*r*sin(a)),pt(x+.74*r*cos(a),y+.039,z+.74*r*sin(a)),.00145 if j%4==0 else .00073,black if j<34 else wine,8)
  a=rad(102+36*sin(x*25+z*12))
  rod(pt(x-.21*r*cos(a),y+.042,z-.21*r*sin(a)),pt(x+.63*r*cos(a),y+.042,z+.63*r*sin(a)),.00172,black,8)
  for dr in [.79,.988]:tor(pt(x,y+.038,z),r*dr,.0017,metal,Y,40,6)
  for k in range(2):
   box(pt(x,y+.039,z-.34*r-.005*k),(.028-.01*k,.001,.002),black,.00035)
  cyl(pt(x,y+.05,z),r*.796,.002,glass,Y,40,.0005)
  cyl(pt(x,y-.082,z),r*.503,.112,iron,Y,20)
  box(pt(x,.816,z),(.083,.166,.074),darkAl,.004)
  cyl(pt(x,.923,z),.017,.091,metal,Y,16,.001)
  cyl(pt(x,y+.044,z),.004,.005,red,Y,16)
 def flange(x,y,z,ax,r):
  p=V(pt(x,y,z));axis=V(ax).normalized()
  cyl(p,r,.039,metal,axis,48)
  cyl(p,r*.971,.007,black,axis,48)
  U=axis.orthogonal().normalized();W=axis.cross(U)
  for j in range(8):
   a=j*pi/4
   cyl(p+.78*r*(U*cos(a)+W*sin(a)),r*.09,.054,chrome,axis,6,.001)
 def panel(x,y,z):
  box(pt(x,y,z),(.344,.185,.249),metal,.012)
  box(pt(x,y+.097,z),(.317,.015,.217),darkAl,.006)
  for i in range(4):
   for j in range(2):
    u=x-.112+i*.074;v=z+.044-j*.083
    cyl(pt(u,y+.11,v),.028,.027,black,Y)
    tor(pt(u,y+.123,v),.024,.0027,chrome,Y,24,8)
    box(pt(u,y+.107,v-.033),(.044,.004,.008),metal,.00065)
    if j==0:
     for a in [-1,1]:
      box(pt(u+a*.013,y+.11,v-.033),(.005,.002,.005),base,.00055)
    cyl(pt(u,y+.13,v),.02,.014,([white,white,white,stop] if j==0 else [amber,gold,black,amber])[i],Y)
  for dx in [-1,1]:
   for dz in [-1,1]:cyl(pt(x+dx*.147,y+.112,z+dz*.093),.006,.014,chrome,Y,8)
 if idx==0:
  # 观测仪表、下部歧管和主泵
  for k in range(2):
   x=2.971+.133*k
   stand(x,1,1.844,1.132,.029,chrome)
   for z in [1.35,1.561,1.734,1.992,2.228,2.36]:
    stand(x,1,z,.045,.042,brass if z>2 else metal)
    stand(x,1,z-.026,.011,.045,seal)
   bend([(x,1,2.391),(x,1,2.473),(x,.808,2.473)],.024,seal)
   for z in [1.824,2.139]:
    rod(pt(x,1,z),pt(x,1.109,z),.017,brass)
    dial(x,1.123,z,.061 if not k else .05)
  bend([(2.941,.824,1.316),(2.941,1.114,1.316),(3.411,1.114,1.316),(3.411,.894,1.316),(3.411,.894,1.791)],.052,chrome)
  bend([(3.146,1.115,1.319),(3.146,1.115,1.681),(3.549,1.115,1.681),(3.549,.913,1.681)],.047,chrome,.116)
  for x in [3.118,3.366]:flange(x,1.114,1.316,X,.082)
  for z in [1.41,1.537]:flange(3.146,1.115,z,Z,.074)
  for x in [3.271,3.617]:
   stand(x,.878,1.494,.382,.035,metal)
   box(pt(x,.878,1.267),(.162,.144,.024),silver,.005)
  for xx in [2.97,3.104]:
   for z in [1.497,2.289]:
    box(pt(xx,.864,z),(.046,.222,.036),darkAl,.003)
    tor(pt(xx,1,z),.033,.006,metal,Z,32,8)
    cyl(pt(xx,.933,z),.009,.057,chrome,X,8)
  for xx in [3.219,3.53]:
   cyl(pt(xx,1.167,1.681),.028,.079,metal,Y,24,.002)
   cyl(pt(xx,1.197,1.681),.014,.044,brass,Y,24,.001)
   tor(pt(xx,1.206,1.681),.047,.007,wine,Y,40,8)
   for j in range(3):
    v=j*2*pi/3
    rod(pt(xx,1.206,1.681),pt(xx+.046*cos(v),1.206,1.681+.046*sin(v)),.004,red,10)
   cyl(pt(xx,1.216,1.681),.01,.003,chrome,Y,8,.0005)
  x=3.424
  stand(x,.96,1.892,.518,.114,red)
  for z in [1.701,1.827,2.064]:
   stand(x,.96,z,.046,.157,red)
   for j in range(10):
    a=j*pi/5
    stand(x+.135*cos(a),.96+.135*sin(a),z+.019,.032,.011,metal)
  bend([(3.037,.882,1.937),(3.114,.96,1.937),(x,.96,1.937)],.044,red)
  flange(3.201,.96,1.937,X,.073)
  bend([(x,.96,2.061),(x,.96,2.257),(3.582,.976,2.257)],.081,red,.124)
  cyl(pt(3.439,1.033,2.211),.073,.111,wine,Y,40)
  cyl(pt(3.439,1.099,2.211),.041,.035,chrome,Y,24)
  cyl(pt(3.439,1.12,2.211),.026,.016,base,Y,8)
  # 斜向出管在共用导轨后方跨舱
  a=V(pt(3.531,.961,2.257));b=V(pt(4.313,1.134,2.384));v=b-a;w=v.normalized()
  rod(a,b,.045,base,40)
  for t0,t1,r,ma in [(0,.218,.073,red),(.212,.28,.067,chrome),(.28,.54,.069,black),(.54,.881,.052,iron),(.881,1,.068,chrome)]:
   rod(a+v*t0,a+v*t1,r,ma,48,.004)
  for j in range(11):cyl(a+v*(.302+.021*j),.073,.006,seal,w,40,.001)
  cyl(b+w*.001,.053,.006,gap,w,48);tor(b,.059,.007,chrome,w)
  bend([(3.504,.904,1.707),(3.568,1.08,1.707),(4.301,1.083,1.707),(4.301,.824,1.707)],.046,chrome,.124)
  flange(3.663,1.083,1.707,X,.074)
 else:
  # 低位卷盘与两根侧柱
  x=4.261;y=.965;z=.787
  # 螺旋单根水管，沿轴向连续绕卷并紧贴内层
  cyl(pt(x,y,z),.1987,.799,hose,X,80,.003)
  turns=20;rows=[]
  for j in range(64*turns+1):
   t=j/64;theta=2*pi*t+pi
   rr=.2177+.00068*sin(2*theta+t*.77)
   xx=x-.392+t*.0392
   rows.append([pt(xx+.0193*sin(a*pi/7),y+(rr+.01935*cos(a*pi/7))*cos(theta),z+(rr+.01935*cos(a*pi/7))*sin(theta)) for a in range(14)])
  loft(rows,hose,0,False,True)
  for side in (-1,1):
   xx=x+side*.409
   tor(pt(xx,y,z),.244,.007,chrome,X,72,8)
   for j in range(10):
    a=j*pi/5
    cyl(pt(xx+.016*side,y+.216*cos(a),z+.216*sin(a)),.009,.008,iron,X,8,.001)
   box(pt(xx,1.158,.532),(.046,.084,.089),metal,.004)
   cyl(pt(xx,1.202,.537),.011,.015,chrome,Y,8)
  for end in [-.372,.372]:cyl(pt(x+end,1.163,.512),.028,.025,iron,X,32,.001)
  for xx in [x-.363,x+.363]:
   box(pt(xx,1.142,1.041),(.038,.12,.034),metal,.003)
   box(pt(xx,.955,1.041),(.032,.397,.024),metal,.003)
   cyl(pt(xx,1.205,1.042),.009,.01,chrome,Y,8)
  cyl(pt(x,1.187,1.041),.012,.734,metal,X,36)
  cyl(pt(x,1.187,1.041),.017,.663,chrome,X,36,.001)
  for xx in [x-.299,x+.299]:cyl(pt(xx,1.187,1.041),.018,.012,iron,X,24,.001)
  for sign in [-1,1]:
   xx=x+sign*.411
   cyl(pt(xx,y,z),.249,.024,silver,X,64)
   cyl(pt(xx+sign*.024,y,z),.118,.058,metal,X,48)
   cyl(pt(xx+sign*.043,y,z),.069,.065,iron,X,48)
   slab([(xx-.041,.478),(xx+.041,.478),(xx+.028,.804),(xx-.028,.804)],s*.888,s*1.018,metal,.006)
   box(pt(xx,1,.502),(.128,.327,.033),silver,.004)
  rod(pt(3.804,1.163,.512),pt(4.711,1.163,.512),.021,chrome)
  bend([(3.825,.961,.786),(3.794,1.122,.786),(3.794,1.122,1.38),(4.046,1.096,1.38),(4.046,1.096,1.706)],.033,chrome,.073)
  for zz in [1.113,1.257]:flange(3.794,1.122,zz,Z,.057)
  for xx in [3.946,4.163,4.53]:
   stand(xx,.878,1.786,1.42,.026,metal)
   for zz in [1.147,1.578,1.936,2.168,2.429]:stand(xx,.878,zz,.034,.039,brass)
  box(pt(4.313,.911,1.278),(.659,.241,.282),iron,.012)
  box(pt(4.46,.845,1.728),(.129,.177,.138),darkAl,.009)
  panel(4.46,1.014,1.729)
  for k in range(3):
   bend([(4.39+.053*k,.935,1.646),(4.39+.053*k,.935,1.54),(4.307+.051*k,.93,1.488),(4.307+.051*k,.93,1.389)],.009,seal,.03)
   stand(4.307+.051*k,.93,1.415,.032,.016,brass)
  for i in range(2):
   xx=3.943+i*.173
   stand(xx,1.002,1.943,.399,.036,red)
   dial(xx,1.061,2.07,.073)
   bend([(xx,.878,2.447),(xx,.878,2.491),(xx,.757,2.491)],.021,black,.029)
   flange(xx,1.002,1.826,Z,.059)
  bend([(4.02,.97,1.157),(4.024,1.137,1.157),(4.523,1.137,1.157),(4.605,1.137,1.249),(4.605,1.137,1.513),(4.596,.902,1.513)],.028,chrome)
  for xx in [4.152,4.475]:flange(xx,1.137,1.157,X,.048)
  for xx in [4.357,4.473,4.594]:
   cyl(pt(xx,1.052,1.316),.047,.067,metal,Y)
   cyl(pt(xx,1.091,1.316),.034,.023,black,Y)
   tor(pt(xx,1.11,1.316),.031,.004,chrome,Y)
