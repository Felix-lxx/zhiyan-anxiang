import * as THREE from 'three'
import { BlenderVehicle } from './blenderVehicle'
import { loadBlenderAsset } from './blenderAssets'
import { fitActorHeight } from './actorFit'
import { plantFoot, type LegChain } from './footPlacement'
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { clone as cloneSkeleton } from 'three/examples/jsm/utils/SkeletonUtils.js'
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js'

type PersonRig = {
  senior?:boolean; hair?:THREE.MeshStandardMaterial; originalHair?:THREE.Color;
  model: THREE.Group; mixer: THREE.AnimationMixer; idle: THREE.AnimationAction;
  walk: THREE.AnimationAction; run?: THREE.AnimationAction; action: THREE.AnimationAction; speed: number;
  arm?: THREE.Object3D; armPose?: THREE.Quaternion;
  forearm?: THREE.Object3D; forearmPose?: THREE.Quaternion;
  legs:Array<LegChain & {sole:number;poses:THREE.Quaternion[];shoe?:THREE.Object3D;shoePosition?:THREE.Vector3}>;
}
type RobotRig = { rig: BlenderVehicle; heading: number }
export type ActorAssetStatus = 'loading' | 'ready' | 'fallback'

/** One owner per arena: skeletons are independent, mesh buffers are shared only within
 * that arena. A branch closing must never dispose another world's characters. */
export class ActorAssets {
  private requests = new Map<string, Promise<GLTF>>()
  private people = new Map<THREE.Group, PersonRig>()
  private robots = new Map<THREE.Group, RobotRig>()
  private mounted = new Set<THREE.Object3D>()
  private geometries = new Set<THREE.BufferGeometry>()
  private materials = new Set<THREE.Material>()
  private skeletons = new Set<THREE.Skeleton>()
  private textures = new Set<THREE.Texture>()
  private transfers = new Set<AbortController>()
  private disposed = false
  private pending = 0
  private failed = false
  private retryJobs = new Map<THREE.Group, () => Promise<void>>()
  private attaching = new Set<THREE.Group>()
  private quality: 'high' | 'medium' | 'low' = 'high'

  constructor(private changed: (status: ActorAssetStatus) => void = () => {}, private ground?: (x:number,z:number,reference:number)=>number) {}

  private track(object: THREE.Object3D) {
    object.traverse(child => {
      const mesh = child as THREE.Mesh
      if (mesh.geometry) this.geometries.add(mesh.geometry)
      for (const material of Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : []) {
        this.materials.add(material)
        for (const value of Object.values(material)) if (value instanceof THREE.Texture) this.textures.add(value)
      }
      if (child instanceof THREE.SkinnedMesh) this.skeletons.add(child.skeleton)
    })
  }

  private load(name: string): Promise<GLTF> {
    const existing = this.requests.get(name)
    if (existing) return existing
    this.pending++; this.changed('loading')
    const controller = new AbortController(); this.transfers.add(controller)
    const timeout = window.setTimeout(() => controller.abort(), 30000)
    const request = import('three/examples/jsm/loaders/GLTFLoader.js')
      .then(async ({ GLTFLoader }) => {
        if (name === 'patrol') return loadBlenderAsset('patrol',controller.signal)
        const response = await fetch(`${import.meta.env.BASE_URL}assets/actors/${name}.glb`, { signal: controller.signal })
        if (!response.ok) throw new Error(`HTTP ${response.status}`)
        return new GLTFLoader().parseAsync(await response.arrayBuffer(), '')
      })
      .then(asset => {
        this.track(asset.scene)
        if (this.disposed) this.releaseResources()
        return asset
      })
      .catch(error => { this.requests.delete(name); this.failed = true; if (!this.disposed) console.warn(`模型 ${name} 加载失败，保留轻量模型。`, error); throw error })
      .finally(() => { window.clearTimeout(timeout); this.transfers.delete(controller); this.pending--; if (!this.disposed) this.changed(this.pending ? 'loading' : this.failed ? 'fallback' : 'ready') })
    this.requests.set(name, request)
    return request
  }

  async person(root: THREE.Group, id: string, vulnerable = false, helper = false): Promise<void> {
    if (this.disposed || this.people.has(root) || this.attaching.has(root)) return
    this.attaching.add(root)
    root.userData.assetModelStatus = 'loading'
    try {
      const asset = await this.load(helper ? 'helper-worker' : 'resident-casual')
      if (this.disposed || this.people.has(root)) return
      const model = new THREE.Group(); model.name = helper ? 'rigged-helper' : 'rigged-resident'
      const body = cloneSkeleton(asset.scene)
      // Imported bodies face +Z; the simulation uses -Z as forward.
      body.rotation.y = Math.PI
      // SkeletonUtils copies local transforms, not a coherent world-matrix hierarchy.
      // Update ALL bones before measuring skin bounds; mixed bind/world matrices can
      // otherwise produce a 60 m box and shrink an adult down to a few centimetres.
      const seed = [...id].reduce((sum, c) => sum + c.charCodeAt(0), 0)
      const height = helper ? 1.78 : vulnerable&&!root.userData.compositeNeeds ? 1.65 : 1.68 + (seed % 5) * .035
      fitActorHeight(body,height)
      const palette = [0x527780, 0x836652, 0x66735d, 0x675d78, 0x8a5145, 0x536681]
      const skinPalette=[0xc58f6e,0xb77f5d,0xd6a184,0xac765a]
      const clonedMaterials = new Map<string, THREE.Material>()
      let hair:THREE.MeshStandardMaterial|undefined
      body.traverse(child => {
        if (!(child instanceof THREE.Mesh)) return
        child.castShadow = true; child.receiveShadow = true
        // Animated bounds change with the pose; using the bind-pose sphere can cull heads/limbs.
        if (child instanceof THREE.SkinnedMesh) child.frustumCulled = false
        const dress = (source: THREE.Material) => {
          const isShirt = child.name.includes('Body') && source.name === 'LightBrown'
          const key = source.uuid + (isShirt ? '-shirt' : '')
          let material = clonedMaterials.get(key)
          if (!material) {
            const fabric = source.clone() as THREE.MeshStandardMaterial
            fabric.metalness = 0; fabric.roughness = .88
            if (!helper && isShirt) fabric.color.setHex(palette[seed % palette.length]!)
            if (vulnerable && !root.userData.compositeNeeds && source.name === 'Hair') fabric.color.setHex(0xaaa69d)
            if (source.name === 'Hair') hair=fabric
            if (!helper && /skin/i.test(source.name)) fabric.color.setHex(skinPalette[seed%skinPalette.length]!)
            material = fabric; clonedMaterials.set(key, material)
          }
          return material
        }
        child.material = Array.isArray(child.material) ? child.material.map(dress) : dress(child.material)
      })
      model.add(body)
      if (helper) {
        // Work kit stays at body scale and remains selectable as part of the helper.
        const pack = new THREE.Mesh(new RoundedBoxGeometry(.31, .36, .15, 2, .025), new THREE.MeshStandardMaterial({ color: 0xb75336, roughness: .86 }))
        pack.position.set(0, 1.08, .19); pack.castShadow = true; model.add(pack)
        const reflective = new THREE.MeshStandardMaterial({ color: 0xe7dfb1, roughness: .55, metalness: .12 })
        for (const x of [-.095, .095]) {
          const strap = new THREE.Mesh(new THREE.BoxGeometry(.035, .4, .015), reflective)
          strap.position.set(x, 1.13, -.12); model.add(strap)
        }
        const band = new THREE.Mesh(new THREE.BoxGeometry(.29, .045, .015), reflective)
        band.position.set(0, 1.06, .272); model.add(band)
      }
      const mixer = new THREE.AnimationMixer(body)
      const idleClip = asset.animations.find(clip => clip.name.endsWith('|Idle_Neutral')) ?? asset.animations.find(clip => clip.name.endsWith('|Idle'))
      const walkClip = asset.animations.find(clip => clip.name.endsWith('|Walk'))
      if (!idleClip || !walkClip) { this.track(model); throw new Error('人物缺少待机或行走动作') }
      const idle = mixer.clipAction(idleClip).play(), walk = mixer.clipAction(walkClip)
      const runClip = asset.animations.find(clip => clip.name.endsWith('|Run'))
      const run = runClip ? mixer.clipAction(runClip) : undefined
      idle.time = (seed % 17) / 17 * idleClip.duration
      mixer.update(0)
      const arm = body.getObjectByName('UpperArmR') ?? body.getObjectByName('UpperArm_R') ?? body.getObjectByName('UpperArm.R')
      const forearm = body.getObjectByName('LowerArmR')
      model.updateWorldMatrix(true,true)
      const legs:PersonRig['legs']=[]
      for(const side of ['L','R']){
        const hip=body.getObjectByName('UpperLeg'+side),knee=body.getObjectByName('LowerLeg'+side),shoe=body.getObjectByName('Foot'+side)
        if(!hip||!knee||!shoe)continue
        // Kenney's shoe bones are independent of the deforming leg chains.
        // Solve the actual lower-leg tip, then translate the shoe by its result.
        let parent:THREE.Object3D|null=shoe
        while(parent&&parent!==knee)parent=parent.parent
        const foot=parent===knee?shoe:knee.getObjectByName('LowerLeg'+side+'_end')
        if(!foot)continue
        legs.push({hip,knee,foot,sole:THREE.MathUtils.clamp(shoe.getWorldPosition(new THREE.Vector3()).y,.025,.16),
          poses:[hip.quaternion.clone(),knee.quaternion.clone(),foot.quaternion.clone()],
          ...(foot!==shoe?{shoe,shoePosition:shoe.position.clone()}:{})})
      }
      this.people.set(root, { model, mixer, idle, walk, run, action: idle, speed: 0, arm, forearm, legs,
        hair,originalHair:hair?.color.clone() })
      this.mountPerson(root, model)
      this.track(model); root.userData.assetModelStatus = 'ready'
      this.changed(this.pending ? 'loading' : this.failed ? 'fallback' : 'ready')
    } catch {
      if (!this.disposed) { root.userData.assetModelStatus = 'fallback'; this.failed = true; this.retryJobs.set(root, () => this.person(root, id, vulnerable, helper)); this.changed('fallback') }
    } finally { this.attaching.delete(root); if (this.people.has(root)) this.retryJobs.delete(root) }
  }

  private mountPerson(root: THREE.Group, model: THREE.Group) {
    const lod = root.children.find(child => child instanceof THREE.LOD) as THREE.LOD | undefined
    if (!lod) return
    // Keep the articulated original for distant views and failed asset requests.
    const fallback = lod.levels[0]!.object
    const distant = lod.levels[1]!.object
    lod.remove(fallback, distant); lod.levels.length = 0
    lod.addLevel(model, 0); lod.addLevel(fallback, this.personDistance(), .12)
    lod.addLevel(distant, this.personDistance() * 2, .12)
    this.mounted.add(model)
    root.userData.actorLod = lod
    // Root is already registered with recursive raycasting: do not add duplicate raycast roots.
    model.traverse(child => { child.userData.selection = root.userData.selection })
  }

  updatePerson(root: THREE.Group, delta: number, distance: number, active: boolean, camera?: THREE.Camera): boolean {
    const rig = this.people.get(root)
    if (!rig) return false
    const lod = root.userData.actorLod as THREE.LOD
    if (camera) lod.update(camera)
    if (!root.visible || !rig.model.visible) return false
    if(rig.senior!==root.userData.senior){
      rig.senior=root.userData.senior
      if(rig.hair&&rig.originalHair){
        if(rig.senior)rig.hair.color.setHex(0xaaa9a4)
        else rig.hair.color.copy(rig.originalHair)
      }
    }
    if (rig.arm && rig.armPose) rig.arm.quaternion.copy(rig.armPose)
    if (rig.forearm && rig.forearmPose) rig.forearm.quaternion.copy(rig.forearmPose)
    for(const leg of rig.legs){
      [leg.hip,leg.knee,leg.foot].forEach((bone,i)=>bone.quaternion.copy(leg.poses[i]!))
      if(leg.shoe&&leg.shoePosition)leg.shoe.position.copy(leg.shoePosition)
    }
    const measuredSpeed = active && delta > 0 ? Math.min(3, distance / delta) : 0
    rig.speed = active ? THREE.MathUtils.damp(rig.speed, measuredSpeed, 12, delta) : 0
    const moving = measuredSpeed > .025 && rig.speed > .065
    const running = Math.abs(root.userData.groundSlope??0)<.12 && !root.userData.vulnerable && !root.userData.crowded && !root.userData.exposed && rig.speed > (rig.action === rig.run ? 1.45 : 1.75)
    const to = moving ? running && rig.run ? rig.run : rig.walk : rig.idle
    if (to !== rig.action) {
      const from = rig.action
      to.reset().setEffectiveWeight(1).play(); from.crossFadeTo(to, .18, false)
      rig.action = to
    }
    rig.walk.setEffectiveTimeScale(THREE.MathUtils.clamp(rig.speed / .95, .2, 2))
    rig.run?.setEffectiveTimeScale(THREE.MathUtils.clamp(rig.speed / 2.4, .6, 1.4))
    // Simulation pause / reduced motion freezes both idle breathing and locomotion.
    rig.mixer.update(active ? delta : 0)
    const held=root.userData.crowdHold
    rig.model.rotation.x = (held ? -.23 : root.userData.exposed ? -.1 : root.userData.senior?-.065:root.userData.vulnerable ? -.045 : 0)-THREE.MathUtils.clamp((root.userData.groundSlope??0)*.08,-.05,.05)
    if (rig.arm) {
      rig.armPose = rig.arm.quaternion.clone()
      if (held) {rig.arm.rotateX(-.48);rig.arm.rotateZ(-.35)}
      else if (root.userData.exposed) rig.arm.rotateX(-.65)
      else if (root.userData.behaviorState === 'escorting') { rig.arm.rotateZ(-.18); rig.arm.rotateX(-.25) }
      else if (root.userData.behaviorState === 'at_door') { rig.arm.rotateZ(-.2); rig.arm.rotateX(-.65) }
      else if (root.userData.compositeNeeds && root.userData.vulnerable && root.userData.assisted) { rig.arm.rotateZ(-.1); rig.arm.rotateX(-.2) }
    }
    if (rig.forearm) {
      rig.forearmPose = rig.forearm.quaternion.clone()
      if (held) rig.forearm.rotateX(-1.12)
      else if (root.userData.exposed) rig.forearm.rotateX(-.85)
      else if (root.userData.behaviorState === 'at_door') rig.forearm.rotateX(-.6)
    }
    for(const leg of rig.legs){
      [leg.hip,leg.knee,leg.foot].forEach((bone,i)=>leg.poses[i]!.copy(bone.quaternion))
      if(leg.shoe&&leg.shoePosition)leg.shoePosition.copy(leg.shoe.position)
    }
    if(this.ground&&rig.legs.length){
      rig.model.updateWorldMatrix(true,true)
      const reference=root.getWorldPosition(new THREE.Vector3()).y
      for(const leg of rig.legs){
        const tip=leg.foot.getWorldPosition(new THREE.Vector3())
        const sole=(leg.shoe??leg.foot).getWorldPosition(new THREE.Vector3())
        const support=this.ground(sole.x,sole.z,reference)+leg.sole+tip.y-sole.y
        if(plantFoot(leg,support)&&leg.shoe){
          const shift=leg.foot.getWorldPosition(new THREE.Vector3()).sub(tip)
          const world=sole.add(shift)
          leg.shoe.position.copy(leg.shoe.parent?leg.shoe.parent.worldToLocal(world):world)
          leg.shoe.updateWorldMatrix(false,true)
        }
      }
    }
    return true
  }

  async robot(root: THREE.Group): Promise<void> {
    if (this.disposed || this.robots.has(root) || this.attaching.has(root)) return
    this.attaching.add(root)
    root.userData.assetModelStatus = 'loading'
    try {
      const asset = await this.load('patrol')
      if (this.disposed || this.robots.has(root)) return
      // Adding the cached scene twice reparents it and leaves the first sensor without a body.
      // Each rig owns its local transforms and lamp state. Geometry and maps remain shared.
      const body=asset.scene.clone(true)
      const lamps=new Map<THREE.Material,THREE.Material>()
      body.traverse(child=>{
        if(!(child instanceof THREE.Mesh)||Array.isArray(child.material)||!/蓝色导光|警灯.*发光单元/.test(child.material.name))return
        const original=child.material as THREE.Material
        if(!lamps.has(original))lamps.set(original,original.clone())
        child.material=lamps.get(original)!
        this.materials.add(child.material)
      })
      const rig = new BlenderVehicle({scene:body,animations:asset.animations},false,true,[2.4,1.25])
      rig.body.traverse(child => { child.userData.selection = root.userData.selection })
      for (const child of root.children) if (child !== root.userData.scan) child.visible = false
      root.add(rig.body)
      this.robots.set(root, {rig, heading:root.rotation.y})
      this.mounted.add(rig.body)
      root.userData.assetModelStatus = 'ready'
      this.changed(this.pending ? 'loading' : this.failed ? 'fallback' : 'ready')
    } catch {
      if (!this.disposed) { root.userData.assetModelStatus = 'fallback'; this.failed = true; this.retryJobs.set(root, () => this.robot(root)); this.changed('fallback') }
    } finally { this.attaching.delete(root); if (this.robots.has(root)) this.retryJobs.delete(root) }
  }

  /** Replace only failed visual assets; positions and running tasks stay intact. */
  async retryFailed(): Promise<void> {
    if (this.disposed || this.attaching.size || this.pending) return
    this.failed = false
    this.changed('loading')
    await Promise.allSettled([...this.retryJobs.values()].map(retry => retry()))
    if (!this.disposed) this.changed(this.retryJobs.size ? 'fallback' : 'ready')
  }

  updateRobot(root: THREE.Group, distance: number, state: string, active: boolean, seconds: number) {
    const model = this.robots.get(root)
    if (!model) return
    const turn = Math.atan2(Math.sin(root.rotation.y-model.heading),Math.cos(root.rotation.y-model.heading))
    model.heading = root.rotation.y
    const steering = active && distance > .0001 ? THREE.MathUtils.clamp(Math.atan(1.45*turn/distance),-.48,.48) : 0
    const scanning = ['sensing','inspecting','scanning','verifying'].includes(state)
    model.rig.drive(root.userData.walkedDistance ?? 0, steering, seconds, scanning, active && scanning)
  }

  private personDistance() { return this.quality === 'high' ? 65 : this.quality === 'medium' ? 40 : 18 }
  setQuality(quality: 'high' | 'medium' | 'low') {
    this.quality = quality
    for (const root of this.people.keys()) {
      const lod = root.userData.actorLod as THREE.LOD
      lod.levels[1]!.distance = this.personDistance(); lod.levels[2]!.distance = this.personDistance() * 2
    }
  }

  private releaseResources() {
    for (const skeleton of this.skeletons) skeleton.dispose()
    for (const geometry of this.geometries) geometry.dispose()
    for (const material of this.materials) material.dispose()
    for (const texture of this.textures) texture.dispose()
    this.skeletons.clear(); this.geometries.clear(); this.materials.clear(); this.textures.clear()
  }
  dispose() {
    this.disposed = true
    for (const controller of this.transfers) controller.abort()
    this.transfers.clear()
    for (const rig of this.people.values()) { rig.mixer.stopAllAction(); rig.mixer.uncacheRoot(rig.mixer.getRoot()) }
    for (const {rig} of this.robots.values()) rig.dispose()
    for (const model of this.mounted) model.removeFromParent()
    this.releaseResources(); this.people.clear(); this.robots.clear(); this.mounted.clear(); this.requests.clear(); this.retryJobs.clear(); this.attaching.clear()
  }
}
