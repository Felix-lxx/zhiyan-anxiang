import * as THREE from 'three'
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js'

/** Authored vehicles face -X. Keep simulation heading (-Z) on an independent parent.
 * Only the studio plays root motion. On the road, wheel travel follows actual distance.
 */
export class BlenderVehicle {
  readonly body = new THREE.Group()
  readonly mixer: THREE.AnimationMixer
  readonly original: THREE.AnimationClip
  readonly clip: THREE.AnimationClip
  readonly basket?: THREE.Object3D
  readonly pump = new THREE.Object3D()
  private wheels: THREE.Object3D[] = []
  private steering: THREE.Object3D[] = []
  private lamps = new Set<THREE.MeshStandardMaterial>()
  private head?: THREE.Object3D
  private radius: number
  private lastTime = -1

  constructor(asset: Pick<GLTF, 'scene' | 'animations'>, truck: boolean, road: boolean, envelope?: [number, number]) {
    const model = asset.scene
    model.traverse(o => {
      if (o.name.endsWith('滚动')) this.wheels.push(o)
      if (/转向节$|主销转向$/.test(o.name)) this.steering.push(o)
      if (/巡检云台.*方位轴$/.test(o.name)) this.head = o
      if (o instanceof THREE.Mesh && /蓝色导光|警灯.*发光单元/.test(o.material.name)) this.lamps.add(o.material)
    })
    this.basket = model.getObjectByName('救援吊篮调平')
    this.mixer = new THREE.AnimationMixer(model)
    const original = asset.animations[0]!
    this.original = original
    this.clip = road && truck
      ? new THREE.AnimationClip('支腿与云梯', original.duration, original.tracks.filter(track =>
        !/行驶中心|方向盘|转向节|滚动|横拉杆/.test(track.name)))
      : original
    if (!road || truck) this.mixer.clipAction(this.clip).play()
    this.body.add(model)
    if (road) {
      // A cloned truck may already have its pivot offset from the first bay.
      model.position.set(0, 0, 0)
      const box = new THREE.Box3().setFromObject(model, true)
      const center = box.getCenter(new THREE.Vector3())
      const size = box.getSize(new THREE.Vector3())
      if (envelope) this.body.scale.setScalar(Math.min(envelope[0] / size.x, envelope[1] / size.z))
      model.position.set(-center.x, -box.min.y, -center.z)
      this.body.rotation.y = -Math.PI / 2
      // Side pump panel between the axles, in the centred GLB's local units.
      this.pump.position.set(-.54, 1.35, 1.34)
      this.pump.name='truck-pump-inlet'
      this.body.add(this.pump)
    }
    this.radius = (truck ? .516 : .392) * this.body.scale.x
  }

  sensorOrigin() {
    return this.head?.getWorldPosition(new THREE.Vector3()) ??
      this.body.localToWorld(new THREE.Vector3(0, 1.6, 0))
  }

  /** Scale the authored slew curve once, keeping its easing and the studio clip intact. */
  limitSlewForBay() {
    const degrees = 42
    if (this.clip === this.original) return
    const index = this.clip.tracks.findIndex(track => track.name === '转台回转.quaternion')
    if (index < 0) return
    const track = this.clip.tracks[index]!.clone()
    const rotation = new THREE.Quaternion()
    const rest = new THREE.Quaternion()
    let maximum = 0
    for (let i = 0; i < track.values.length; i += 4) {
      maximum = Math.max(maximum, rotation.fromArray(track.values, i).normalize().angleTo(rest))
    }
    const ratio = Math.min(1, THREE.MathUtils.degToRad(degrees) / maximum)
    for (let i = 0; i < track.values.length; i += 4) {
      rotation.fromArray(track.values, i).normalize().slerp(rest, 1-ratio).toArray(track.values, i)
    }
    this.mixer.stopAllAction()
    this.mixer.uncacheClip(this.clip)
    this.clip.tracks[index] = track
    this.mixer.clipAction(this.clip).play()
    this.lastTime = -1
  }

  seek(seconds: number) {
    if (this.lastTime === seconds) return
    this.lastTime = seconds
    this.mixer.setTime(Math.min(this.clip.duration - .0001, Math.max(0, seconds)))
  }

  drive(distance: number, steering: number, seconds: number, scanning = false, flashing = true) {
    for (const wheel of this.wheels) wheel.rotation.z = (distance / this.radius) % (Math.PI * 2)
    for (const pin of this.steering) pin.rotation.y = steering * (pin.name.includes('2转向节') ? .66 : 1)
    if (this.head) this.head.rotation.y = scanning ? Math.sin(seconds * .92) * .62 : 0
    for (const lamp of this.lamps) lamp.emissiveIntensity = flashing && Math.sin(seconds * 14) > 0 ? 4 : .35
  }

  dispose() {
    this.mixer.stopAllAction()
    this.mixer.uncacheRoot(this.mixer.getRoot())
  }
}
