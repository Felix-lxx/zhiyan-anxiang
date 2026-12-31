import * as T from 'three'
import { Miniature, group, ink as c, type V3 } from './parts'
import { apartment, engine, hydrant, tree } from './district'

// Side profile of a sewn, open handbook. Each leaf is a solid strip of paper
// with a curved gutter and an exposed edge, rather than a texture on a plane.
function pages(m:Miniature,p:T.Object3D,sign:number) {
  const side=group(p); side.scale.x=sign
  m.box(side,[1.91,.062,0],[3.96,.21,4.63],c.pine,.075)
  m.box(side,[1.92,.16,0],[3.83,.054,4.49],c.brass,.025,[0,0,0],'metal')
  m.box(side,[1.9,.199,0],[3.8,.047,4.46],c.fir,.016)
  const shades=[0xceaf7c,0xe9cea0,0xd1b783,0xf6e3bd,0xe8cd9e,0xffedc4,0xeed6a8,0xfff2d3]
  for(const [i,color] of shades.entries()){
    const height=.211+i*.045
    const lift=i*.018
    const w=3.7-i*.012
    const s=new T.Shape()
    s.moveTo(0,height-.029)
    s.bezierCurveTo(.45,height+lift,1.47,height+lift,w,height-.016)
    s.lineTo(w,height+.038)
    s.bezierCurveTo(1.47,height+lift+.075,.45,height+lift+.075,0,height+.026)
    s.closePath()
    m.shape(side,new T.ExtrudeGeometry(s,{depth:4.225,bevelEnabled:false,curveSegments:20}),color,[0,0,-2.1125])
  }
  for(const s of [-1,1]){
    m.box(side,[3.61,.188,s*2.254],[.45,.027,.076],c.brass,.008)
    m.box(side,[3.835,.188,s*2.05],[.074,.027,.46],c.brass,.008)
  }
  // Fine double rules and marginalia follow the curve on the paper.
  for(const z of [1.89,1.94,-1.94]){
    m.tube(side,[[.125,.605,z],[.47,.686,z],[1.12,.715,z],[1.86,.701,z],[2.6,.665,z],[3.4,.595,z]],.009,0xbe9d65)
  }
  for(const x of [3.325,3.38])m.box(side,[x,.602,0],[.012,.013,3.87],c.brass)
}
function ribbon(m:Miniature,p:T.Object3D) {
  const curve=new T.CatmullRomCurve3([
    new T.Vector3(0,.54,-2.18),new T.Vector3(0,.56,1.78),new T.Vector3(.035,.532,2.12),
    new T.Vector3(.046,.15,2.37),new T.Vector3(.28,-.02,2.76),new T.Vector3(.54,.021,3),
  ])
  const geo=new T.PlaneGeometry(1,1,2,48)
  const vertices=geo.getAttribute('position')
  for(let n=0;n<vertices.count;n++){
    const column=n%3-1, t=Math.floor(n/3)/48
    const pt=curve.getPoint(t-(column===0?t**10*.053:0))
    vertices.setXYZ(n,pt.x+column*.17,pt.y,pt.z-column*.11*t**3)
  }
  geo.computeVertexNormals()
  m.shape(p,geo,c.red)
  m.tube(p,[[.05,.135,2.37],[.135,.035,2.52],[.25,.018,2.67]],.01,c.brass)
}

function readingRoom(m:Miniature){
  const p=m.part(m.root,[-1.694,.743,-.554],'community')
  m.box(p,[-.12,-.026,0],[2.472,.11,1.89],0x91a574,.065)
  apartment(m,group(p,[-.558,0,-.144]),5,1.274,1.01,0xf5d6a4)
  apartment(m,group(p,[.597,0,.003]),3,.948,1,c.chalk)
  for(const [x,z,h] of [[-1.32,.24,.93],[-.85,.766,.63],[1.063,.71,1.034],[1.195,-.619,1.32],[-1.37,-.688,1.2]] as V3[])
    tree(m,p,x,0,z,h)
  m.rise(p,.14)
  m.anchor(p,'community',[-.55,2.4,0])

  const home=m.part(m.root,[1.618,.73,-.927],'kitchen')
  m.box(home,[0,-.038,0],[2.375,.116,1.48],0xb7bd86,.083)
  const store=group(home,[0,0,-.025])
  // Open kitchen wall, tiled floor, hood, hob and copper cookware.
  m.box(store,[0,.048,0],[1.94,.09,1.22],c.paper,.022)
  m.box(store,[0,.81,-.57],[1.935,1.57,.082],0xffebbe,.017)
  m.box(store,[-.932,.81,0],[.084,1.57,1.155],0xf1cb93,.02)
  m.box(store,[0,.331,-.135],[1.785,.565,.59],c.fir,.021)
  for(let i=0;i<3;i++){
    m.box(store,[-.57+i*.57,.33,.166],[.54,.436,.022],0x82ad8b,.013)
    m.box(store,[-.57+i*.57,.472,.184],[.18,.023,.034],c.brass)
  }
  m.box(store,[0,.644,-.145],[1.837,.09,.7],c.chalk,.02)
  m.box(store,[.35,.713,-.16],[.75,.062,.451],c.dark,.02)
  m.cylinder(store,[.39,.831,-.158],.157,.204,c.clay)
  m.cylinder(store,[.39,.95,-.158],.18,.045,c.brass)
  m.rod(store,[.524,.854,-.157],[.813,.924,-.157],.032,c.dark)
  m.box(store,[.378,1.329,-.304],[.714,.113,.506],c.slate,.023)
  m.box(store,[.378,1.476,-.425],[.365,.274,.218],c.smoke)
  m.box(store,[-.5,1.301,-.303],[.594,.459,.502],c.fir,.023)
  m.box(store,[-.501,1.294,-.042],[.49,.355,.018],0x96bca0,.012)
  m.box(store,[.005,1.627,-.566],[2.024,.079,.184],c.clay,.02)
  m.box(store,[-.943,1.627,0],[.15,.079,1.289],c.clay,.019)
  tree(m,home,1.322,0,-.332,1.21,c.olive)
  tree(m,home,1.315,0,.197,.884)
  hydrant(m,home,-.969,.05,.686,1.09)
  m.anchor(home,'kitchen',[.509,1.398,-.17])
  m.rise(home,.24)
}

export function fieldBook(){
  const m=new Miniature()
  const back=m.part(m.root,[0,0,0],'official')
  pages(m,back,-1)
  pages(m,back,1)
  m.cylinder(back,[0,.165,0],.217,4.58,c.pine,[Math.PI/2,0,0])
  for(const z of [-2.147,2.147])m.cylinder(back,[0,.165,z],.233,.093,c.brass,[Math.PI/2,0,0])
  ribbon(m,back)
  for(const [i,z]of [.876,1.05,1.224,1.398,1.572].entries()){
    const x0=-2.77+i*.009
    m.tube(back,[[x0,.659,z],[-2.28,.697,z],[-1.47,.722,z],[-1.13+i*.076,.724,z]],i===0?.032:.014,i===0?c.fir:0xb5ac85)
  }
  for(const [i,z]of [-.96,-.56,-.16].entries())m.box(back,[-3.676,.434,z],[.465,.042,.282],[c.red,c.brass,c.fir][i],.016)
  m.anchor(back,'official',[-2.011,.723,1.165])
  readingRoom(m)
  const truck=m.part(m.root,[1.732,.762,.96],'dispatch',-.075)
  m.box(truck,[0,-.056,0],[2.925,.114,1.392],0x647e72,.074)
  for(let i=0;i<7;i++)m.box(truck,[-1.22+i*.4,.007,.578],[.222,.012,.032],c.chalk)
  const vehicle=group(truck,[0,0,-.05]);vehicle.scale.setScalar(.91)
  engine(m,vehicle)
  m.rise(truck,.34)
  m.anchor(truck,'dispatch',[.61,.791,.33])
  return m.finish()
}
