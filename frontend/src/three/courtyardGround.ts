import * as T from 'three'
import type { SiteFeature, SiteInput } from './communitySite'
import type { SceneMaterials } from './sceneMaterials'

/** Paint a material mask in map metres. Paving follows the frozen graph including
 * pedestrian access. No extra geometry changes route picking or passage width. */
export function courtyardGround(input: SiteInput, plan: SiteFeature[], materials: SceneMaterials) {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 2048
  const c = canvas.getContext('2d')!
  const units = canvas.width / 102
  c.scale(units, units)
  c.translate(1,1)
  c.fillStyle = '#00ff00'
  c.fillRect(-1,-1,102,102)
  c.lineCap = c.lineJoin = 'round'
  c.strokeStyle = c.fillStyle = 'white'
  for (const line of [...input.roads,...(input.passages??[])]) {
    if (!Number.isFinite(line.width_meters)) continue
    c.lineWidth = line.width_meters + (input.roads.includes(line) ? 2.7 : .55)
    c.beginPath()
    c.moveTo(line.start.x,line.start.y)
    c.lineTo(line.end.x,line.end.y)
    c.stroke()
  }
  for (const exit of input.objects.filter(o=>o.type==='exit')) {
    c.lineWidth=5.4
    c.beginPath()
    c.moveTo(exit.x,exit.y)
    if(Math.abs(exit.x-50)>Math.abs(exit.y-50)) c.lineTo(exit.x<50?-1:101,exit.y)
    else c.lineTo(exit.x,exit.y<50?-1:101)
    c.stroke()
  }
  for (const rect of [...input.objects,...plan]) {
    if ('kind' in rect && rect.kind==='garden') continue
    const border = 'kind' in rect && rect.kind==='parking' ? 1.6 : .85
    c.beginPath()
    c.roundRect(rect.x-rect.width/2-border,rect.y-rect.depth/2-border,
      rect.width+border*2,rect.depth+border*2,.42)
    c.fill()
  }
  // Preserve red for paving and use green for soft ground contact.
  for (const rect of [...input.objects,...plan]) {
    const garden='kind' in rect && rect.kind==='garden'
    if (!garden && !('type' in rect && rect.type==='building')) continue
    const radius=Math.max(rect.width,rect.depth)*(garden ? .64 : .83)
    const falloff=c.createRadialGradient(rect.x,rect.y,0,rect.x,rect.y,radius)
    falloff.addColorStop(0,'rgba(255,0,255,.76)')
    falloff.addColorStop(.53,'rgba(255,0,255,.48)')
    falloff.addColorStop(1,'rgba(255,0,255,0)')
    c.globalCompositeOperation='multiply'
    c.fillStyle=falloff
    c.fillRect(rect.x-radius,rect.y-radius,radius*2,radius*2)
  }
  const mask = new T.CanvasTexture(canvas)
  mask.anisotropy = 4
  const lawn = materials.surface('grass',0xffffff,1,1)
  const paving = materials.surface('paving',0xffffff,19,19)
  const surface = materials.cloneSurface(paving)
  surface.name = '社区庭院 · 石板步道与草地'
  surface.onBeforeCompile = shader => {
    shader.uniforms.siteMask = {value:mask}
    shader.uniforms.lawnColor = {value:lawn.map}
    shader.vertexShader = 'varying vec2 siteUv;\n' + shader.vertexShader
      .replace('#include <uv_vertex>','#include <uv_vertex>\nsiteUv = uv;')
    shader.fragmentShader = 'varying vec2 siteUv; uniform sampler2D siteMask, lawnColor;\n' + shader.fragmentShader
      .replace('#include <map_fragment>',`
        #include <map_fragment>
        vec3 turf = texture2D(lawnColor,siteUv*25.).rgb;
        vec3 wear = texture2D(lawnColor,siteUv*5.7).rgb;
        vec2 site = texture2D(siteMask,siteUv).rg;
        float paved = site.r;
        float edge = texture2D(siteMask,siteUv + vec2(.0017,.0012)).r;
        vec3 grass = turf * vec3(.28,.42,.21) * (.50 + wear.g * 1.88);
        vec3 path = diffuseColor.rgb * vec3(.86,.81,.72) * (.76 + .68*wear.r);
        diffuseColor.rgb = mix(grass,path,paved) * site.g * (1. - .40*abs(paved-edge));
      `)
  }
  surface.addEventListener('dispose',()=>mask.dispose())
  return surface
}

/** The stand-alone north roof covers 12 vehicles. Fit the roof to the reserved
 * rectangle and re-space individual bikes at a uniform scale for smaller maps. */
export function fitChargingShelter(model:T.Group, width:number, depth:number) {
  const alongZ = depth > width
  const run = Math.max(width,depth), across = Math.min(width,depth)
  const bikes:T.Object3D[] = []
  model.traverse(node => { if (/^(电动车|自行车)/.test(node.name)) bikes.push(node) })
  const rack = new T.Group()
  for (const bike of bikes) rack.attach(bike)
  const roof = new T.Box3().setFromObject(model)
  const size = roof.getSize(new T.Vector3()), center = roof.getCenter(new T.Vector3())
  const frame = new T.Group()
  frame.add(...model.children.slice())
  model.add(frame,rack)
  frame.scale.set(run/size.x,Math.min(1,across/3+.03),across/size.z)
  frame.position.set(-center.x,-roof.min.y,-center.z).multiply(frame.scale)
  const count = Math.min(bikes.length,Math.max(1,Math.floor(run/1.02)))
  const spacing = run/count
  // Alternate the types and leave both ends clear of support posts.
  const ordered = bikes.sort((a,b)=>a.position.x-b.position.x)
  for (let i=0; i<ordered.length; i++) {
    const bike = ordered[i]!
    if (i>=count) { rack.remove(bike); continue }
    const box = new T.Box3().setFromObject(bike,true)
    const dimensions = box.getSize(new T.Vector3())
    const origin = box.getCenter(new T.Vector3())
    const scale = Math.min(1,spacing*.93/dimensions.x,across*.74/dimensions.z,frame.scale.y*1.3)
    bike.scale.multiplyScalar(scale)
    bike.position.sub(origin.setY(box.min.y)).multiplyScalar(scale)
    bike.position.add(new T.Vector3(-run/2+spacing*(i+.5),.015,-across*.12))
  }
  if (alongZ) model.rotation.y = Math.PI/2
}
