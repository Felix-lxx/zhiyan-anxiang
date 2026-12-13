import * as THREE from 'three'

export interface SpatialPoint { x: number; y: number; height: number }
export interface Passage { id?: string; kind: string; width_meters: number; start: SpatialPoint; end: SpatialPoint }
export interface FloorRect { x: number; y: number; width: number; depth: number }

/** Use the frozen room identity; legacy worlds encode it in the final ID segment. */
export function fireRoomSelection(zone:{id:string;floor:number;room_key?:string}) {
  return {floor:zone.floor,room:zone.room_key??zone.id.slice(zone.id.lastIndexOf(':')+1)}
}

/** Partial front walls around the real doorway, never an unbroken room box. */
export function doorWallPanels(room: FloorRect, opening: {x:number;y:number;width:number;rotation:number}): FloorRect[] {
  const nx = Math.sin(opening.rotation), ny = Math.cos(opening.rotation)
  // Historical diagonal doors need their original unobstructed presentation.
  if (Math.abs(nx) > .001 && Math.abs(ny) > .001) return []
  const span = Math.abs(ny) > .5 ? room.width : room.depth
  const center = (room.x-opening.x)*ny - (room.y-opening.y)*nx
  const intervals = [[center-span/2, -opening.width/2-.08], [opening.width/2+.08, center+span/2]]
  return intervals.filter(([a,b]) => b! - a! > .08).map(([a,b]) => {
    const offset = (a!+b!)/2, length = b!-a!
    return {x:opening.x+ny*offset,y:opening.y-nx*offset,
      width:Math.abs(ny)>.5?length:.08,depth:Math.abs(ny)>.5?.08:length}
  })
}

/** Place the door perpendicular to its authoritative passage, at the room boundary. */
export function doorPortal(room: FloorRect, hall: {x:number;y:number}, width:number) {
  const dx=hall.x-room.x, dy=hall.y-room.y
  const t=Math.min(1,Math.abs(dx)>.001?room.width/(2*Math.abs(dx)):Infinity,
    Math.abs(dy)>.001?room.depth/(2*Math.abs(dy)):Infinity)
  return {x:room.x+dx*t,y:room.y+dy*t,rotation:Math.atan2(dx,dy),width:Math.max(.1,width),
    // Park the open leaf on the room side and outside the walking envelope.
    hingeX:-Math.max(.1,width)/2-.04,openAngle:Math.PI/2}
}

/** Frame an entire floor in both wide preview canvases and narrow phone viewports. */
export function indoorCameraOffset(width: number, depth: number, aspect: number): THREE.Vector3 {
  const direction = new THREE.Vector3(10, 13, 16).normalize()
  const horizontal = new THREE.Vector3(16, 0, -10).normalize()
  const vertical = new THREE.Vector3().crossVectors(direction, horizontal).normalize()
  const tangent=Math.tan(24*Math.PI/180)
  let distance=6
  // The caller looks 1.4m above the floor. Fit near corners as well as roofs;
  // an extent-only estimate used to crop the front slab in a wide viewport.
  for(const x of [-width/2,width/2])for(const y of [-1.4,1.2])for(const z of [-depth/2,depth/2]){
    const corner=new THREE.Vector3(x,y,z)
    distance=Math.max(distance,corner.dot(direction)+1.18*Math.max(Math.abs(corner.dot(horizontal))/(tangent*Math.max(.3,aspect)),Math.abs(corner.dot(vertical))/tangent))
  }
  return direction.multiplyScalar(distance)
}

/** Keep neighbouring households and their status labels together in the director view. */
export function kitchenFloorFrame(rooms: FloorRect[], aspect:number, stairRun?:number) {
  const left=Math.min(...rooms.map(r=>r.x-r.width/2)),right=Math.max(...rooms.map(r=>r.x+r.width/2))
  const rear=Math.min(...rooms.map(r=>r.y-r.depth/2)),front=Math.max(...rooms.map(r=>r.y+r.depth/2))
  const width=right-left,depth=front-rear
  // A shallow angle hides the descending treads of short return flights.
  const direction=stairRun ? new THREE.Vector3(.14,Math.max(1.08,.67+1.6/stairRun),1).normalize()
    : new THREE.Vector3(.24,.76,1).normalize()
  const compact=stairRun && width<10
  const distance=Math.max((compact?6.2:7.3)+depth*.84+width*.10,(width+.32*depth+1.4)/(Math.max(.3,aspect)*.8)+1.5)
  return {x:(left+right)/2, y:(rear+front)/2, offset:direction.multiplyScalar(distance)}
}

/** Fit all eligible ignition objects, including their visible height and footprint. */
export function fireSourceCamera(objects: Array<FloorRect & {height?:number}>, aspect: number) {
  const bounds = new THREE.Box3()
  for (const object of objects) {
    bounds.expandByPoint(new THREE.Vector3(object.x-object.width/2, 0, object.y-object.depth/2))
    bounds.expandByPoint(new THREE.Vector3(object.x+object.width/2, object.height??4, object.y+object.depth/2))
  }
  const target = bounds.getCenter(new THREE.Vector3())
  const direction = new THREE.Vector3(24,32,30).normalize()
  const right = new THREE.Vector3(direction.z,0,-direction.x).normalize()
  const up = new THREE.Vector3().crossVectors(direction,right).normalize()
  const tangent = Math.tan(24*Math.PI/180)
  let distance = 10
  if (!bounds.isEmpty()) for (const x of [bounds.min.x,bounds.max.x]) for (const y of [bounds.min.y,bounds.max.y]) for (const z of [bounds.min.z,bounds.max.z]) {
    const point = new THREE.Vector3(x,y,z).sub(target)
    distance = Math.max(distance, point.dot(direction) + 1.15*Math.max(Math.abs(point.dot(right))/(tangent*Math.max(.1,aspect)),Math.abs(point.dot(up))/tangent))
  }
  return { target, position: target.clone().addScaledVector(direction,distance) }
}

/** Slab geometry and furnishings use the same frozen passages as the walkers. */
export function stairOpenings(passages: Passage[], height: number): FloorRect[] {
  return passages.filter(edge => edge.kind === 'stairs' && Math.abs(edge.start.height - edge.end.height) > .05
    && height > Math.min(edge.start.height, edge.end.height) + .01
    && height <= Math.max(edge.start.height, edge.end.height) + .01).flatMap(edge => {
      const [low,high]=edge.start.height<edge.end.height?[edge.start,edge.end]:[edge.end,edge.start]
      const dx=high.x-low.x,dy=high.y-low.y,run=Math.hypot(dx,dy)
      if(run<.001)return []
      const ux=dx/run,uy=dy/run,width=edge.width_meters+.08
      // Match the actual flight and its 24cm end landings. Extending the hole
      // by half a stair width used to remove sound floor beyond the landing.
      return [{x:(low.x+high.x)/2-ux*.12,y:(low.y+high.y)/2-uy*.12,
        width:Math.abs(dx)+Math.abs(uy)*width,depth:Math.abs(dy)+Math.abs(ux)*width}]
    })
}

export function cutFloor(rect: FloorRect, holes: FloorRect[]): FloorRect[] {
  let parts = [rect]
  for (const hole of holes) parts = parts.flatMap(part => {
    const x0 = part.x - part.width / 2, x1 = part.x + part.width / 2
    const z0 = part.y - part.depth / 2, z1 = part.y + part.depth / 2
    const a = Math.max(x0, hole.x - hole.width / 2), b = Math.min(x1, hole.x + hole.width / 2)
    const c = Math.max(z0, hole.y - hole.depth / 2), d = Math.min(z1, hole.y + hole.depth / 2)
    if (a >= b || c >= d) return [part]
    return [[x0, a, z0, z1], [b, x1, z0, z1], [a, b, z0, c], [a, b, d, z1]]
      .filter(([l, r, t, u]) => r! - l! > .01 && u! - t! > .01)
      .map(([l, r, t, u]) => ({ x: (l! + r!) / 2, y: (t! + u!) / 2, width: r! - l!, depth: u! - t! }))
  })
  return parts
}

/** True only when a solid does not intersect any passage's walking envelope. */
export function furnitureFits(rect: FloorRect, height: number, passages: Passage[], footprintOnly=false): boolean {
  return passages.every(edge => {
    // Street and exterior walkway envelopes may overlap the footprint in plan.
    // Only indoor paths reserve space for walls and furniture inside a dwelling.
    if(edge.kind==='outdoor'||edge.kind==='assembly')return true
    if (Math.max(edge.start.height, edge.end.height) + 1.8 < height || Math.min(edge.start.height, edge.end.height) > height + 2.1) return true
    const margin = footprintOnly ? .025 : Math.max(.32, edge.width_meters / 2)
    // Sweep the person's headroom as well as their feet: on an ascending flight,
    // feet may still be below a landing whose furniture already intersects the head.
    const box = new THREE.Box3(new THREE.Vector3(rect.x - rect.width / 2 - margin, height - 1.8, rect.y - rect.depth / 2 - margin),
      new THREE.Vector3(rect.x + rect.width / 2 + margin, height + 2.1, rect.y + rect.depth / 2 + margin))
    const start = new THREE.Vector3(edge.start.x, edge.start.height + .05, edge.start.y)
    const end = new THREE.Vector3(edge.end.x, edge.end.height + .05, edge.end.y)
    if (box.containsPoint(start) || box.containsPoint(end)) return false
    const direction = end.clone().sub(start), distance = direction.length()
    if (distance < .0001) return true
    const hit = new THREE.Ray(start, direction.normalize()).intersectBox(box, new THREE.Vector3())
    return !hit || start.distanceTo(hit) > distance
  })
}

export function floorContainsHeight(height: number, floorHeight: number, below: number): boolean {
  // Include the complete downward stair flight; no disappearance halfway down.
  return height >= below - .05 && height <= floorHeight + .05
}

/** Look along the counter from inside the doorway, avoiding a foreground door frame. */
export function stoveCamera(room: FloorRect & {height:number}, fire: SpatialPoint, aspect:number) {
  const floor=room.height
  const back=room.y-room.depth/2
  const reach=Math.min(3.6,room.depth-.16)
  const target=new THREE.Vector3(fire.x,fire.height+.20,fire.y)
  const side=Math.min(.55,Math.max(0,(aspect-1)*.54))
  target.x-=side*Math.min(1,room.width*.17)
  const position=new THREE.Vector3(
    Math.max(room.x-room.width/2+.22, target.x-Math.min(room.width*.27,reach*.32)),
    floor+Math.min(2.06,1.56+reach*.14),
    back+reach,
  )
  return {target,position}
}

/** A room inspection camera fits real equipment height, including narrow canvases. */
export function kitchenCamera(room: FloorRect & {height:number}, aspect:number) {
  const target=new THREE.Vector3(room.x,room.height+1.05,room.y)
  const direction=new THREE.Vector3(8,9,13).normalize()
  const right=new THREE.Vector3(direction.z,0,-direction.x).normalize()
  const up=new THREE.Vector3().crossVectors(direction,right).normalize()
  const tangent=Math.tan(24*Math.PI/180)
  let distance=3.5
  for(const x of [-room.width/2,room.width/2])for(const y of [-1.05,1.65])for(const z of [-room.depth/2,room.depth/2]){
    const corner=new THREE.Vector3(x,y,z)
    distance=Math.max(distance,corner.dot(direction)+1.1*Math.max(Math.abs(corner.dot(right))/(tangent*Math.max(.1,aspect)),Math.abs(corner.dot(up))/tangent))
  }
  return {target,position:target.clone().addScaledVector(direction,distance)}
}
