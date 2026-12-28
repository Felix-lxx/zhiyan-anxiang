import * as THREE from 'three'

export interface MotionBarrier { position:THREE.Vector3; normal:THREE.Vector3; width:number; radius:number }

export interface WalkingLimit { position:THREE.Vector3; radius:number }

/** A snapshot can arrive after a route change or a new ignition. Do not
 * interpolate the older segment through an active flame. Only the simulator
 * determines where actors can stand or where they will walk next. */
export function crossesFlame(points:THREE.Vector3[], limits:WalkingLimit[]) {
  for (const {position, radius} of limits) for (let i=1; i<points.length; i++) {
    const a=points[i-1]!, b=points[i]!
    const x=a.x-position.x, z=a.z-position.z
    const dx=b.x-a.x, dz=b.z-a.z, dy=b.y-a.y
    let lo=0, hi=1
    // Clip a stair segment to the height occupied by this walker.
    if (Math.abs(dy)>1e-9) {
      const bottom=(position.y-1.85-a.y)/dy, top=(position.y+.25-a.y)/dy
      lo=Math.max(0,Math.min(bottom,top))
      hi=Math.min(1,Math.max(bottom,top))
      if (hi<lo) continue
    } else if (position.y<a.y-.25 || position.y>a.y+1.85) continue
    const dot=x*dx+z*dz
    if (lo===0 && dot>=-1e-10) continue // Moving directly away, even if just engulfed.
    const t=THREE.MathUtils.clamp(-dot/Math.max(1e-12,dx*dx+dz*dz),lo,hi)
    if ((x+dx*t)**2+(z+dz*t)**2 < radius**2) return true
  }
  return false
}

/** Presentation only. Never extrapolates beyond a server-confirmed position. */
export class ActorMotion {
  private tracks = new Map<THREE.Object3D, { target: THREE.Vector3; route: THREE.Vector3[]; path: THREE.Vector3[]; cursor: number; speed: number; stamp: number; received: number }>()
  constructor(private readonly alignToPath=false) {}

  /** True when position reconciles immediately and the caller must also restore its authoritative heading. */
  accept(object: THREE.Object3D, target: THREE.Vector3, route: THREE.Vector3[], stamp: number, animate: boolean, now = performance.now(), trace: THREE.Vector3[] = [], barriers: MotionBarrier[] = [], flames: WalkingLimit[] = []): boolean {
    const incomingRoute = route
    let nearest = Infinity, segmentIndex = -1
    for (let i = 1; i < route.length; i++) {
      const a = route[i - 1]!, segment = route[i]!.clone().sub(a)
      const t = THREE.MathUtils.clamp(target.clone().sub(a).dot(segment) / Math.max(.000001, segment.lengthSq()), 0, 1)
      const distance = a.clone().addScaledVector(segment, t).distanceToSquared(target)
      if (distance < nearest) { nearest = distance; segmentIndex = i }
    }
    route = nearest < .04 ? [target.clone(), ...route.slice(segmentIndex)] : []
    const previous = this.tracks.get(object)
    if (!previous || !animate || stamp < previous.stamp || now - previous.received > 3000) {
      object.position.copy(target)
      if(!previous||stamp<previous.stamp)object.userData.walkedDistance=0
      object.userData.locomotionBlend=0
      this.tracks.set(object, { target: target.clone(), route, path: [], cursor: 0, speed: 0, stamp, received: now })
      return true
    }
    // Selection changes and unrelated snapshots must not restart interpolation.
    if (previous.target.distanceToSquared(target) < .000001) {
      const pending=[object.position,...previous.path.slice(previous.cursor)]
      const reconciled=this.crossesClosedDoor(pending,barriers) || crossesFlame(pending,flames)
      if (reconciled) {
        object.position.copy(target); previous.path=[]; previous.cursor=0
      }
      if (stamp !== previous.stamp) { previous.received = now; previous.stamp = stamp }
      previous.route = route
      return reconciled
    }
    const source = previous.path.slice(previous.cursor).concat(previous.route)
    // A reversed route can still contain the rendered position. Use its real
    // vertices when available instead of a straight line to the next snapshot.
    // Actual sampled positions include lane offsets and completed turns. A
    // future route is not proof of the path walked between two snapshots.
    const traced = trace.length > 1 && trace[trace.length - 1]!.distanceToSquared(target) < .000001
      ? this.pathOnNewRoute(object.position, target, trace) : null
    const path = traced ?? this.confirmedPath(object.position, target, source)
      ?? this.pathOnNewRoute(object.position, target, incomingRoute)
    const points = path && [object.position, ...path]
    if (!path || !points || this.crossesClosedDoor(points, barriers) || crossesFlame(points, flames)) {
      object.position.copy(target)
      this.tracks.set(object, { target: target.clone(), route, path: [], cursor: 0, speed: 0, stamp, received: now })
      return true
    }
    let distance = 0, point = object.position
    for (const next of path) { distance += point.distanceTo(next); point = next }
    const duration = THREE.MathUtils.clamp((now - previous.received) / 1000, .12, 1.2)
    this.tracks.set(object, { target: target.clone(), route, path, cursor: 0, speed: distance / duration, stamp, received: now })
    return false
  }

  private crossesClosedDoor(points:THREE.Vector3[], barriers:MotionBarrier[]) {
    for (const barrier of barriers) for (let i=1;i<points.length;i++) {
      const a=points[i-1]!, b=points[i]!
      const start=a.clone().sub(barrier.position).dot(barrier.normal)
      const end=b.clone().sub(barrier.position).dot(barrier.normal)
      if (start*end>0 || Math.abs(start-end)<1e-8) continue
      const hit=a.clone().lerp(b,start/(start-end)).sub(barrier.position)
      const lateral=hit.x*barrier.normal.z-hit.z*barrier.normal.x
      if (Math.abs(lateral)<=barrier.width/2+barrier.radius && hit.y>=-.2 && hit.y<=2.1) return true
    }
    return false
  }

  private pathOnNewRoute(start: THREE.Vector3, target: THREE.Vector3, route: THREE.Vector3[]) {
    // Reversal/replanning is safe to interpolate only when both positions lie
    // on the new polyline in forward order. Otherwise reconcile, never guess.
    for (let i = 1; i < route.length; i++) {
      const a = route[i - 1]!, segment = route[i]!.clone().sub(a)
      const t = THREE.MathUtils.clamp(start.clone().sub(a).dot(segment) / Math.max(.000001, segment.lengthSq()), 0, 1)
      if (a.clone().addScaledVector(segment, t).distanceTo(start) < .08) {
        const path = this.confirmedPath(start, target, route.slice(i))
        if (path) return path
      }
    }
    return null
  }

  private confirmedPath(start: THREE.Vector3, target: THREE.Vector3, route: THREE.Vector3[]) {
    // Only retain corners up to a target lying on the known route. Do not invent a
    // route after replanning, a rewind, or a disconnected snapshot.
    const points = [start, ...route.filter((p, i) => i === 0 || p.distanceToSquared(route[i - 1]!) > .000001)]
    for (let i = 1; i < points.length; i++) {
      const a = points[i - 1]!, b = points[i]!, segment = b.clone().sub(a)
      const t = THREE.MathUtils.clamp(target.clone().sub(a).dot(segment) / Math.max(.000001, segment.lengthSq()), 0, 1)
      if (a.clone().addScaledVector(segment, t).distanceTo(target) < .08) return [...points.slice(1, i), target.clone()]
    }
    // A new route can invalidate the old corridor. Reconcile to authority rather
    // than drawing a fictitious diagonal through a wall or closed road.
    return null
  }

  step(object: THREE.Object3D, delta: number, animate: boolean): number {
    const track = this.tracks.get(object)
    if (!track) return 0
    if (!animate) { object.position.copy(track.target); track.path = []; return 0 }
    object.userData.groundSlope=0
    let budget = track.speed * Math.max(0,delta), travelled = 0, heading:number|undefined
    while (budget > 0 && track.cursor < track.path.length) {
      const target = track.path[track.cursor]!, direction = target.clone().sub(object.position), distance = direction.length()
      const step = Math.min(distance, budget)
      if (distance > .00001) {
        object.userData.groundSlope=Math.atan2(direction.y,Math.hypot(direction.x,direction.z))
        object.position.addScaledVector(direction, step / distance)
        if (direction.x ** 2 + direction.z ** 2 > .000001) {
          heading = Math.atan2(-direction.x, -direction.z)
        }
      }
      travelled += step; budget -= step
      if (distance <= step + .00001) { object.position.copy(target); track.cursor++ } else break
    }
    // One heading update per frame. A dense sampled bend must not apply the
    // whole frame's rotation repeatedly for every vertex it consumes.
    if(heading!==undefined){
      const change=Math.atan2(Math.sin(heading-object.rotation.y),Math.cos(heading-object.rotation.y))
      object.rotation.y+=this.alignToPath?change:change*(1-Math.exp(-Math.max(0,delta)*14))
    }
    object.userData.walkedDistance=(object.userData.walkedDistance??0)+travelled
    object.userData.locomotionBlend=THREE.MathUtils.damp(object.userData.locomotionBlend??0,travelled>.00001?1:0,16,Math.max(0,delta))
    return travelled
  }

  forget(object: THREE.Object3D) { this.tracks.delete(object) }

  clear() { this.tracks.clear() }
}
