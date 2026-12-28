import * as THREE from 'three'

type Box = { x: number; y: number; w: number; h: number }
const overlaps = (a: Box, b: Box) =>
  Math.abs(a.x - b.x) * 2 < a.w + b.w + 8 && Math.abs(a.y - b.y) * 2 < a.h + b.h + 6

/** Lay out signs in CSS pixels. Move only the sprite pivot so the anchor,
 * camera and building geometry remain unchanged during orbit and replay. */
export function placeSceneLabels(
  camera: THREE.PerspectiveCamera, size: THREE.Vector2, signs: THREE.Sprite[],
  flames: THREE.Vector3[], compact: boolean
) {
  camera.updateMatrixWorld()
  const width = size.x, height = size.y
  const occupied: Box[] = []
  const point = new THREE.Vector3()
  function project(p: THREE.Vector3) {
    point.copy(p).project(camera)
    if (point.z < -1 || point.z > 1 || !Number.isFinite(point.z)) return false
    point.set((point.x + 1) * width / 2, (1 - point.y) * height / 2, point.z)
    return true
  }
  for (const flame of flames) if (project(flame)) {
    const h = compact ? 34 : 48
    occupied.push({ x: point.x, y: point.y - h * .38, w: h * 1.15, h })
  }
  // Entrances and the fire source take precedence over building numbers.
  signs.sort((a,b) => (b.userData.labelPriority ?? 0) - (a.userData.labelPriority ?? 0))
  for (const sign of signs) {
    sign.visible = false
    const depth = -point.copy(sign.position).applyMatrix4(camera.matrixWorldInverse).z
    if (depth <= camera.near || !project(sign.position)) continue
    const units = 2 * depth / (camera.projectionMatrix.elements[5]! * Math.max(1,height))
    const h = compact ? 22 : 26
    const w = Math.ceil((compact ? 24 : h) * sign.userData.aspect)
    const x = THREE.MathUtils.clamp(Math.round(point.x), 4 + w/2, width - w/2 - 4)
    if (Math.abs(x - point.x) > w / 3 || width < w + 8) continue
    const row = h + 4
    for (const dy of [0, -row, -row * 2, row]) {
      const y = Math.round(point.y + dy)
      const slot = {x, y, w, h}
      if (y < h/2 + 4 || y > height - h/2 - 4 || occupied.some(box => overlaps(box, slot))) continue
      sign.center.set(.5 - (x - point.x) / w, .5 + (y - point.y) / h)
      sign.scale.set(w * units, h * units, 1)
      sign.userData.left = Math.round(x - w/2)
      sign.userData.top = Math.round(y - h/2)
      sign.userData.width = w
      sign.visible = true
      occupied.push(slot)
      break
    }
  }
}
