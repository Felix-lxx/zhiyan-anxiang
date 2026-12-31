import type { Object3D } from 'three'
import { type Miniature, ink as c, group, type V3 } from './parts'

const flat:V3=[Math.PI/2,0,0]
const side:V3=[0,0,Math.PI/2]

export function tree(m:Miniature,base:Object3D,x:number,y:number,z:number,h:number,tone=c.leaf) {
  const p=group(base,[x,y,z]); p.scale.setScalar(h)
  m.cylinder(p,[0,.3,0],.047,.6,0x71543a,[0,0,0],.035,'paint',8)
  m.ball(p,[0,.64,0],[.32,.42,.31],tone,true)
  m.ball(p,[.13,.79,-.06],[.23,.31,.25],tone===c.leaf?0x629561:0xb7be73,true)
  m.ball(p,[-.16,.59,.11],[.21,.23,.18],0x3f7752,true)
}

// Small residential block with recessed windows, a stairwell and a rooftop tank.
export function apartment(m:Miniature,base:Object3D,storeys=4,width=1.48,depth=.95,wall=c.chalk) {
  const h=storeys*.42,w=width/2,d=depth/2
  m.box(base,[0,h/2,0],[width,h,depth],wall,.025)
  m.box(base,[0,.16,0],[width+.04,.32,depth+.035],c.clay,.012)
  m.box(base,[0,h+.03,0],[width+.11,.09,depth+.1],c.pine,.02)
  m.box(base,[0,h+.09,0],[width,.05,depth],c.smoke,.015)
  m.box(base,[-w*.44,h+.19,-.04],[.39,.2,.36],c.paper,.018)
  m.box(base,[-w*.44,h+.31,-.04],[.44,.055,.4],c.fir,.012)
  m.cylinder(base,[.43*w,h+.19,-.16],.11,.16,c.chalk)
  m.cylinder(base,[.43*w,h+.28,-.16],.12,.03,c.slate)
  m.box(base,[0,h/2,d],[.29,h,.055],c.fir,.016)
  for(let i=0;i<storeys;i++) {
    const y=.22+.42*i
    for(const sx of [-1,1]) {
      const x=sx*w*.58
      m.box(base,[x,y,d+.025],[w*.58,.25,.048],c.dark)
      for(let j=0;j<2;j++){
        m.box(base,[x+(j-.5)*w*.247,y,d+.054],[w*.21,.198,.018],(i+sx+j+1)%4===1?c.straw:c.glass,
          0,[0,0,0],(i+sx+j+1)%4===1?'lamp':'satin')
      }
      m.box(base,[x,y-.14,d+.06],[w*.66,.045,.14],wall,.006)
      for(const sz of [-1,1]){
        m.box(base,[sx*(w+.005),y,sz*d*.48],[.028,.22,.2],c.glass)
        m.box(base,[sx*(w+.02),y-.12,sz*d*.48],[.07,.03,.23],c.paper)
      }
    }
    if(i>0)m.box(base,[0,y,d+.033],[.127,.192,.023],c.straw)
  }
  m.box(base,[0,.17,d+.06],[.29,.34,.075],c.dark)
  m.box(base,[0,.36,d+.12],[.42,.055,.27],c.straw,.012)
  m.box(base,[0,.038,d+.15],[.44,.076,.34],c.paper,.02)
}

export function engine(m:Miniature,base:Object3D) {
  // Forward is +X. The hose locker is visible on either side of the vehicle.
  m.box(base,[0,.25,0],[2.68,.22,.87],c.dark,.05)
  m.box(base,[-.43,.63,0],[1.79,.76,.99],c.red,.045,[0,0,0],'satin')
  m.box(base,[.92,.65,0],[.87,.81,1.01],c.vermilion,.095,[0,0,0],'satin')
  m.box(base,[1.328,.8,0],[.073,.314,.912],c.glass,.035,[0,0,-.095],'satin')
  m.box(base,[1.375,.456,0],[.062,.21,.49],c.tire,.016)
  for(const y of [.4,.46,.52])m.box(base,[1.412,y,0],[.024,.017,.4],c.nickel)
  m.box(base,[1.36,.27,0],[.15,.155,1.07],c.nickel,.035)
  m.box(base,[-1.33,.26,0],[.11,.15,1.06],c.slate,.016)
  m.box(base,[.91,1.05,0],[.78,.065,.978],c.chalk,.03)
  m.box(base,[1.12,1.122,0],[.14,.093,.75],c.dark,.017)
  for(const s of [-1,1]) {
    m.box(base,[1.12,1.171,s*.226],[.145,.074,.3],s===1?0xf13522:0x438298,.026,[0,0,0],'satin')
    m.box(base,[1.37,.471,s*.366],[.057,.115,.164],c.chalk,.017,[0,0,0],'lamp')
    m.box(base,[.938,.803,s*.501],[.59,.29,.036],c.glass,.03,[0,0,0],'satin')
    m.box(base,[.842,.803,s*.524],[.036,.29,.015],c.red)
    m.box(base,[.917,.568,s*.504],[.773,.077,.025],c.straw)
    m.rod(base,[1.24,.8,s*.5],[1.24,.81,s*.607],.021,c.dark)
    m.box(base,[1.24,.77,s*.616],[.06,.169,.082],c.tire,.02)
    m.box(base,[-.434,.949,s*.5],[1.734,.053,.018],c.straw)
    for(const x of [-.994,-.435,.124]){
      m.box(base,[x,.694,s*.5],[.476,.407,.033],c.dark,.015)
      m.box(base,[x,.696,s*.519],[.424,.365,.025],0xb9c8bd,.01,[0,0,0],'metal')
      for(let i=0;i<5;i++)m.box(base,[x,.565+.063*i,s*.535],[.42,.009,.018],c.slate)
      m.box(base,[x,.57,s*.552],[.144,.024,.032],c.dark)
    }
    for(const x of [-.956,-.414,.963]){
      m.cylinder(base,[x,.241,s*.483],.239,.146,c.tire,flat)
      m.cylinder(base,[x,.241,s*.56],.133,.025,c.nickel,flat,.133,'metal')
      m.cylinder(base,[x,.241,s*.581],.082,.018,c.slate,flat)
      m.cylinder(base,[x,.241,s*.597],.041,.021,c.brass,flat)
    }
    m.box(base,[-.32,1.112,s*.155],[2.28,.079,.051],c.nickel,.012,[0,0,0],'metal')
    m.box(base,[-.423,1.037,s*.42],[1.731,.045,.055],c.straw)
  }
  for(let i=0;i<13;i++)m.box(base,[-1.35+i*.172,1.116,0],[.048,.048,.27],c.nickel)
  m.box(base,[.18,1.052,0],[.28,.07,.5],c.slate)
}

export function hydrant(m:Miniature,base:Object3D,x:number,y:number,z:number,scale=1){
  const g=group(base,[x,y,z]);g.scale.setScalar(scale)
  m.cylinder(g,[0,.226,0],.114,.45,c.red)
  m.cylinder(g,[0,.037,0],.155,.072,c.fir)
  m.ball(g,[0,.44,0],[.131,.12,.131],c.vermilion)
  m.cylinder(g,[0,.422,0],.15,.048,c.straw)
  m.cylinder(g,[0,.266,0],.067,.369,c.red,side)
  m.cylinder(g,[0,.26,.105],.074,.077,c.brass,flat,.074,'metal')
  m.cylinder(g,[0,.552,0],.04,.05,c.brass)
}

export function trafficCone(m:Miniature,base:Object3D,x:number,z:number){
  const p=group(base,[x,0,z])
  m.box(p,[0,.033,0],[.354,.066,.354],c.tire,.025)
  m.cylinder(p,[0,.265,0],.14,.412,c.vermilion,[0,0,0],.033)
  m.cylinder(p,[0,.28,0],.097,.08,c.chalk,[0,0,0],.074)
}
