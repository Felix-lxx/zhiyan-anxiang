import * as THREE from 'three'
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js'
import type { VehicleWheel } from './vehicleModel'

/** Local fallback uses the same axes, wheel poses and rear-door contract as glTF. */
export function createFallbackVehicle(firetruck: boolean) {
  const body = new THREE.Group()
  body.name = 'fallback-emergency-vehicle'
  const length = firetruck ? 6.2 : 5.2, half = length / 2, roofHeight = 2.35
  const paint = new THREE.MeshStandardMaterial({color: firetruck ? 0xb74131 : 0xe8ece3, roughness: .52})
  const steel = new THREE.MeshStandardMaterial({color: 0x8eaaa9, roughness: .42, metalness: .55})
  const dark = new THREE.MeshStandardMaterial({color: 0x243632, roughness: .84})
  const glass = new THREE.MeshStandardMaterial({color: 0x294d58, roughness: .2, metalness: .22})
  const stripe = new THREE.MeshStandardMaterial({color: firetruck ? 0xe9dfb8 : 0x3b8e88, roughness: .6})
  const light = new THREE.MeshStandardMaterial({color: 0xf3e8cd, emissive: 0xd8c99c, emissiveIntensity: .2})
  function box(name: string, w: number, h: number, d: number, x: number, y: number, z: number,
    material: THREE.Material, parent: THREE.Object3D = body) {
    const mesh = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 1, Math.min(.025, w / 4, h / 4, d / 4)), material)
    mesh.name = name; mesh.position.set(x, y, z); mesh.castShadow = true; mesh.receiveShadow = true
    parent.add(mesh); return mesh
  }
  box('vehicle-chassis', 1.9, .2, length - .1, 0, .61, 0, dark)
  box('vehicle-cab', 2.1, 1.35, 1.6, 0, 1.675, -half + .8, paint)
  box('front-windscreen', 1.85, .68, .025, 0, 1.96, -half + .013, glass)
  for (const side of [-1, 1]) {
    box('cab-side-window', .025, .63, 1.05, side * 1.05, 1.96, -half + .86, glass)
    box('cab-handle', .025, .035, .18, side * 1.065, 1.48, -half + 1.32, steel)
    box('headlight', .32, .16, .025, side * .73, .99, -half + .013, light)
  }
  box('front-grille', .75, .24, .025, 0, .98, -half + .013, dark)
  for (const end of [-1, 1]) box('vehicle-bumper', 2.16, .16, .1, 0, .71, end * (half - .05), steel)
  const rearLength = length - 1.65, rearCentre = .825
  if (firetruck) {
    box('equipment-body', 2.1, 1.34, rearLength, 0, 1.67, rearCentre, paint)
    for (const side of [-1, 1]) {
      for (const offset of [-.8, .65]) {
        box('equipment-shutter', .025, .85, 1.1, side * 1.05, 1.61, rearCentre + offset, steel)
        for (let i = 0; i < 6; i++) box('shutter-joint', .027, .008, 1.04, side * 1.052, 1.28 + i * .13, rearCentre + offset, dark)
      }
    }
  } else {
    // Hollow compartment: an opening rear leaf must never reveal another solid box.
    box('ambulance-floor', 1.72, .08, rearLength, 0, .7, rearCentre, dark)
    box('ambulance-roof', 2.1, .08, rearLength, 0, roofHeight - .04, rearCentre, paint)
    for (const side of [-1, 1]) {
      box('ambulance-side', .09, 1.31, rearLength, side * 1.005, 1.655, rearCentre, paint)
      // Lower sills leave the rear wheel's swept disc unobstructed.
      for (const [start,end] of [[-half+1.65,length*.3-.5],[length*.3+.5,half]]) {
        if(end>start)box('ambulance-lower-sill',.09,.26,end-start,side*1.005,.87,(start+end)/2,paint)
      }
      const hinge = new THREE.Group()
      hinge.name = side < 0 ? 'door-left' : 'door-right'
      hinge.position.set(side * .96, 0, half - .06); body.add(hinge)
      box('ambulance-door-leaf', .96, 1.51, .05, -side * .48, 1.555, 0, paint, hinge)
      box('rear-window', .68, .5, .012, -side * .48, 1.94, .03, glass, hinge)
      box('rear-door-handle', .035, .16, .018, -side * .85, 1.3, .04, steel, hinge)
      box('rear-door-stripe', .92, .12, .012, -side * .48, 1.16, .03, stripe, hinge)
      if(side<0)box('rear-door-centre-seal',.018,1.49,.012,.958,1.555,.034,dark,hinge)
    }
  }
  for (const side of [-1, 1]) box('side-reflective-band', .025, .11, length - .3, side * 1.06, 1.15, 0, stripe)
  const wheels: VehicleWheel[] = []
  for (const side of [-1, 1]) for (const axle of [-1, 1]) {
    const wheel = new THREE.Mesh(new THREE.CylinderGeometry(.43, .43, .26, 20), dark)
    wheel.name = axle < 0 ? 'wheel-front' : 'wheel-back'
    wheel.rotation.z = Math.PI / 2; wheel.position.set(side * (firetruck ? 1.09 : 1.01), .43, axle * length * .3)
    wheel.castShadow = true; body.add(wheel)
    const hub = new THREE.Mesh(new THREE.CylinderGeometry(.22, .22, .018, 16), steel)
    hub.position.y = -side * .12; wheel.add(hub)
    wheels.push({object: wheel, radius: .43, rest: wheel.quaternion.clone(), front: axle < 0, rollSign: -1})
  }
  return {body, wheels, roofHeight, length}
}
