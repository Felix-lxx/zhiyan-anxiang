import * as THREE from 'three'
import { flightTime, jetDirection } from './waterJet'

/** The deck monitor has its own yaw bearing and elevation trunnions.
 * Its muzzle is the exact origin used by the pressure stream. */
export function createWaterMonitor() {
  const group = new THREE.Group(), swivel = new THREE.Group(), barrel = new THREE.Group()
  group.name='roof-monitor'
  const steel = new THREE.MeshStandardMaterial({color:0xa4b3b8,metalness:.8,roughness:.24})
  const rubber = new THREE.MeshStandardMaterial({color:0x242828,roughness:.61})
  const enamel = new THREE.MeshStandardMaterial({color:0xb92117,metalness:.3,roughness:.32})
  const cylinder = (parent: THREE.Group, radii: [number,number], length: number, height: number, material: THREE.Material) => {
    const piece = new THREE.Mesh(new THREE.CylinderGeometry(...radii,length,16), material)
    piece.position.y=height
    piece.castShadow=true
    parent.add(piece)
    return piece
  }
  cylinder(group,[.18,.22],.085,.04,rubber)
  cylinder(group,[.099,.126],.27,.18,enamel)
  cylinder(group,[.135,.135],.047,.27,steel)
  swivel.position.y=.39
  group.add(swivel)
  const axle=cylinder(swivel,[.104,.104],.29,0,enamel)
  axle.rotation.z=Math.PI/2
  for (const x of [-.15,.15]) {
    const cap=cylinder(swivel,[.063,.063],.016,0,steel)
    cap.rotation.z=Math.PI/2
    cap.position.x=x
    const bolt=cylinder(swivel,[.034,.034],.03,0,rubber)
    bolt.rotation.z=Math.PI/2
    bolt.position.x=x
  }
  swivel.add(barrel)
  cylinder(barrel,[.07,.091],.36,.17,enamel)
  cylinder(barrel,[.077,.078],.07,.345,steel)
  cylinder(barrel,[.055,.077],.15,.452,rubber)
  cylinder(barrel,[.061,.061],.034,.535,steel)
  cylinder(barrel,[.049,.049],.01,.553,rubber)
  const muzzle = new THREE.Object3D()
  muzzle.name='water-muzzle'
  muzzle.position.y=.56
  barrel.add(muzzle)
  barrel.rotation.x=-Math.PI/2
  const origin=new THREE.Vector3(), start=new THREE.Vector3(), direction=new THREE.Vector3()
  const inverse=new THREE.Quaternion()
  function aim(target:THREE.Vector3) {
    swivel.getWorldPosition(origin)
    group.getWorldQuaternion(inverse).invert()
    const length=.56*swivel.getWorldScale(start).y
    start.copy(origin)
    // Re-evaluate the launch angle at the end of the barrel, not its pivot.
    for(let i=0; i<4; i++) {
      jetDirection(direction,start,target,0,flightTime(start,target))
      start.copy(origin).addScaledVector(direction,length)
    }
    direction.applyQuaternion(inverse)
    swivel.rotation.y=Math.atan2(direction.x,direction.z)
    barrel.rotation.x=Math.atan2(Math.hypot(direction.x,direction.z),direction.y)
  }
  return {group,muzzle,aim}
}

/** Fittings remain inside the 2.45 x 6.2 m vehicle footprint. */
export function createFiretruckEquipment(roofHeight = 2.3) {
  const group = new THREE.Group(); group.name = 'firetruck-pump-equipment'
  const steel = new THREE.MeshStandardMaterial({color:0xb9c6c9,metalness:.85,roughness:.29})
  const black = new THREE.MeshStandardMaterial({color:0x24302f,roughness:.73})
  const brass = new THREE.MeshStandardMaterial({color:0xc2a357,metalness:.8,roughness:.3})
  const red = new THREE.MeshStandardMaterial({color:0xb52e24,metalness:.3,roughness:.38})
  const panel = new THREE.Mesh(new THREE.BoxGeometry(.035,.72,1.32),black)
  panel.position.set(1.18,.95,1.8); group.add(panel)
  for (const z of [1.4,1.8,2.2]) {
    const coupling = new THREE.Mesh(new THREE.CylinderGeometry(.075,.075,.075,16),brass)
    coupling.rotation.z = Math.PI/2; coupling.position.set(1.18,.83,z); group.add(coupling)
    const ring = new THREE.Mesh(new THREE.TorusGeometry(.082,.013,6,20),steel)
    ring.rotation.y = Math.PI/2; ring.position.set(1.21,.83,z); group.add(ring)
    const valve = new THREE.Mesh(new THREE.TorusGeometry(.05,.009,6,16),red)
    valve.rotation.y=Math.PI/2; valve.position.set(1.215,.64,z); group.add(valve)
  }
  for (const z of [1.5,2.1]) {
    const dial = new THREE.Mesh(new THREE.CylinderGeometry(.073,.073,.02,20),steel)
    dial.rotation.z = Math.PI/2; dial.position.set(1.205,1.14,z); group.add(dial)
    const face = new THREE.Mesh(new THREE.CircleGeometry(.061,20),new THREE.MeshStandardMaterial({color:0xf0ead7,roughness:.6}))
    face.rotation.y = Math.PI/2; face.position.set(1.22,1.14,z); group.add(face)
    const needle = new THREE.Mesh(new THREE.BoxGeometry(.004,.045,.006),red)
    needle.position.set(1.223,1.154,z-.012); needle.rotation.x=-.5; group.add(needle)
  }
  for (const z of [.2,.9]) {
    const roll = new THREE.Mesh(new THREE.CylinderGeometry(.22,.22,.38,20),new THREE.MeshStandardMaterial({color:0xc3ae78,roughness:.92}))
    roll.rotation.z=Math.PI/2; roll.position.set(0,roofHeight+.22,z); group.add(roll)
    for (const side of [-1,1]) {
      const rim=new THREE.Mesh(new THREE.TorusGeometry(.22,.015,6,24),black)
      rim.rotation.y=Math.PI/2; rim.position.set(side*.19,roofHeight+.22,z); group.add(rim)
    }
  }
  const pump = new THREE.Object3D(); pump.name='water-inlet'; pump.position.set(1.218,.83,1.8)
  const monitor = createWaterMonitor()
  monitor.group.position.set(0,roofHeight,-.6)
  group.add(pump,monitor.group)
  group.traverse(object=>{if(object instanceof THREE.Mesh){object.castShadow=true;object.receiveShadow=true}})
  return {group,pump,monitor,muzzle:monitor.muzzle}
}
