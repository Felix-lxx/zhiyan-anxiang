import * as T from 'three'
import type {GLTF} from 'three/examples/jsm/loaders/GLTFLoader.js'
import {loadBlenderAsset,releaseAsset} from './blenderAssets'
import type {Residence} from './residentialLayout'

type Model = Residence['variant']

/** Textureless, pre-baked Blender rigid bodies. A single matrix palette drives
 * all primitives of one instance, even when two lots use the same exterior. */
export class ResidenceFailures {
  private sources=new Map<Model,Promise<GLTF>>()
  private plaster?:T.Texture
  private abort=new AbortController()

  constructor(private dirty:()=>void){}

  prepare(model:Model){
    if(!this.plaster){
      const url=import.meta.env.BASE_URL+'assets/surfaces/plastered_wall_02_diff_1k.jpg'
      this.plaster=new T.TextureLoader().load(url,()=>{if(!this.abort.signal.aborted)this.dirty()})
      this.plaster.colorSpace=T.SRGBColorSpace
      this.plaster.wrapS=this.plaster.wrapT=T.RepeatWrapping
    }
    const found=this.sources.get(model)
    if(found)return found
    const source=loadBlenderAsset(`${model}-fall`,this.abort.signal)
    this.sources.set(model,source)
    source.catch(()=>{this.sources.delete(model)})
    return source
  }

  mount(asset:GLTF,exterior:T.Object3D,parent:T.Group){
    const shell=exterior.children.find(o=>o.name.startsWith('blender-block'))
    const clip=asset.animations[0]
    if(!shell||!clip)return
    const rig=asset.scene.clone(true)
    rig.position.copy(shell.position)
    rig.scale.copy(shell.scale)
    const materials=new Map<string,T.MeshStandardMaterial>()
    const bones=new Map<string,T.Bone>()
    const own=new Set<T.Material>()
    const dust={value:0}
    shell.traverse(o=>{
      if(o instanceof T.Mesh&&o.material instanceof T.MeshStandardMaterial)
        materials.set(o.material.name,o.material)
    })
    rig.traverse(o=>{if(o instanceof T.Bone)bones.set(o.name,o)})
    let skeleton:T.Skeleton|undefined
    rig.traverse(o=>{
      if(!(o instanceof T.SkinnedMesh))return
      if(!skeleton){
        const joints=o.skeleton.bones.map((bone:T.Bone)=>bones.get(bone.name)!)
        skeleton=new T.Skeleton(joints,o.skeleton.boneInverses)
      }
      o.skeleton=skeleton
      // Avoid CPU skinning the whole residence to update a culling sphere.
      if(!o.geometry.boundingSphere)o.geometry.computeBoundingSphere()
      o.boundingSphere=o.geometry.boundingSphere!.clone()
      o.boundingSphere!.radius*=2.3
      const name=o.material.name
      const original=materials.get(name)
      const mat=original?.clone()??new T.MeshStandardMaterial({
        name,color:0xc2b4a0,map:this.plaster,roughness:.98,side:T.DoubleSide,
      })
      if(mat.userData.rest)Object.assign(mat,mat.userData.rest)
      mat.vertexColors=true
      mat.customProgramCacheKey=()=> 'settling-dust-v1'
      mat.onBeforeCompile=shader=>{
        shader.uniforms.coverage=dust
        shader.fragmentShader='uniform float coverage;\n'+shader.fragmentShader
          .replace('#include <color_fragment>',`
            #include <color_fragment>
            vec3 powder=vec3(.35,.293,.235)*(.53+.88*diffuseColor.g);
            diffuseColor.rgb=mix(diffuseColor.rgb,powder,coverage*.49);`)
          .replace('#include <emissivemap_fragment>',`
            #include <emissivemap_fragment>
            totalEmissiveRadiance*=1.-coverage;`)
      }
      own.add(mat)
      o.material=mat
      o.castShadow=!mat.transparent
    })
    parent.add(rig)
    const mixer=new T.AnimationMixer(rig)
    const action=mixer.clipAction(clip)
    action.setLoop(T.LoopOnce,1).play()
    action.paused=true
    let last=-1,shadow=-1
    return {
      step:(age:number)=>{
        const now=T.MathUtils.clamp(age,0,clip.duration)
        if(last===now)return
        last=now
        action.time=now
        mixer.update(0)
        dust.value=T.MathUtils.smoothstep(now,.84,3.22)
        const interval=Math.floor(Math.min(now,4.8)*9)
        if(shadow!==interval){
          shadow=interval
          this.dirty()
        }
      },
      dispose(){
        rig.removeFromParent()
        mixer.stopAllAction()
        mixer.uncacheRoot(rig)
        skeleton?.dispose()
        own.forEach(mat=>mat.dispose())
      },
    }
  }

  dispose(){
    this.abort.abort()
    this.plaster?.dispose()
    this.sources.forEach(source=>void source.then(asset=>releaseAsset(asset.scene),()=>{}))
    this.sources.clear()
  }
}
