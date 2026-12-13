import * as THREE from 'three'
import type { IndoorZone, KitchenEquipmentLayout } from '../domain/indoor'
import { furnitureFits, type Passage } from './indoorGeometry'
import { windowOpening } from './interiorArchitecture'

type Placement = {
  name: string
  position: [number, number, number]
  scale: [number, number, number]
  yaw?: number
  closeOnly?: boolean
}

/** Coordinates are local to the room. Only the server decides where the fire and valve are. */
export function planKitchen(room: IndoorZone, layout: KitchenEquipmentLayout | undefined, paths: Passage[], cool=false) {
  const half = room.width / 2, rear = -room.depth / 2
  const counter = layout?.counter ?? {x:room.x,y:room.y-room.depth*.38,width:room.width*.82,depth:room.depth*.2}
  const fire = layout?.stove.ignition_position
  const x = fire ? fire.x-room.x : counter.width*.375
  const z = fire ? fire.y-room.y : counter.y-room.y
  const sx = Math.min(.94, (half+x-.06)/1.07, (half-x-.06)/.30)
  const sy = (fire ? fire.height-room.height : .92)/.979
  const sz = Math.min(.96, counter.depth/.76)
  const baseX = x-1.68*sx, baseZ = z-.322*sz
  const placements: Placement[] = []
  const fits = (left:number, right:number, back:number, front:number) =>
    left >= -half+.045 && right <= half-.045 && back >= rear && front <= -rear-.045 &&
    furnitureFits({x:room.x+(left+right)/2,y:room.y+(back+front)/2,width:right-left,depth:front-back},room.height,paths)

  // The original wok centre is (1.68, .979, .322) within the stove wall.
  const left = x-1.06*sx
  if (sx <= 0 || sz <= 0 || sy <= 0 || !fits(left,x+.29*sx,baseZ,baseZ+.70*sz)) return placements
  placements.push({name:'burner',position:[baseX,0,baseZ],scale:[sx,sy,sz]})
  placements.push({name:'hood',position:[baseX,.33,baseZ],scale:[sx,.75,sz]})
  const {center, width, bottom, height} = windowOpening(room.width,cool)
  const fridgeOnRight = cool && fits(x+.30*sx+.06,x+.30*sx+.68,baseZ,baseZ+.64*sz)
  if (fridgeOnRight) {
    placements.push({name:'fridge',position:[x+.30*sx+.70,0,baseZ],scale:[.92,.96,sz]})
  } else if (fits(x+.21*sx, x+1.02*sx, baseZ, baseZ+.63*sz)) {
    placements.push({name:'kettle',position:[baseX,0,baseZ],scale:[sx,Math.min(sy,.925),sz]})
  }
  if (!cool && baseX+.06*sx > center+width/2+.03) {
    placements.push({name:'upper',position:[baseX,0,baseZ],scale:[sx,sy,sz]})
  } else if (room.width<3.6) {
    // Mount the original upper cabinet beside the window, clear of the hood.
    const cupboard=Math.min(.84,(half+center-width/2-.13)/.98)
    if(cupboard>.36 && fits(-half+.065,-half+.065+.98*cupboard,baseZ,baseZ+.38*sz))
      placements.push({name:'upper',position:[-half+.065-.06*cupboard,0,baseZ],scale:[cupboard,sy,sz]})
  }

  // A straight run replaces the original L-shaped counter. Reserve the aisle
  // before placing any independent furniture, even on customised floor plans.
  const available = left+half-.085
  const sinkScale = Math.min(.93, available/1.70)
  const sinkLeft = left-1.68*sinkScale
  let edge = left
  if (sinkScale >= .54 && fits(sinkLeft-.01*sinkScale,left,baseZ,baseZ+.65*sz)) {
    placements.push({name:'sink',position:[sinkLeft,0,baseZ],scale:[sinkScale,sy,sz]})
    edge = sinkLeft-.01*sinkScale
  }
  const fridgeRight = Math.min(edge-.03,center-width/2-.04)
  if (!fridgeOnRight && fits(fridgeRight-.62,fridgeRight,baseZ,baseZ+.64*sz)) {
    placements.push({name:'fridge',position:[fridgeRight+.027,0,baseZ],scale:[.92,.96,sz]})
    edge = fridgeRight-.62
  }
  if (fits(-half+.06,-half+1.28,rear+.05,rear+.64) && !cool && edge > -half+1.32 && -half+1.28 < center-width/2) {
    placements.push({name:'dresser',position:[-half+3.09,.009,rear+.08],scale:[.76,.94,.74],closeOnly:!cool})
  }
  const start = Math.max(baseZ+.72*sz,rear+.69)+.1
  const size = Math.min(.94,(-rear-start-.18)/2.13,(half-.84)/1.32)
  const cabinetStart=edge > -half+.83 && center-width/2 > -half+.82 ? rear+.11 : start
  if (cool && fits(-half+.06,-half+.72,cabinetStart,cabinetStart+1.39)) {
    // In the west household the glazed cupboard and pothos face into the room.
    placements.push({name:'dresser',position:[-half+.085,.01,cabinetStart-2.08],scale:[.86,.96,.82],yaw:Math.PI/2})
  }
  if (!cool && size >= .68 && fits(-half+.07,-half+.07+1.32*size,start,start+2.13*size)) {
    placements.push({name:'dining',position:[-half+.07+1.52*size,0,start-1.11*size],scale:[size,.94,size]})
  }
  if (cool && x-.65*sx > center+width/2+.84 && fits(x-.66*sx-.79,x-.66*sx,rear+.05,rear+.10)) {
    placements.push({name:'prints',position:[x-.66*sx+.67,0,rear+.06],scale:[.82,.94,.9]})
  } else if (room.width<3.6 && room.depth>=1.95 && fits(cool?-half+.055:half-.11,cool?-half+.11:half-.055,-.23,.71)) {
    placements.push({name:'prints',position:cool?[-half+.075,0,-1.08]:[half-.075,0,1.55],scale:[1,1,1],yaw:cool?Math.PI/2:-Math.PI/2})
  } else if (!cool && room.depth > 1.95 && fits(-half+.05,-half+.1,-.47,.47)) {
    placements.push({name:'prints',position:[-half+.065,0,-1.32],scale:[1,1,1],yaw:Math.PI/2,closeOnly:true})
  }
  if (furnitureFits({x:room.x,y:room.y+rear,width:room.width,depth:.08},room.height,paths)) {
    const wx = width/1.37, wy = height/1.41
    placements.push({name:'window',position:[center-.515*wx,bottom-1.25*wy,rear],scale:[wx,wy,.72]})
  }
  return placements
}

export function arrangeKitchen(model:THREE.Group, plan:Placement[], cool=false) {
  const details: THREE.Object3D[] = []
  const retained = new Set<THREE.Object3D>()
  const finishes = new Map<string,THREE.MeshStandardMaterial>()
  for (const item of plan) {
    const part = model.getObjectByName(item.name)
    if (!part) continue
    retained.add(part)
    part.position.set(...item.position)
    part.scale.set(...item.scale)
    part.rotation.y = item.yaw ?? 0
    if (item.closeOnly) details.push(part)
    // Ambient shadowing and contact strips are cheaper than rendering every utensil twice.
    part.traverse(node => {
      node.castShadow = false
      if (!(node instanceof THREE.Mesh) || node.material.name!=='cabinet') return
      const tint = item.name==='fridge' ? (cool?0xffdb99:0xbad6c6)
        : item.name==='upper' ? (cool?0xb3c3ac:0xe2c7a0) : cool ? 0x48877a : 0x975530
      const key=String(tint)
      if (!finishes.has(key)) {
        const material = node.material.clone()
        material.color.setHex(tint)
        finishes.set(key,material)
      }
      node.material=finishes.get(key)
    })
  }
  for (const child of [...model.children]) if (!retained.has(child)) model.remove(child)
  return details
}
