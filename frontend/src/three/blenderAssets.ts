import * as THREE from 'three'
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js'

export type Asset = 'canopy' | 'court' | 'kitchen' | 'truck' | 'patrol' | 'block1' | 'block2' | 'block4' | 'block5'
  | 'stove' | 'shed' | 'hydrant' | 'lamp' | 'tree' | 'bench' | 'car' | 'shrub' | 'ambulance' | 'gatenorth' | 'gatesouth'

export function releaseAsset(root: THREE.Object3D) {
  const used = new Set<THREE.BufferGeometry | THREE.Material | THREE.Texture>()
  root.traverse(object => {
    if (!(object instanceof THREE.Mesh)) return
    if (object instanceof THREE.InstancedMesh) object.dispose()
    used.add(object.geometry)
    for (const mat of Array.isArray(object.material) ? object.material : [object.material]) {
      if (used.has(mat)) continue
      used.add(mat)
      for (const value of Object.values(mat)) if (value instanceof THREE.Texture) used.add(value)
    }
  })
  used.forEach(item => item.dispose())
  root.removeFromParent()
}

/** Rebuild the aged lacquer on the kitchen furniture. The exporter carries
 * the UV1 chips and their mask in the emissive and roughness slots. */
function agedTimber(mat: THREE.MeshStandardMaterial) {
  if (mat.userData.timber || !mat.emissiveMap || !mat.roughnessMap) return
  mat.userData.timber = true
  mat.emissiveIntensity = 0
  mat.emissiveMap.anisotropy = mat.roughnessMap.anisotropy = 8
  mat.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <map_fragment>', `
        #include <map_fragment>
        float wear = .75 * texture2D(roughnessMap, vRoughnessMapUv).g;
        diffuseColor.rgb = mix(diffuseColor.rgb,texture2D(emissiveMap, vEmissiveMapUv).rgb,wear);
      `)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = .415 + .28 * wear;')
      .replace('#include <emissivemap_fragment>', '')
  }
}

export type IncidentAsset = 'power' | 'barricade' | 'collapse' | 'burnout'
export type FailureAsset = `${Extract<Asset, `block${number}`>}-fall`
export async function loadBlenderAsset(name: Asset | IncidentAsset | FailureAsset, signal: AbortSignal): Promise<GLTF> {
  if (!/^[a-z0-9]+(?:-fall)?$/.test(name)) throw new Error('无效模型名')
  const folder = name.endsWith('-fall') || ['power','barricade','collapse','burnout'].includes(name) ? 'incidents' : 'blender'
  const [{ GLTFLoader }, { MeshoptDecoder }, response] = await Promise.all([
    import('three/examples/jsm/loaders/GLTFLoader.js'),
    import('three/examples/jsm/libs/meshopt_decoder.module.js'),
    fetch(`${import.meta.env.BASE_URL}assets/${folder}/${name}.glb`, { signal }),
  ])
  if (!response.ok) throw new Error(`${name} · HTTP ${response.status}`)
  const manager = new THREE.LoadingManager()
  let failed = false
  manager.onError = () => { failed = true }
  // Load embedded WebP via <img>. The site's CSP allows blob images but disallows blob fetch.
  const loader = new GLTFLoader(manager).setMeshoptDecoder(MeshoptDecoder)
  loader.register(parser => {
    Object.assign(parser, { textureLoader: new THREE.TextureLoader(manager) })
    return { name: 'EmbeddedTextures' }
  })
  const data = await response.arrayBuffer()
  signal.throwIfAborted()
  const asset = await loader.parseAsync(data, '')
  if (signal.aborted || failed) {
    releaseAsset(asset.scene)
    signal.throwIfAborted()
    throw new Error(`${name} 贴图未能解码`)
  }
  asset.scene.name = 'blender-' + name
  asset.scene.traverse(mesh => {
    if (!(mesh instanceof THREE.Mesh)) return
    const mat = mesh.material as THREE.MeshPhysicalMaterial
    mesh.receiveShadow = true
    mesh.castShadow = !mat.transparent && !(mat.transmission > .45)
    if (mat.map) mat.map.anisotropy = 8
    if (mat.name.startsWith('旧红木 · 实色磨损')) agedTimber(mat)
    if (mat.alphaTest && /leaves|shrub/.test(mat.name)) mat.alphaTest = .26
    if (mat.transparent) mat.depthWrite = false
    if (/黄昏亮窗/.test(mat.name)) {
      mat.emissive.setRGB(1,.66,.34)
      mat.emissiveIntensity = 7.5
    }
    if (/叶色|庭院叶/.test(mat.name) && !mat.userData.foliage) {
      mat.userData.foliage = true
      mat.color.multiplyScalar(.64)
    }
    if (mat.name === '火舌') {
      mat.emissive.setRGB(1,.34,.065)
      mat.emissiveIntensity = 5.5
      mat.color.setRGB(1,.33,.08)
    }
    // Avoid a second full-scene transmission pass for every road and windshield.
    if (mat.transmission > 0 && name !== 'kitchen') {
      mat.opacity = 1 - mat.transmission * .8
      mat.transparent = true
      mat.depthWrite = false
      mat.transmission = 0
      mat.side = THREE.FrontSide
    }
  })
  return asset
}

/** Stream original Blender colour and surface maps after first paint.
 * Keep UV transforms, colour space, filters and all shared material references.
 */
export async function restoreTextures(root: THREE.Object3D, key: Asset, signal: AbortSignal, dirty: () => void) {
  const base = import.meta.env.BASE_URL + 'assets/blender/originals/'
  const response = await fetch(base + key + '.json', {signal})
  if (!response.ok) throw new Error(key)
  const files: Record<string,string> = await response.json()
  const maps = new Map<string, Set<THREE.Texture>>()
  root.traverse(node => {
    if (!(node instanceof THREE.Mesh)) return
    for (const tex of Object.values(node.material)) {
      if (!(tex instanceof THREE.Texture) || !files[tex.name]) continue
      const file = files[tex.name]!
      if (!maps.has(file)) maps.set(file, new Set())
      maps.get(file)!.add(tex)
    }
  })
  const pending = [...maps.keys()]
  const worker = async () => {
    while (pending.length && !signal.aborted) {
      const file = pending.pop()!
      const image = await new THREE.ImageLoader().loadAsync(base + file)
      if (signal.aborted) return
      for (const texture of maps.get(file)!) {
        texture.dispose()
        texture.source = new THREE.Source(image)
        texture.needsUpdate = true
      }
      dirty()
      await new Promise(resolve => requestAnimationFrame(resolve))
    }
  }
  if (!pending.length) throw new Error('未找到原始贴图')
  await Promise.all([worker(),worker(),worker()])
}

/** One parsed source per arena. Clones share texture/geometry buffers, never parents. */
export class BlenderLibrary {
  private abort = new AbortController()
  private sources = new Map<Asset, Promise<GLTF>>()
  constructor(private changed: () => void, private failed: (name: Asset) => void) {}

  attach(name: Asset, parent: THREE.Group, place: (model: THREE.Group) => void | false) {
    if (this.abort.signal.aborted) return
    let request = this.sources.get(name)
    if (!request) {
      request = loadBlenderAsset(name, this.abort.signal)
      this.sources.set(name, request)
    }
    return request.then(asset => {
      if (this.abort.signal.aborted) return
      const model = asset.scene.clone(true)
      if (place(model) === false) return
      parent.add(model)
      model.traverse(part => { part.userData.selection = parent.userData.selection })
      this.changed()
    }).catch(() => {
      if (!this.abort.signal.aborted && this.sources.delete(name)) this.failed(name)
    })
  }

  dispose() {
    this.abort.abort()
    for (const request of this.sources.values()) void request.then(a => releaseAsset(a.scene), () => {})
    this.sources.clear()
  }
}

/** Keep roof pitch, doors, windows and balconies at the authored aspect ratio. */
export function fitResidence(model: THREE.Group, width:number, depth:number) {
  const box=new THREE.Box3().setFromObject(model,true)
  const size=box.getSize(new THREE.Vector3())
  const center=box.getCenter(new THREE.Vector3())
  const scale=Math.min(width/size.x,depth/size.z)
  model.scale.setScalar(scale)
  model.position.set(-center.x,-box.min.y,-center.z).multiplyScalar(scale)
}
