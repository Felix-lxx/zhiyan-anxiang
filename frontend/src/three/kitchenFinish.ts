import * as THREE from 'three'
import { windowOpening } from './interiorArchitecture'

/** Draw once after fitting the cabinets. The floor stays a single opaque draw
 * and no lights or shadow maps have to be added for adjoining households.
 */
export function kitchenFinish(width:number,depth:number,cool:boolean,fixtures:THREE.Group) {
  const canvas=document.createElement('canvas')
  const unit=Math.min(96,512/Math.max(width,depth))
  canvas.width=Math.ceil(width*unit)
  canvas.height=Math.ceil(depth*unit)
  const g=canvas.getContext('2d')!
  const w=canvas.width,h=canvas.height
  const step=unit*(cool?.34:.42)
  g.fillStyle=cool?'#47524f':'#76553a'
  g.fillRect(0,0,w,h)
  for(let x=0,i=0;x<w;x+=step,i++)for(let y=0,j=0;y<h;y+=step,j++){
    const light=Math.sin(i*413+j*73)*2.3
    g.fillStyle=cool ? `hsl(152 9% ${(i+j)%2?43+light:48+light}%)` : `hsl(28 31% ${52+light}%)`
    g.fillRect(x+.46,y+.46,step-.92,step-.92)
    g.fillStyle='rgba(255,252,238,.24)'
    g.fillRect(x+1,y+1,step-2,.8)
  }
  const shadow=(x:number,y:number,dx:number,dy:number,blur:number,alpha:number)=>{
    g.fillStyle=`rgba(27,19,11,${alpha})`
    g.shadowColor=g.fillStyle
    g.shadowBlur=unit*blur
    g.shadowOffsetX=unit*.025
    g.shadowOffsetY=unit*.056
    g.fillRect(x,y,dx,dy)
    g.shadowColor='transparent'
  }
  const bounds=new THREE.Box3()
  for(const part of fixtures.children){
    if (!['dresser','fridge','burner','kettle','sink','dining'].includes(part.name)) continue
    bounds.setFromObject(part)
    const x=w/2+bounds.min.x*unit,z=h/2+bounds.min.z*unit
    const dx=(bounds.max.x-bounds.min.x)*unit,dz=(bounds.max.z-bounds.min.z)*unit
    if (part.name==='dining'){
      shadow(x+.08*dx,z+.19*dz,.68*dx,.64*dz,.26,.27)
      for(const chair of part.children){
        // The exported dining set is batched. Contact points come from the
        // lowest vertices of all legs, in the room's local coordinates.
        chair.traverse(node=>{
          if (!(node instanceof THREE.Mesh))return
          const pos=node.geometry.getAttribute('position'),p=new THREE.Vector3()
          const cells=new Set<string>()
          for(let i=0;i<pos.count;i++){
            p.fromBufferAttribute(pos,i).applyMatrix4(node.matrixWorld)
            if(p.y>.028)continue
            const key=Math.round(p.x*10)+','+Math.round(p.z*10)
            if(cells.has(key))continue
            cells.add(key)
            shadow(w/2+(p.x-.035)*unit,h/2+(p.z-.035)*unit,.07*unit,.07*unit,.08,.5)
          }
        })
      }
    } else {
      shadow(x+3,z,dx-6,dz*.87,.22,.62)
      shadow(x+4,z,dx-8,dz*.78,.055,.72)
    }
  }
  // A low woven runner lies flush with the tiles in the west kitchen.
  const sink=fixtures.getObjectByName('sink')
  if(cool && sink && depth>2.1){
    const length=sink.scale.x*unit*1.52
    const start=w/2+sink.position.x*unit
    const top=h/2+(sink.position.z+.78)*unit
    g.fillStyle='#774939';g.fillRect(start,top,length,.46*unit)
    for(let i=0;i<length;i+=3) {
      g.fillStyle=i%9===0?'#bc8860':'#995933'
      g.fillRect(start+i,top,1,.46*unit)
    }
    g.strokeStyle='#dca777';g.lineWidth=1.5;g.strokeRect(start+4,top+4,length-8,.46*unit-8)
  }
  for(const [x0,y0,x1,y1] of [[0,0,.36*unit,0],[w,0,w-.36*unit,0],[0,0,0,.55*unit],[0,h,0,h-.22*unit]] as const){
    const fade=g.createLinearGradient(x0,y0,x1,y1)
    fade.addColorStop(0,'rgba(30,18,6,.52)');fade.addColorStop(.45,'rgba(30,18,6,.12)');fade.addColorStop(1,'#0000')
    g.fillStyle=fade;g.fillRect(0,0,w,h)
  }
  const window=windowOpening(width,cool)
  // A diffuse window reflection breaks up otherwise even lighting across the floor.
  g.save()
  g.translate(w/2+(window.center-window.width/2)*unit,.72*unit)
  g.transform(1,.08,.38,.85,0,0)
  g.filter='blur(5px)'
  g.fillStyle=cool?'rgba(212,240,245,.19)':'rgba(252,220,168,.21)'
  const pane=window.width*unit/3
  for(let i=0;i<3;i++)for(let j=0;j<2;j++)g.fillRect(i*pane,j*pane*1.5,pane-5,pane*1.5-5)
  g.restore()
  const pixels=g.getImageData(0,0,w,h)
  let seed=cool?1993:1994
  for(let i=0;i<pixels.data.length;i+=4) {
    seed=(Math.imul(seed,1664525)+1013904223)>>>0
    const grain=(seed>>>28)-7
    for(let c=0;c<3;c++)pixels.data[i+c]=pixels.data[i+c]!+grain
  }
  g.putImageData(pixels,0,0)
  const map=new THREE.CanvasTexture(canvas)
  map.colorSpace=THREE.SRGBColorSpace
  map.anisotropy=4
  return new THREE.MeshStandardMaterial({map,roughness:.84})
}

/** One mesh for the tile field, stepped around the existing window opening. */
export function backsplash(width:number, depth:number, cool:boolean) {
  const opening=windowOpening(width,cool)
  const edge=opening.center+opening.width/2+.03
  const shape=new THREE.Shape()
  const side=width/2-.04
  shape.moveTo(-side,.08)
  shape.lineTo(side,.08)
  shape.lineTo(side,1.61)
  shape.lineTo(edge,1.61)
  shape.lineTo(edge,1.11)
  shape.lineTo(-side,1.11)
  shape.closePath()
  const canvas=document.createElement('canvas')
  canvas.width=canvas.height=256
  const g=canvas.getContext('2d')!
  g.fillStyle=cool?'#68807a':'#96836a'
  g.fillRect(0,0,256,256)
  for(let i=0;i<4;i++)for(let j=0;j<4;j++){
    const x=64*i,y=64*j, value=76+Math.cos(i*13+j*57)*3
    const color=g.createLinearGradient(x,y,x+15,y+60)
    const tile=(light:number)=> cool ? `hsl(161 17% ${light-8}%)` : `hsl(33 32% ${light}%)`
    color.addColorStop(0,tile(value+9))
    color.addColorStop(.11,tile(value))
    color.addColorStop(.92,tile(value-2))
    color.addColorStop(1,tile(value-9))
    g.fillStyle=color
    g.fillRect(x+1,y+1,62,62)
  }
  const map=new THREE.CanvasTexture(canvas)
  map.colorSpace=THREE.SRGBColorSpace
  map.anisotropy=4
  map.wrapS=map.wrapT=THREE.RepeatWrapping
  map.repeat.setScalar(cool?1.35:1.18)
  const mesh=new THREE.Mesh(new THREE.ShapeGeometry(shape),new THREE.MeshStandardMaterial({map,roughness:.51}))
  mesh.position.z=-depth/2+.052
  return mesh
}
