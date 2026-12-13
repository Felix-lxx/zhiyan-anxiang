import * as THREE from 'three'
import { batchStaticParts } from './staticMeshBatch'

/** Shared by the floor cut, stair enclosure and the frozen walking graph. */
export interface KitchenStairwell {
  x: number
  width: number
  span: number
  front: number
  back: number
  landing_depth: number
  hall_y: number
}

export function stairwellPlan(core: KitchenStairwell) {
  const {x, width, front, back, hall_y} = core
  const edge = 2*hall_y-front
  const floor = {x, y:(back+edge)/2, width:core.span, depth:edge-back}
  // Keep the 12 cm lip of the upper landing, leaving both flights visible.
  const opening = {x, y:(back+front-.12)/2, width:width-.12, depth:front-.12-back}
  return {floor, opening, edge}
}

/** Local origin at the centre of the stair entrance on the selected storey. */
export function createStairEnclosure(core:KitchenStairwell, drop:number, streetDrop=0) {
  const group=new THREE.Group()
  group.name='shared-stair-enclosure'
  const {floor,edge}=stairwellPlan(core)
  const half=core.width/2, back=core.back-core.front, apron=edge-core.front
  const finish=(color:number)=>new THREE.MeshStandardMaterial({color,roughness:.87,vertexColors:true})
  const plaster=finish(0xd9d0b9), dado=finish(0x768e83), trim=finish(0x4a5147)
  const stone=finish(0xb2afa1), sky=finish(0xc1d5d4), wood=finish(0x80533a)
  sky.emissive.setHex(0x526969)
  function box(mat:THREE.Material,w:number,h:number,d:number,x:number,y:number,z:number) {
    const geometry=new THREE.BoxGeometry(w,h,d)
    const vertices=geometry.attributes.position!
    const colors=new THREE.BufferAttribute(new Float32Array(vertices.count*3),3)
    for(let i=0;i<vertices.count;i++){
      const elevation=y+vertices.getY(i)
      const shade=THREE.MathUtils.clamp(.87+elevation*.22,.27,1)
      colors.setXYZ(i,shade,shade,shade)
    }
    geometry.setAttribute('color',colors)
    const part=new THREE.Mesh(geometry,mat)
    part.position.set(x,y,z)
    group.add(part)
  }
  // The side walls continue below the cut plane, down to the lower storey.
  if(drop>0){
    for(const side of [-1,1]){
      box(dado,.08,drop,-back,side*(half-.02),-drop/2,back/2)
      box(trim,.12,.055,-back,side*(half-.04),-.04,back/2)
    }
    box(stone,core.width-.12,.14,core.landing_depth,0,-drop/2-.07,back+core.landing_depth/2)
    box(dado,core.width-.12,drop,.1,0,-drop/2,back-.04)
    box(stone,core.width-.12,.14,-back,0,-drop-.07,back/2)
    // Only the right flight starts here. Guard the drop over the returning flight.
    const span=half-.08
    for(let i=0;i<=10;i++){
      const post=i%5===0?.045:.018
      box(trim,post,.96,post,-span*i/10,.48,-.06)
    }
    box(trim,span,.04,.045,-span/2,.14,-.06)
    box(wood,span+.07,.065,.08,-span/2,.96,-.06)
    box(trim,span,.02,.055,span/2,.01,-.055)
  } else {
    if(streetDrop>.35){
      // A solid raised foundation and a street landing under the last tread.
      box(dado,floor.width-.025,streetDrop-.055,floor.depth,0,-streetDrop/2-.1,(back+apron)/2)
      box(trim,floor.width+.02,.11,floor.depth+.02,0,-streetDrop+.02,(back+apron)/2)
      box(stone,2.22,.13,.91,0,-streetDrop-.068,apron+1.84)
      box(trim,2.24,.05,.94,0,-streetDrop-.15,apron+1.84)
      for(const side of [-1,1]){
        const x=side*.95
        for(let i=0;i<5;i++){
          const h=streetDrop*(1-i/5)
          box(dado,.18,h+.08,.30,x,-streetDrop+h/2-.04,apron+.15+i*.30)
          box(stone,.205,.065,.30,x,h-streetDrop+.026,apron+.15+i*.30)
        }
      }
    }
    // At street level the route turns towards the exit. Keep its centre clear.
    // Recess the mailboxes under the rear window, away from the public path.
    const w=core.width*.69
    box(trim,w,.67,.23,0,.395,back+.14)
    for(let row=0;row<3;row++)for(let col=0;col<5;col++){
      const x=(col-2)*w/5,y=.19+row*.21
      box(dado,w/5-.016,.195,.02,x,y,back+.26)
      box(trim,w/8,.025,.012,x,y+.04,back+.277)
      box(stone,.088,.037,.013,x-.055,y-.037,back+.278)
    }
    box(wood,w+.065,.055,.35,0,.755,back+.17)
    box(stone,core.width-.1,.012,-back,0,-.004,back/2)
    for(const side of [-1,1]){
      box(trim,.062,.006,-back-.16,side*(half-.15),.005,back/2)
      box(dado,.07,.56,-back,side*(half-.068),.28,back/2)
      box(wood,.085,.035,-back,side*(half-.068),.58,back/2)
    }
    for(let z=back+.45;z<-.1;z+=.45)box(dado,core.width-.34,.003,.011,0,.003,z)
    for(let i=-2;i<=2;i++)box(dado,.011,.003,-back,i*(core.width-.3)/6,.003,back/2)
  }
  // Enclosed rear wall with a recessed frosted landing window.
  box(plaster,core.width,2.45,.12,0,1.225,back-.04)
  box(dado,core.width,.78,.025,0,.39,back+.034)
  box(trim,core.width,.045,.065,0,.79,back+.045)
  const windowWidth=core.width*.65
  const sill=.85,head=2.06
  box(sky,windowWidth,head-sill,.04,0,(sill+head)/2,back+.04)
  for(const k of [-.5,0,.5])box(trim,.045,head-sill+.03,.065,k*windowWidth,(sill+head)/2,back+.077)
  for(const y of [sill,1.68,head])box(trim,windowWidth+.055,.045,.065,0,y,back+.077)
  box(stone,windowWidth+.16,.07,.19,0,sill-.035,back+.10)
  // Close the outer ends of the common platform. Keep a low cut on the camera side.
  for(const side of [-1,1]){
    const x=side*floor.width/2
    box(dado,.11,.63,apron,x,.315,apron/2)
    box(trim,.13,.045,apron+.04,x,.65,apron/2)
    box(trim,.04,.095,apron,x-side*.068,.0475,apron/2)
    // Recessed edging and flat entry mats keep the shared walking lane clear.
    const doorX=side*(floor.width+core.width)/4
    box(trim,.96,.009,.55,doorX,.005,.49)
    box(side<0?dado:wood,.89,.006,.48,doorX,.012,.49)
    for(const k of [-1,1])box(trim,.81,.003,.012,doorX,.016,.49+k*.16)
    box(trim,.05,.006,apron-.34,x-side*.17,.003,apron/2)
    const span=(floor.width-(drop>0?0:2.1))/2
    const cx=x-side*span/2
    box(plaster,span,.32,.11,cx,.16,apron)
    box(trim,span,.045,.14,cx,.34,apron)
    box(trim,span-.15,.006,.048,cx-side*.075,.003,apron-.17)
    box(trim,span-.15,.006,.048,cx-side*.075,.003,.17)
  }
  batchStaticParts(group)
  return group
}
