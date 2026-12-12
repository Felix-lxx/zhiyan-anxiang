# 线性 PBR 表面输入。长度为一幅平铺纹理对应的米数。
from pathlib import Path
import numpy as np,cv2,json,math
D=Path(__file__).resolve().parent;T=D.parents[1]/'贴图'/'近景精修';T.mkdir(exist_ok=True)
rng=np.random.default_rng(937136)
# 底色以 sRGB 指定。通道包括底色、切线法线、粗糙度和金属度
spec=[
('箱体黄','ecad17',.421,0,'塑胶',.35,1024,.063),
('箱体橙','d05b0c',.392,.013,'塑胶',.35,1024,.056),
('工具箱黑','26272a',.442,0,'塑胶',.37,1024,.025),
('气瓶黄','e9b61e',.304,.093,'漆',.42,1024,.266),
('束带','232322',.699,0,'编织',.227,1024,0),
('织物水带','ded8c7',.733,0,'编织',.224,1024,0),
('舱壁','939799',.424,.784,'内衬',.36,1024,.025),
('消防红','a90f18',.222,.14,'漆',.625,2048,.56),
('暗红','80111a',.285,.18,'漆',.63,1024,.32),
('白漆','ebece9',.264,.05,'漆',.54,1024,.36),
('胎','2a2928',.686,0,'胎壁',1.065,2048,0),
('胎肩','242424',.735,0,'胎面',.284,1024,0),
('橡胶','222325',.65,0,'橡胶',.31,1024,0),
('胶管','a31f16',.477,0,'编织',.27,1024,.08),
('密封','16181a',.54,0,'橡胶',.35,1024,0),
('框','282b2f',.353,.045,'塑胶',.37,2048,.05),
('底','303135',.44,.32,'喷粉',.56,1024,.042),
('铸','555453',.548,.74,'铸',.57,1024,0),
('钢','a29e99',.283,.927,'钢',.52,2048,.033),
('格栅','33363a',.4,.46,'喷粉',.265,1024,0),
('冲压钢圈','cfcac2',.241,.861,'车削',.665,2048,.088),
('镀铬','e0e1df',.112,.986,'铬',.36,1024,.058),
('光杯','eeeeed',.074,.99,'反射',.26,1024,.018),
('黄铜','c4995b',.266,.91,'钢',.36,1024,.022),
('铝','c2c2bf',.304,.86,'拉丝',.75,2048,.024),
('滑道氧化铝','78797b',.36,.84,'拉丝',.63,1024,.02),
('帘片铝','c4c4c1',.341,.655,'卷帘',1.21,2048,.135),
('菱板','bbbdbd',.323,.828,'菱板',.415,1024,.04),
('反光黄','ffe000',.29,.103,'反光',.31,1024,.19),
('座','292a2e',.665,0,'编织',.26,1024,0),
('内饰','48494c',.477,.014,'塑胶',.32,1024,.022),
('光学纹','e5e4de',.112,.71,'光学',.135,1024,.238),
('琥珀','ff8708',.178,.077,'光学',.195,1024,.38),
('尾灯','b40b0d',.178,.05,'光学',.209,1024,.43),
('警蓝','093c94',.129,.05,'光学',.181,1024,.59),
('灯罩','f7fbfe',.032,0,'玻璃',.52,1024,.115),
('风挡','e5f1ee',.022,0,'玻璃',1.63,2048,.082)]
def save(name,s):
 a=np.clip(np.rint(s),0,255).astype(np.uint8)
 (T/(name+'.png')).write_bytes(cv2.imencode('.png',a[:,:,::-1],[cv2.IMWRITE_PNG_COMPRESSION,3])[1].tobytes())
def noise(m,k=None):
 v=rng.standard_normal((m,k or m),dtype='f')
 if m==n and k is None:return v
 v=cv2.copyMakeBorder(v,2,2,2,2,cv2.BORDER_WRAP)
 return cv2.remap(v,(X*(k or m)+1.5),(Y*m+1.5),cv2.INTER_CUBIC)
def make(name,col,rough,met,typ,length,num,coat):
 global X,Y,n
 n=num
 Y,X=np.mgrid[:n,:n].astype('f')/n
 f=noise(n);p=noise(n//3);med=noise(80);low=noise(9);broad=noise(4)
 h=.4*f+.55*p
 gain=1.;height=.022;rv=.031
 wear=0;gx=0
 color=.55*med+.32*low+.2*broad+.26*f
 micro=.4*low+.33*med+.27*p+.34*f
 if typ=='漆':
  # 烤漆桔皮约 1 至 3 毫米，清漆的长反射线仍需连续
  h=.15*f+.75*noise(n//5)+.6*noise(n//10)+1.1*med
  gain=.5;height=.005;rv=.008
 elif typ in ('拉丝','钢','铬','卷帘','反射'):
  line=noise(n,5)*.65+noise(n,42)*.26+noise(n//3,7)*.33
  scuffs=np.maximum(noise(n,17)-2.41,0)*np.maximum(low+.35,0)
  h=.5*line+.12*f+.9*scuffs
  micro=.47*line+.26*low+.18*med+.1*f+1.15*scuffs
  color=.68*line+.30*low+.16*med
  gain,height,rv={'铬':(1.25,.005,.022),'钢':(3.25,.023,.056),'拉丝':(3.2,.037,.053),'卷帘':(2.65,.018,.044),'反射':(.48,.002,.01)}[typ]
 elif typ in ('车削','胎壁'):
  dx=X-.5;dy=Y-.5;r=np.hypot(dx,dy)*length
  if typ=='车削':
   marks=np.sin(2*math.pi*r/.0012)+.45*np.sin(2*math.pi*r/.00081)
   h=.34*marks+.075*f;micro=.36*marks+.128*med+.31*low+.12*f
   color=.45*marks+.48*low+.21*med;gain=3.9;height=.016;rv=.048
   wear=np.exp(-((r-.15)/.026)**2)*np.clip(.45+.25*low,0,1)*.095
  else:
   h=.37*f+.51*p+.34*med+.23*np.sin(2*math.pi*r/.00165)
   gain=4.1;height=.074;rv=.062
   gx=4.3*np.exp(-((r-.405)/.065)**2)+np.exp(-((r-.462)/.022)**2)*2.6
   color+=np.clip(.25+med+.48*low,0,1)**3*noise(330)*.47
 elif typ in ('橡胶','胎面','塑胶','喷粉','铸'):
  h=.5*f+.7*p+.4*med
  gain,height,rv={'塑胶':(1.95,.043,.04),'橡胶':(2.3,.048,.054),'胎面':(4.8,.093,.072),'喷粉':(2.9,.062,.051),'铸':(5.3,.128,.087)}[typ]
  if typ=='胎面':gx=4.2*np.maximum(.07+low*.33+med*.16+.12*f,0)
  if typ=='铸':h-=np.clip(-p-1.55,0,1)*.77
 elif typ=='内衬':
  # 冲压不锈钢内衬的细小压点
  u=(X*17+.5)%1-.5;v=(Y*17+.5)%1-.5
  t=np.sqrt(u*u+v*v)
  dim=np.clip((.134-t)/.08,0,1)
  h=.24*f+.44*noise(n,17)-3.2*dim
  color=.38*low+.28*med+.6*noise(n,6)-6.8*dim
  gain=2.32;height=.132;rv=.052
 elif typ=='菱板':
  u=((X+Y)*17+.5)%1-.5;v=((Y-X)*17+.5)%1-.5
  def dome(u,v):return np.clip(1-(u/.093)**2-(v/.397)**2,0,1)**.64
  c=dome(u,v)+dome((v%1)-.5,(u%1)-.5)
  h=.063*f+.11*p+7.9*c;micro+=.2-c*.32;gain=2.7;height=.227;rv=.032
 elif typ=='反光':
  cells=np.cos(2*math.pi*X*175)*np.cos(2*math.pi*Y*175)
  h=.33*cells+.19*f;gain=1.64;height=.049;rv=.039
 elif typ=='编织':
  q=2*math.pi*(X+Y)*123;u=2*math.pi*(X-Y)*123
  h=.4*f+np.cos(q)*.5+np.sin(u)*np.sin(q*.5)*.4
  color+=h*.74;gain=3.4;height=.123;rv=.061
 elif typ=='光学':
  h=np.cos(X*2*math.pi*87)*.38+np.sin(Y*2*math.pi*60)*.4
  gain=1.;height=.22;rv=.017
 elif typ=='玻璃':
  gain=.16;height=.001;rv=.003
 col=np.array([int(col[i:i+2],16) for i in (0,2,4)],dtype='f')
 rgb=col[None,None,:]+(color*gain+gx)[:,:,None]
 if not np.isscalar(wear):rgb*=1-wear[:,:,None]
 save(name+'底色',rgb)
 dx=(np.roll(h,1,1)-np.roll(h,-1,1))*(.5*height)
 dy=(np.roll(h,-1,0)-np.roll(h,1,0))*(.5*height)
 nz=1/np.sqrt(1+dx**2+dy**2)
 save(name+'法线',np.stack([dx*nz,dy*nz,nz],2)*127.5+127.5)
 save(name+'粗糙金属',np.stack([np.ones_like(f),np.clip(rough+micro*rv+wear,0,1),np.full_like(f,met)],2)*255)
 print(name,typ,flush=True)
(T/'表面配置.json').write_text(json.dumps(spec,ensure_ascii=False,indent=1),encoding='utf8')
cv2.setNumThreads(3)
for par in spec:make(*par)
