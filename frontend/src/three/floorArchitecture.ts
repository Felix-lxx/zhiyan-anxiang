import * as THREE from 'three'
import {cutFloor,furnitureFits,type FloorRect,type Passage} from './indoorGeometry'
import {floorConnectionPolygons,type FloorPassage} from './floorConnections'
import {alignPlanarTexture} from './planarGeometry'
import type {SceneMaterials} from './sceneMaterials'

/** A restrained residential cutaway: finishes and fit-out never redefine a passage. */
export function createFloorArchitecture(zone:FloorRect,height:number,passages:Passage[],materials:SceneMaterials,level:number){
  const group=new THREE.Group();group.name='residential-floor-fitout';group.position.set(zone.x-50,height,zone.y-50)
  const plaster=materials.surface('plaster',0xe1e2d9,1,1)
  const dado=new THREE.MeshStandardMaterial({color:0x82998b,roughness:.9})
  const cap=new THREE.MeshStandardMaterial({color:0xc9d1c6,roughness:.78})
  const base=new THREE.MeshStandardMaterial({color:0x495f52,roughness:.85})
  const timber=materials.surface('wood',0xa28c69,1,1)
  const steel=new THREE.MeshStandardMaterial({color:0x43584c,roughness:.58,metalness:.3})
  const holes=passages.filter(edge=>Math.min(edge.start.height,edge.end.height)<=height+.1&&Math.max(edge.start.height,edge.end.height)+1.8>=height)
    .map(edge=>({x:(edge.start.x+edge.end.x)/2,y:(edge.start.y+edge.end.y)/2,
      width:Math.abs(edge.end.x-edge.start.x)+Math.max(.64,edge.width_meters)+.24,
      depth:Math.abs(edge.end.y-edge.start.y)+Math.max(.64,edge.width_meters)+.24}))
  function box(name:string,rect:FloorRect,h:number,bottom:number,material:THREE.Material){
    const mesh=new THREE.Mesh(new THREE.BoxGeometry(rect.width,h,rect.depth),material)
    mesh.name=name;mesh.position.set(rect.x-zone.x,bottom+h/2,rect.y-zone.y)
    mesh.userData.clearanceRect=rect;mesh.castShadow=true;mesh.receiveShadow=true;group.add(mesh);return mesh
  }
  const north=zone.y-zone.depth/2+.06,south=zone.y+zone.depth/2-.06
  const walls=[{x:zone.x,y:north,width:zone.width,depth:.12,height:1.6},
    {x:zone.x-zone.width/2+.06,y:zone.y,width:.12,depth:zone.depth,height:.95},
    {x:zone.x+zone.width/2-.06,y:zone.y,width:.12,depth:zone.depth,height:.95},
    {x:zone.x,y:south,width:zone.width,depth:.12,height:.18}]
  let plaque:FloorRect|undefined
  for(const wall of walls)for(const rect of cutFloor(wall,holes)){
    if(Math.max(rect.width,rect.depth)<.24||!furnitureFits(rect,height,passages))continue
    const lower=Math.min(.64,wall.height)
    box('cutaway-dado',rect,lower,0,dado)
    if(wall.height>lower)box('cutaway-plaster',rect,wall.height-lower,lower,plaster)
    box('cutaway-wall-cap',rect,.035,wall.height,cap)
    box('residential-skirting',rect,.075,0,base)
    if(wall.y===north&&rect.width>2&&(!plaque||rect.width>plaque.width))plaque=rect
  }
  // Seating is background fit-out, never a task, resource or safe-refuge marker.
  for(const side of [-1,1]){
    const bench={x:zone.x+side*zone.width*.3,y:north+.33,width:1.35,depth:.38}
    if(bench.width>zone.width*.25||!furnitureFits(bench,height,passages))continue
    for(let i=0;i<4;i++)box('waiting-bench-slat',{...bench,y:bench.y-bench.depth/2+(i+.5)*bench.depth/4,depth:bench.depth/4-.015},.045,.43,timber)
    for(const end of [-1,1])box('waiting-bench-leg',{x:bench.x+end*.51,y:bench.y,width:.045,depth:.29},.43,0,steel)
  }
  if(plaque&&typeof document!=='undefined'){
    const canvas=document.createElement('canvas');canvas.width=512;canvas.height=192
    const context=canvas.getContext('2d')!
    context.fillStyle='#304d3e';context.fillRect(0,0,512,192)
    context.fillStyle='#eef0e6';context.font='600 122px "Microsoft YaHei",sans-serif';context.fillText(`${level}F`,28,134)
    context.font='500 33px "Microsoft YaHei",sans-serif';context.fillText('住宅楼层',270,98)
    context.fillStyle='#b7cabc';context.fillRect(270,120,175,3)
    const texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace
    const label=new THREE.Mesh(new THREE.PlaneGeometry(1.4,.525),new THREE.MeshBasicMaterial({map:texture,toneMapped:false}))
    label.name='residential-floor-number';label.position.set(plaque.x-zone.x,1.04,plaque.y-zone.y+.067);group.add(label)
  }
  return group
}

/** The public corridor is a different tile finish, not a floating route slab. */
export function createCorridorFinish(passages:FloorPassage[],height:number,material:THREE.Material){
  const polygons=floorConnectionPolygons(passages.filter(edge=>edge.kind==='corridor'||edge.kind==='stairs'),height,[])
  if(!polygons.length)return null
  const shapes=polygons.map(p=>new THREE.Shape(p.map(v=>new THREE.Vector2(v.x,-v.y))))
  const geometry=new THREE.ShapeGeometry(shapes);geometry.rotateX(-Math.PI/2)
  const mesh=new THREE.Mesh(geometry,material);mesh.name='public-corridor-inlay';mesh.position.y=height-.008
  mesh.receiveShadow=true;alignPlanarTexture(mesh,1.6);return mesh
}
