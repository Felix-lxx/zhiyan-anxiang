import * as THREE from 'three'

export interface ResponseLenses {
  left: THREE.MeshStandardMaterial[]
  right: THREE.MeshStandardMaterial[]
}

// A named Blender part can become the parent of a quantized gltfpack mesh.
export function collectResponseLenses(model: THREE.Object3D): ResponseLenses {
  const left = new Set<THREE.MeshStandardMaterial>(), right = new Set<THREE.MeshStandardMaterial>()
  model.traverse(obj => {
    if (!(obj instanceof THREE.Mesh)) return
    for (const material of Array.isArray(obj.material) ? obj.material : [obj.material]) {
      if (!(material instanceof THREE.MeshStandardMaterial)) continue
      const name = [material.name, obj.name, obj.parent?.name].find(value => /^[左右]警灯/.test(value ?? ''))
      if (!name) continue
      const bank = name.startsWith('左') ? left : right
      material.emissive.setRGB(.013,.184,.95)
      bank.add(material)
    }
  })
  return {left:[...left], right:[...right]}
}

export function setResponseLighting(
  fallback: {visible:boolean} | undefined, lenses: ResponseLenses | null,
  vehicle: {state:string; service?:unknown}, running:boolean, effects:boolean, time:number,
) {
  const active = running && (['moving','yielding','blocked'].includes(vehicle.state) || Boolean(vehicle.service))
  if (fallback) fallback.visible = active && !lenses
  if (!lenses) return
  const phase = (time % .7) / .7
  const pulse = (offset:number) => {
    if (!active) return .12
    if (!effects) return .9
    const t = (phase+offset) % 1
    return .16 + (t<.39 ? 2.5 * Math.cos(t*Math.PI*4.6)**2 : 0)
  }
  for (const m of lenses.left) m.emissiveIntensity=pulse(0)
  for (const m of lenses.right) m.emissiveIntensity=pulse(.5)
}
