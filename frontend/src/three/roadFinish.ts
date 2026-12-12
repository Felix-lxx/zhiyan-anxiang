import * as T from 'three'
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js'
import type { SiteEdge } from './communitySite'
import type { VisualRoad } from './roadVisuals'
import type { SceneMaterials } from './sceneMaterials'
import { roadJunctions } from './roadJunctions'
import { createRoadPavement } from './roadPavement'
import { roadDistance as distance } from './roadSurface'

/** Follow the exposed outline, including islands. The stone is offset away
 * from traffic. Omit stones at pedestrian crossings and open street ends. */
export function curbStones(loops:T.Vector2[][],edges:VisualRoad[],paths:SiteEdge[]) {
  const pedestrian=paths.filter(p=>!edges.some(e=>
    distance(new T.Vector2(p.start.x,p.start.y),e)<.01 && distance(new T.Vector2(p.end.x,p.end.y),e)<.01))
  const ends=new Map<string,{point:T.Vector2;width:number;count:number}>()
  for(const e of edges)for(const p of [e.start,e.end]){
    const k=p.id??p.x+','+p.y
    const end=ends.get(k)??{point:new T.Vector2(p.x,p.y),width:e.width_meters,count:0}
    end.count++
    ends.set(k,end)
  }
  const openings=[...ends.values()].filter(e=>e.count===1)
  const stones:T.Matrix4[]=[]
  const pivot=new T.Object3D()
  for(const loop of loops)for(const [i,a] of loop.entries()){
    const b=loop[(i+1)%loop.length]!,tangent=b.clone().sub(a)
    const length=tangent.length()
    if(length<.045)continue
    tangent.normalize()
    const outward=new T.Vector2(tangent.y,-tangent.x)
    const count=Math.ceil(length/.88)
    for(let j=0;j<count;j++) {
      const p=a.clone().lerp(b,(j+.5)/count).addScaledVector(outward,.105)
      if(openings.some(e=>p.distanceTo(e.point)<e.width/2+.38))continue
      if(pedestrian.some(e=>distance(p,e)<e.width_meters/2+.5))continue
      if(edges.some(e=>distance(p,e)<e.width_meters/2+.025 || (e.width_meters<2.5 && distance(p,e)<e.width_meters/2+.22)))continue
      pivot.position.set(p.x-50,.069,p.y-50)
      pivot.rotation.y=-Math.atan2(tangent.y,tangent.x)
      pivot.scale.set(length/count-.012,.137,.19)
      pivot.updateMatrix()
      stones.push(pivot.matrix.clone())
    }
  }
  return stones
}

// Clean sections of the original Blender 'cx-finished-street' UV atlas.
// Coordinates are in 1/512ths, not screen pixels. Never sample the voids.
const strips=[
  [333,315,126,24],[202,193,102,23],[205,292,98,22],[48,150,72,20],
] as const

function paint(canvas:HTMLCanvasElement,edges:VisualRoad[],loops:T.Vector2[][],atlas?:ImageBitmap) {
  const c=canvas.getContext('2d')!,ppm=canvas.width/100
  c.setTransform(ppm,0,0,ppm,0,0)
  c.fillStyle='#585753'
  c.fillRect(0,0,100,100)
  const local=(edge:VisualRoad,draw:(len:number,width:number)=>void)=>{
    const {start:a,end:b}=edge
    c.save()
    c.translate(a.x,a.y)
    c.rotate(Math.atan2(b.y-a.y,b.x-a.x))
    draw(Math.hypot(b.x-a.x,b.y-a.y),edge.width_meters)
    c.restore()
  }
  if(atlas) {
    const factor=atlas.width/512
    c.imageSmoothingQuality='high'
    const strip=document.createElement('canvas')
    const brush=strip.getContext('2d')!
    edges.forEach((edge,i)=>local(edge,(len,w)=>{
      const [x,y,width,height]=strips[i%strips.length]!
      const n=Math.max(1,Math.round(len/(w*width/height)))
      const run=len/n
      strip.width=Math.ceil(len*ppm)
      strip.height=Math.ceil(w*ppm*1.26)
      brush.scale(strip.width/len,strip.height)
      for(let j=0;j<n;j++){
        brush.save()
        brush.translate(j*run,0)
        if(j%2){brush.translate(run,0);brush.scale(-1,1)}
        brush.drawImage(atlas,x*factor,y*factor,width*factor,height*factor,0,0,run+.025,1)
        brush.restore()
      }
      // Feather both axes into a common asphalt colour at intersections.
      brush.globalCompositeOperation='destination-in'
      for(const across of [true,false]) {
        const fade=brush.createLinearGradient(0,0,across?0:len,across?1:0)
        const reach=across ? .135:Math.min(.43,4/len)
        fade.addColorStop(0,'transparent')
        fade.addColorStop(reach,'black')
        fade.addColorStop(1-reach,'black')
        fade.addColorStop(1,'transparent')
        brush.fillStyle=fade
        brush.fillRect(0,0,len,1)
      }
      c.globalAlpha=.86
      c.drawImage(strip,0,-w*.63,len,w*1.26)
    }))
  }
  // Recessed gutters follow the same continuous curves as the kerbstones.
  c.lineJoin='round'
  for(const loop of loops){
    c.beginPath()
    for(const p of loop)c.lineTo(p.x,p.y)
    c.closePath()
    c.strokeStyle='#241d1866';c.lineWidth=.53;c.stroke()
    c.strokeStyle='#28251fe5';c.lineWidth=.20;c.stroke()
  }
  for(const [i,e] of edges.entries())local(e,(length,width)=>{
    if(width<2.5)return
    const inset=Math.min(length/2,Math.max(2.75,width*.93))
    const run=length-inset*2
    if(run<2)return
    // Quiet residential markings, interrupted before every junction.
    c.fillStyle='#e4dcc290'
    if(width>=3.5){
      for(let x=inset+.35;x<length-inset-.9;x+=3.25)c.fillRect(x,-.055,1.06,.11)
    }
    if(run>6){
      const x=inset+run*.68,y=width*(i%2?-.25:.25)
      c.beginPath();c.arc(x,y,.345,0,Math.PI*2)
      c.fillStyle='#343332';c.fill()
      c.strokeStyle='#8a8576';c.lineWidth=.035;c.stroke()
      c.beginPath();c.arc(x,y,.256,0,Math.PI*2);c.stroke()
      c.fillStyle='#191918'
      for(let k=-2;k<=2;k++)c.fillRect(x-.175,y+k*.071-.014,.35,.028)
    }
    if((e.start.is_exit || e.end.is_exit) && run>4){
      const x=e.start.is_exit?inset+.8:length-inset-.8
      const count=Math.floor((width-.48)/.4)
      for(let j=0;j<count;j++){
        c.fillStyle=j%2?'#302d26':'#e5b35b'
        c.fillRect(x-.18,(j-count/2)*.4,.36,.385)
      }
    }
  })
}

export function finishedRoads(edges:VisualRoad[],paths:SiteEdge[],materials:SceneMaterials,changed:()=>void) {
  const roads=edges.filter(e=>[e.start.x,e.start.y,e.end.x,e.end.y,e.width_meters].every(Number.isFinite)
    &&e.width_meters>0&&Math.hypot(e.end.x-e.start.x,e.end.y-e.start.y)>.001)
  const surface=materials.cloneSurface(materials.surface('asphalt',0xffffff,1,1))
  let contours:T.Vector2[][]=[]
  const deck=createRoadPavement(roads,roadJunctions(roads).patches,surface,loops=>{contours=loops})
  if(!roads.length)return deck
  const stones=curbStones(contours,roads,paths)
  const kerb=new T.InstancedMesh(new RoundedBoxGeometry(1,1,1,1,.045),materials.surface('stone',0xb4ab98),stones.length)
  kerb.name='路缘石'
  kerb.castShadow=kerb.receiveShadow=true
  stones.forEach((matrix,i)=>{
    kerb.setMatrixAt(i,matrix)
    kerb.setColorAt(i,new T.Color().setScalar(.68+(i*7%11)*.032))
  })
  deck.add(kerb)
  const canvas=document.createElement('canvas')
  canvas.width=canvas.height=matchMedia('(pointer:coarse)').matches?2048:3072
  paint(canvas,roads,contours)
  const finish=new T.CanvasTexture(canvas)
  finish.colorSpace=T.SRGBColorSpace
  finish.flipY=false
  finish.anisotropy=8
  surface.polygonOffset=true
  surface.polygonOffsetFactor=-1
  surface.polygonOffsetUnits=-1
  surface.onBeforeCompile=shader=>{
    shader.uniforms.streetColour={value:finish}
    shader.fragmentShader='uniform sampler2D streetColour;\n'+shader.fragmentShader.replace('#include <map_fragment>',`
      vec3 grit=texture2D(map,vMapUv).rgb;
      vec3 asphalt=texture2D(streetColour,vMapUv*.03+.5).rgb;
      diffuseColor.rgb *= asphalt * (.76 + min(vec3(.55),grit*2.1));
    `)
  }

  const base=import.meta.env.BASE_URL+'assets/blender/originals/'
  const abort=new AbortController()
  surface.addEventListener('dispose',()=>{abort.abort();finish.dispose()})
  async function loadAsphalt() {
    const {signal}=abort
    const files=await (await fetch(base+'court.json',{signal})).json()
    if(!files['cx-finished-street'])return
    const source=await fetch(base+files['cx-finished-street'],{signal})
    if(!source.ok)return
    const atlas=await createImageBitmap(await source.blob(),{resizeWidth:4096,resizeHeight:4096,resizeQuality:'high'})
    try {
      if(signal.aborted)return
      paint(canvas,roads,contours,atlas)
      finish.needsUpdate=true
      changed()
    } finally {atlas.close()}
  }
  void loadAsphalt().catch(()=>{ /* Keep the local asphalt and markings. */ })
  return deck
}
