import * as THREE from 'three'
import type { MapView, MapHit } from '../domain/mapDirector'
import type { SurveyObject } from '../domain/patrol'
import type { Residence } from './residentialLayout'

interface MapCamera {
  camera:THREE.PerspectiveCamera
  canvas:HTMLCanvasElement
  objects:SurveyObject[]
  buildings:Map<string,Residence>
  trees?:Array<Pick<Residence,'x'|'y'|'width'|'depth'> & {kind:string}>
  fallen?:Set<string>
}

/** Choose a clear sightline to the affected surface. A low-angle, distant
 * shot suits a facade. A shorter, steeper shot reveals a broken road or the
 * people waiting on it. Candidate views avoid intact buildings and canopies. */
export function frameIncident(data:MapCamera,p:MapHit,falling:boolean){
  const {camera,buildings,trees,fallen}=data
  const home=p.object_id?buildings.get(p.object_id):undefined
  const standing=home&&(!fallen?.has(p.object_id!)||falling)
  const road=p.kind==='block'||(p.kind==='burnout'&&p.break_type!=='power')
  const close=road||p.kind==='stampede'
  const level=standing?home.height*.48:home?2.55:road?.41:close?1.1:p.kind==='tree_fire'?3.75:2.7
  const target=new THREE.Vector3((home?.x??p.x)-50,level,(home?.y??p.y)-50)
  const candidates=close?[58,69,78]:[26,38,54,69,78]
  const box=new THREE.Box3(),ray=new THREE.Ray(target),point=new THREE.Vector3()
  const obstacles:THREE.Box3[]=[]
  function obstacle(x:number,y:number,w:number,d:number,h:number){
    box.min.set(x-50-w/2,0,y-50-d/2)
    box.max.set(x-50+w/2,h,y-50+d/2)
    if(!box.containsPoint(target))obstacles.push(box.clone())
  }
  for(const [id,r] of buildings)if(id!==p.object_id)
    obstacle(r.x,r.y,r.width+.32,r.depth+.32,fallen?.has(id)?3:r.height+.2)
  for(const t of trees??[])if(t.kind==='garden'&&Math.hypot(t.x-p.x,t.y-p.y)>2.5)
    obstacle(t.x,t.y,t.width*.9,t.depth*.9,6.8)
  const fov=Math.tan(camera.fov*Math.PI/360)
  const back=new THREE.Vector3(),up=new THREE.Vector3(),right=new THREE.Vector3()
  const size=new THREE.Vector3(home?.width??(close?8:12),standing?home.height:home?6:close?2:7,home?.depth??(close?6:9))
  const corner=new THREE.Vector3()
  let distance=0
  views:for(const angle of candidates)for(const horizontal of [-22,22,0,-48,48,-85,85,180]){
    const yaw=THREE.MathUtils.degToRad(horizontal),slope=THREE.MathUtils.degToRad(angle)
    back.set(Math.sin(yaw)*Math.cos(slope),Math.sin(slope),Math.cos(yaw)*Math.cos(slope))
    right.set(Math.cos(yaw),0,-Math.sin(yaw))
    up.crossVectors(back,right)
    distance=close?11:15
    for(const x of [-.5,.5])for(const y of [0,1])for(const z of [-.5,.5]){
      corner.set(x*size.x,y*size.y-level,z*size.z)
      distance=Math.max(distance,corner.dot(back)+Math.max(Math.abs(corner.dot(right))/camera.aspect,
        Math.abs(corner.dot(up)))/(fov*.89))
    }
    ray.direction.copy(back)
    if(!obstacles.some(other=>ray.intersectBox(other,point)&&point.distanceToSquared(target)<distance**2))break views
  }
  return {target,position:back.multiplyScalar(distance).add(target)}
}

/** The director and the renderer share a camera. Picker bounds use the
 * displayed building envelope, including its offset from the surveyed lot. */
export function createMapView(get:()=>MapCamera|undefined,home:()=>void,zoom:(ratio:number)=>void,focus:(p:MapHit)=>void) {
  const ray=new THREE.Raycaster(),plane=new THREE.Plane(new THREE.Vector3(0,1,0),0)
  const ndc=new THREE.Vector2(),pos=new THREE.Vector3(),box=new THREE.Box3()
  const callbacks=new Set<()=>void>()
  const notify=()=>{for(const cb of callbacks)cb()}
  const view:MapView={
    gardens:()=>get()?.trees?.filter(t=>t.kind==='garden')??[],
    home,zoom,focus,available:()=>!!get(),
    observe(cb){callbacks.add(cb);return ()=>callbacks.delete(cb)},
    project(point,height=0){
      const data=get()
      if(!data)return null
      const {camera,canvas,buildings,fallen}=data
      const building=point.object_id?buildings.get(point.object_id):undefined
      const h=building?(fallen?.has(point.object_id!)?1.8:building.height)+.25:height
      pos.set((building?.x??point.x)-50,h,(building?.y??point.y)-50).project(camera)
      if(pos.z>1||pos.z< -1)return null
      return {x:(pos.x+1)*canvas.clientWidth*.5,y:(1-pos.y)*canvas.clientHeight*.5}
    },
    pick(clientX,clientY,groundOnly,tree){
      const data=get()
      if(!data)return null
      const {canvas,camera,objects,buildings,fallen}=data,rect=canvas.getBoundingClientRect()
      if(!rect.width||!rect.height||clientX<rect.left||clientX>rect.right||clientY<rect.top||clientY>rect.bottom)return null
      ndc.set(2*(clientX-rect.left)/rect.width-1,1-2*(clientY-rect.top)/rect.height)
      ray.setFromCamera(ndc,camera)
      if(!groundOnly){
        let nearest=Infinity,hit:MapHit|undefined
        for(const o of objects){
          const building=buildings.get(o.id)
          const {x,y,width,depth}=building??o
          const w=Math.max(.85,width*.5),d=Math.max(.85,depth*.5)
          const h=fallen?.has(o.id)?1.8:building?.height??(o.type==='hydrant'?1.3:3)
          box.min.set(x-50-w,0,y-50-d)
          box.max.set(x-50+w,h,y-50+d)
          if(!ray.ray.intersectBox(box,pos))continue
          const dist=camera.position.distanceToSquared(pos)
          if(dist<nearest){
            nearest=dist
            // On a facade use the hit storey. A roof tap still opens the
            // building with its normal floor selector.
            const floor=building&&!fallen?.has(o.id)&&pos.y<h-.01?
              Math.max(1,Math.ceil(pos.y/h*(o.floors??1))):undefined
            hit={x:o.x,y:o.y,object_id:o.id,floor}
          }
        }
        if(tree)for(const t of data.trees??[]){
          if(t.kind!=='garden')continue
          const r=Math.min(t.width,t.depth)*.46
          box.min.set(t.x-50-r,.1,t.y-50-r);box.max.set(t.x-50+r,6,t.y-50+r)
          if(!ray.ray.intersectBox(box,pos))continue
          const dist=camera.position.distanceToSquared(pos)
          if(dist<nearest){nearest=dist;hit={x:t.x,y:t.y}}
        }
        if(hit)return hit
      }
      if(!ray.ray.intersectPlane(plane,pos)||Math.abs(pos.x)>50||Math.abs(pos.z)>50)return null
      return {x:pos.x+50,y:pos.z+50}
    },
  }
  return {view,notify,clear:()=>callbacks.clear()}
}
