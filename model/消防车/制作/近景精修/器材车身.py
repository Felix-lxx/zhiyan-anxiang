part('泵舱总成')
C=collection('三 器材舱和水路')
body=sub('器材车身')
group('上装承载梁',body)
box((5.35,0,1.123),(5.34,1.283,.149),wine,.012)
for x,d,z in [(3.752,2.119,2.773),(6.416,3.229,2.098)]:
 box((x,0,z),(d,1.816,.128),red,.018)
 for side,_ in sides:box((x,side*1.239,z), (d,.027,.127),red,.008)
 box((x,0,z+.075),(d-.03,2.479,.038),plate,.006)
 box((x,0,(z+1.192)*.5),(d-.04,1.39,z-1.201),base,.012)
 if stage>=4:
  for s,L in sides:
   box((x,s*1.252,z+.026),(d-.08,.009,.029),gold,.002)
   for xx in [x-d/2+.157,x+d/2-.157]:
    box((xx,s*1.253,z-.016),(.178,.034,.083),black,.007)
    box((xx,s*1.274,z-.016),(.144,.017,.061),cream,.005)
for x in [2.71,4.776]:
 box((x,0,2.029),(.074,2.479,1.401),red,.009)
box((7.53,0,1.256),(.075,1.319,1.561),metal,.009)
for s,L in sides:
 group(L+'轮眉',body)
 slab([(5.997,.524),(6.033,.524),(6.054,.93),(5.975,.93)],s*.706,s*1.199,black,.003)
 arch(3.01,s,.638,.58,black,1.252,.711)
 for x in axles[2:]:
  # 后双桥共用折线轮罩和下翻边
  arch(x,s,.581,.557,seal,1.161,.531)
  shape=[(x-.604,.524),(x-.566,.882),(x-.321,1.137),(x+.321,1.137),(x+.566,.882),(x+.604,.524)]
  slab(shape+[(x+.604,1.193),(x-.604,1.193)],s*.689,s*1.233,red,.006)
  for j,((a,z),(b,zz)) in enumerate(zip(shape,shape[1:])):
   beam((a,s*1.226,z),(b,s*1.226,zz),.017,.018,wine,.002)
   if j in [1,2,3]:
    for f in [.148,.852]:
     cyl((a+(b-a)*f,s*1.239,z+(zz-z)*f+.009),.006,.014,chrome,Y,8)
  box((x+.494,s*1.241,1.079),(.047,.024,.071),amber,.004)
 slab([(2.682,1.185),(2.682,1.062)]+arc(3.01,.635,lo=120,hi=0)+[(3.645,.408),(3.704,.408),(3.704,1.204)],s*.697,s*1.235,red,.005)
 for x in [1.992,3.599,7.203]:
  box((x,s*(.902 if x>7 else 1.034),.388),(.022,.641 if x>7 else .393,.51),tire,.005)
for x,d in [(4.282,.974),(7.628,.726)]:
 box((x,0,.995),(d,1.372,.22),base,.009)
C=collection('四 可卷收百叶')
curtains=[]
bays=[(2.702,3.704,1.228,2.686),(3.704,4.796,.461,2.686),(4.796,6.013,1.228,2.023),(6.013,7.233,1.228,2.023),(7.233,8.01,.461,2.023)]
def shutter(a,b,z0,z1,s,title,index):
 rear=s==0
 def pt(u,d,z):return (8.042+d,u,z) if rear else (u,s*(1.236+d),z)
 def block(u,d,z,w,t,h,m,be=.003):
  box(pt(u,d,z),(t,w,h) if rear else (w,t,h),m,be)
 u=(a+b)/2;w=b-a;h=z1-z0
 group(title+'导槽',body)
 for i in [a+.026,b-.026]:
  if index<2 and abs(i-3.704)<.044:
   if index==0:
    block(3.704,-.002,1.965,.045,.041,1.47,red,.003)
    for dx in [-.021,.021]:block(3.704+dx,.012,1.965,.011,.017,1.471,chrome,.002)
   else:block(3.704,-.227,.837,.061,.496,.79,red,.006)
   continue
  block(i,-.241,(z0+z1)/2,.051,.508,h+.044,red,.006)
  block(i,-.002,(z0+z1)/2,.064,.036,h+.016,red,.005)
  block(i+(.032 if i<u else -.032),.009,(z0+z1)/2,.022,.037,h,metal)
 block(u,-.232,z0-.038,w,.49,.075,red,.007)
 block(u,-.252,z0+.003,w-.091,.444,.022,plate)
 block(u,-.505,(z0+z1)/2,w-.089,.027,h,wall if not rear else iron)
 block(u,.007,z1,w,.048,.045,metal)
 block(u,-.315,z1-.021,w-.12,.065,.056,base)
 if stage<4:
  block(u,-.015,(z0+z1)/2,w-.108,.039,h-.039,silver)
  return
 assembly=sub(title,(0,0,0),body)
 count=round((h-.04)/.043);pitch=(h-.04)/count
 for j in range(count):
  z=z0+.017+(j+.5)*pitch
  p=sub(title+'帘片%02d'%(j+1),pt(u,-.005,z),assembly)
  curtains.append((p,s,z,z1-.027,index))
  group('卷帘',p)
  block(u+(.014 if index==0 else -.014 if index==1 else 0),-.005,z,w-(.072 if index<2 else .098),.013,pitch-.0012,shutterAl,.0014)
  block(u,.002,z-pitch*.445,w-.103,.002,.00135,metal,0)
  if not rear and 1.465<z<1.681:
   slope=-.62*s;dy=z-1.555;half=pitch/2-.001
   for i in range(-2,18):
    l=i*.626+dy*slope
    q=[(max(a+.051,min(b-.051,l+v+k*slope)),z+k) for v,k in [(0,-half),(.459,-half),(.459,half),(0,half)]]
    if min(q[1][0]-q[0][0],q[2][0]-q[3][0])>.005:slab(q,s*1.24,s*1.242,gold,.0004)
  if j==0:
   block(u,.011,z,w-.128,.027,.047,metal,.004)
   for sign in [-1,1]:
    block(u+(w*.5-.136)*sign,.034,z,.049,.072,.052,black,.006)
   rod(pt(a+.114,.064,z),pt(b-.114,.064,z),.016,chrome,16)
   block(u,.056,z,.087,.047,.044,black,.006)
   for xx in [a+.147,u,b-.147]:
    block(xx,.069,z,.034,.047,.075,black,.006)
    cyl(pt(xx,.094,z),.009,.006,chrome,X if rear else Y,12,.001)
   for dx in [-.31,0,.31]:
    block(u+dx*(w-.22),.027,z,.043,.043,.057,black,.002)
    cyl(pt(u+dx*(w-.22),.054,z),.01,.008,chrome,X if rear else Y,8)
 group(title+'内舱',body)
 for xx in [a+.031,b-.031]:
  if index<2 and abs(xx-3.704)<.05:continue
  for j in range(int(h/.237)+1):
   cyl(pt(xx,.017,z0+.055+j*(h-.11)/int(h/.237)),.009,.01,chrome,X if rear else Y,8)
 if not rear:
  block(u,.0,z0-.033,w-.084,.014,.019,metal)
  if z0<1:
   block(u,.006,z0-.062,w-.114,.015,.027,gold)
   rod(pt(a+.212,.024,z0-.142),pt(b-.212,.024,z0-.142),.014,chrome)
   for xh in [a+.214,b-.214]:
    block(xh,.015,z0-.102,.035,.046,.101,base)
    tor(pt(xh,.024,z0-.142),.046,.006,metal,X if rear else Y,32)
  else:
   block(b-.112,.003,z0-.112,.138,.043,.091,black)
   block(b-.112,.027,z0-.112,.111,.012,.065,cream)
   block(a+.138,.0,z0-.092,.118,.02,.04,amber)
 if rear:
  for i in range(3):
   block(0,-.247,.901+i*.402,w-.133,.399,.032,plate)
   for y in [-.265,.265]:
    block(y,-.244,.704+i*.407,.422,.339,.304,amber if i==0 else base,.034)
    block(y,-.061,.779+i*.407,.196,.028,.036,metal)
  return
 def out(xx,d,z):return (xx,d*s,z)
 for xx in [a+.093,b-.093]:
  block(xx,-.482,(z0+z1-.17)/2,.048,.024,h-.209,darkAl,.003)
  for kk in range(max(1,int((h-.193)/.087))):
   block(xx,-.469,z0+.067+.087*kk,.015,.003,.028,seal,.001)
  for zz in [z0+.064,z1-.232]:
   cyl(pt(xx,-.465,zz),.009,.008,silver,Y,8,.0006)
 block(u,-.334,z1-.154,w-.135,.273,.019,darkAl)
 block(u,-.288,z1-.158,w-.192,.088,.021,black)
 block(u,-.274,z1-.176,(w-.192)*.65,.037,.014,locker)
 for xx in [u-(w-.192)*.331,u+(w-.192)*.331]:
  block(xx,-.272,z1-.174,.024,.041,.024,metal)
  cyl(pt(xx,-.25,z1-.173),.004,.005,chrome,Y,8,.0004)
 # 横向拉丝门楣和加厚边梁固定铆钉
 for xx in [a+.078,u,b-.078]:
  cyl(pt(xx,.034,z1),.005,.006,chrome,Y,8,.0005)
 for xx in [a+.064,b-.064]:
  block(xx,-.343,(z0+z1)/2-.089,.018,.245,h-.301,metal)
 for dx in [-1,1]:
  xx=u+dx*(w/2-.087)
  box(out(xx,.812,(z0+z1)/2),(.029,.089,h-.092),metal,.005)
  for j in range(int(h/.1)-1):
   cyl(out(xx,.859,z0+.094+j*.1),.006,.009,black,Y,12,.001)
 if index in [0,1]:
  pump(s,index,out)
 else:
  equipment(s,index,u,w)
for s,L in sides:
 for i,vals in enumerate(bays):shutter(*vals,s,L+['泵舱','卷盘舱','接头舱','工具舱','气瓶舱'][i],i)
shutter(-.621,.621,.593,2.017,0,'尾舱',5)
group('尾围和双梯',body)
box((8.022,0,.494),(.203,2.512,.136),red,.015)
for s,L in sides:
 box((7.986,s*.923,1.34),(.151,.609,1.554),red,.015)
 for y in [.732,1.02]:
  pipe([(7.902,s*y,2.185),(8.229,s*y,2.176),(8.24,s*y,.599),(8.099,s*y,.593)],.023,silver,.084)
 for j in range(6):box((8.239,s*.876,.706+j*.248),(.084,.297,.029),plate,.005)
 if stage>=4:
  for j in range(5):
   z=.593+j*.288
   slab([(.633*s,z),(.977*s,z+.227),(.977*s,z+.361),(.633*s,z+.135)],8.063,8.068,gold,.001,0)
  for z in [.711,.847,.983,1.81,1.948]:
   box((8.077,s*1.133,z),(.063,.169,.124),black,.009)
   box((8.118,s*1.133,z),(.031,.145,.102),amber if z in [.983,1.81] else stop,.009)
  for i in range(5):
   y=.154+.229*i
   slab([((y-.107)*s,.444),(y*s,.444),((y+.092)*s,.541),((y-.013)*s,.541)],8.126,8.131,white,0,0)
box((8.103,0,.398),(.204,2.558,.066),metal,.009)
# 收拢支腿置于两处低位空隙
legs=[]
for xx in [3.912,7.581]:
 group('支腿横筒',body)
 box((xx,0,.379),(.279,2.154,.138),base,.009)
 for s,L in sides:
  jack=sub(L+str(xx)+'横向支腿',(xx,s*1.16,.378),body)
  foot=sub(L+str(xx)+'落脚',(xx,s*1.16,.228),jack);legs.append((jack,foot,s))
  group('滑梁',jack)
  box((xx,s*.675,.376),(.199,1.011,.098),metal,.006)
  cyl((xx,s*1.16,.348),.083,.171,wine)
  group('支脚',foot)
  cyl((xx,s*1.16,.327),.049,.21,chrome)
  sleeve=sub(L+str(xx)+'支腿中筒',(xx,s*1.16,.32),jack)
  group('支腿中筒',sleeve)
  cyl((xx,s*1.16,.327),.066,.211,metal)
  group('支脚',foot)
  cyl((xx,s*1.16,.226),.11,.037,iron)
flush()
