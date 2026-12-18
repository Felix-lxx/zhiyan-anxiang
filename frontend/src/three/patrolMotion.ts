import type * as THREE from 'three'
import type { SurveyVehicle } from '../domain/patrol'

type Project=(x:number,y:number)=>THREE.Vector3
type Track={
  car:SurveyVehicle; project:Project; to:number; from:number; stamp:number; duration:number; cursor:number
}

/** Interpolate only confirmed logical time along the server's recorded polyline.
 * A new snapshot already contains all turns, stops and road closure pivots.
 */
export class PatrolMotion {
  private tracks=new WeakMap<THREE.Group,Track>()
  accept(actor:THREE.Group,car:SurveyVehicle,at:number,running:boolean,project:Project,now=performance.now()){
    const prev=this.tracks.get(actor)
    if(prev && at===prev.to && running && prev.car.route_revision===car.route_revision &&
      prev.car.sensor_xy_m.every((v,i)=>v===car.sensor_xy_m[i]) && prev.car.heading_deg===car.heading_deg)return
    const fresh=prev && running && at>prev.to && at-prev.cursor<=8 && now-prev.stamp<3000 &&
      car.route.length && car.route[0]!.at<=prev.cursor
    const from=fresh?prev.cursor:at
    this.tracks.set(actor,{car,project,to:at,from,stamp:now,cursor:from,
      duration:fresh?Math.max(50,Math.min(1100,now-prev.stamp)):0})
    this.step(actor,running,now)
  }
  step(actor:THREE.Group,running:boolean,now=performance.now()){
    const track=this.tracks.get(actor)
    if(!track)return 0
    const {car,project,to,from,stamp,duration}=track
    const progress=running&&duration?Math.max(0,Math.min(1,(now-stamp)/duration)):1
    const t=track.cursor=from+(to-from)*progress
    const {route}=car
    let [x,y]=car.sensor_xy_m,heading=car.heading_deg*Math.PI/180
    if(t<to && route.length){
      let lo=0,hi=route.length
      while(lo+1<hi){
        const mid=(lo+hi)>>>1
        if(route[mid]!.at<=t)lo=mid
        else hi=mid
      }
      const a=route[lo]!,b=route[lo+1]??a
      const f=b.at>a.at?Math.max(0,Math.min(1,(t-a.at)/(b.at-a.at))):0
      const dx=b.xy[0]-a.xy[0],dy=b.xy[1]-a.xy[1]
      x=a.xy[0]+dx*f;y=a.xy[1]+dy*f
      if(dx||dy)heading=Math.atan2(dy,dx)
    }
    if(progress>=1)track.duration=0
    const target=project(x,y),distance=actor.position.distanceTo(target)
    if(!duration)actor.userData.walkedDistance=0
    else actor.userData.walkedDistance=(actor.userData.walkedDistance??0)+distance
    actor.position.copy(target)
    actor.rotation.y=-Math.PI/2-heading
    return distance
  }
  forget(actor:THREE.Group){this.tracks.delete(actor)}
}
