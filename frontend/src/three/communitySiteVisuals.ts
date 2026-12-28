import * as THREE from 'three'
import { planCommunitySite, type SiteFeature, type SiteInput } from './communitySite'
import { loadBlenderAsset, type Asset } from './blenderAssets'
import { batchStaticParts } from './staticMeshBatch'
import { fitSiteAsset } from './siteAssetFit'
import type { SceneMaterials } from './sceneMaterials'

/** Presentation-only context. Every solid occupies a pre-checked ground reservation. */
export class CommunitySiteVisuals {
  readonly group=new THREE.Group()
  readonly plan:SiteFeature[]
  private details=new THREE.Group()
  private roots=new Map<string,THREE.Group>()
  private sources:THREE.Object3D[]=[]
  private controllers=new Set<AbortController>()
  private closed=false
  private quality:'low'|'medium'|'high'='high'

  constructor(input:SiteInput,materials:SceneMaterials,private changed:()=>void,private showAllTrees=false) {
    this.group.name='community-site-context'
    this.plan=planCommunitySite(input)
    this.group.userData.sitePlan=this.plan
    this.group.add(this.details)
    this.boundary(input,materials)
    for(const feature of this.plan) {
      const root=new THREE.Group();root.name=feature.id
      root.position.set(feature.x-50,0,feature.y-50)
      root.userData.siteFootprint={...feature};this.group.add(root);this.roots.set(feature.id,root)
      if(feature.kind==='parking') {
        const paint=new THREE.MeshStandardMaterial({color:0xd6d1b8,roughness:.9})
        for(const side of [-1,1])this.solid(root,.06,.004,feature.depth,side*(feature.width/2-.1),.013,0,paint)
        this.solid(root,feature.width-.2,.004,.06,0,.013,feature.depth/2-.1,paint)
      }
    }
  }

  private boundary(input:SiteInput,materials:SceneMaterials) {
    const fence=new THREE.Group()
    fence.name='社区院墙'
    const brick=materials.surface('plaster',0xb7a68d,2,1)
    const coping=materials.surface('stone',0x918679,3,1)
    const pier=materials.surface('brick',0x9b826b,1,1)
    // Place the wall outside the navigable map. Leave the nearest side of
    // each exit clear, including any paths reaching the very edge.
    const gates=input.objects.filter(o=>o.type==='exit')
    const endpoints=[...input.roads,...(input.passages??[])].flatMap(e=>[e.start,e.end])
    for (const side of [-1,1]) for (const eastWest of [false,true]) {
      const edge=side*50.55
      for (let at=-47.5;at<50;at+=5) {
        const open=gates.some(p=>{
          const dx=p.x-50, dz=p.y-50
          const along=eastWest?dz:dx, across=eastWest?dx:dz
          return Math.abs(along-at)<5 && across*side>0 && (eastWest?Math.abs(dx)>Math.abs(dz):Math.abs(dz)>=Math.abs(dx))
        }) || endpoints.some(p=>Math.abs((eastWest?p.x:p.y)-50-edge)<3 && Math.abs((eastWest?p.y:p.x)-50-at)<5)
        if (open) continue
        const part=(w:number,h:number,d:number,u:number,y:number,mat:THREE.Material)=>
          this.solid(fence,eastWest?d:w,h,eastWest?w:d,eastWest?edge:u,y,eastWest?u:edge,mat)
        part(5,1.38,.2,at,.69,brick)
        part(5,.12,.31,at,1.44,coping)
        part(.38,1.64,.38,at-2.5,.82,pier)
        part(.46,.12,.46,at-2.5,1.68,coping)
      }
    }
    batchStaticParts(fence)
    this.group.add(fence)
  }

  private solid(root:THREE.Group,w:number,h:number,d:number,x:number,y:number,z:number,material:THREE.Material) {
    const mesh=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),material)
    mesh.position.set(x,y,z);mesh.castShadow=true;mesh.receiveShadow=true;root.add(mesh)
  }

  private async source(key: Asset) {
    if(this.closed)throw new Error('Scene closed')
    const controller=new AbortController();this.controllers.add(controller)
    const timeout=window.setTimeout(()=>controller.abort(),15000)
    try {
      const loaded=await loadBlenderAsset(key,controller.signal)
      this.sources.push(loaded.scene)
      if(this.closed){this.release([loaded.scene]);throw new Error('Scene closed')}
      return loaded.scene
    } finally {window.clearTimeout(timeout);this.controllers.delete(controller)}
  }

  async load() {
    const jobs=[
      {kind:'bench',url:'bench'},
      {kind:'garden',url:'tree'},
      {kind:'parking',url:'car'},
      {kind:'shrub',url:'shrub'},
    ] as const
    const results=await Promise.allSettled(jobs.map(async job=>{
      if(!this.plan.some(f=>f.kind===(job.kind==='shrub'?'garden':job.kind)))return false
      const source=await this.source(job.url)
      for(const [index,feature] of this.plan.filter(f=>f.kind===(job.kind==='shrub'?'garden':job.kind)).entries()) {
        if(this.closed)return
        const root=this.roots.get(feature.id)!
        if(job.kind==='bench') {
          const model=fitSiteAsset(source,2.1,1.1,1.1,true)
          model.name='scanned-community-bench';root.add(model)
        } else if(job.kind==='parking') {
          const model=fitSiteAsset(source,2.35,5.1,1.75,true)
          model.name='parked-community-car';root.add(model)
        } else if(job.kind==='garden') {
          const span = Math.min(feature.width,feature.depth)-.32
          const crown = span*(.79+(index*17%9)*.024)
          const model=fitSiteAsset(source,crown,crown,7.8)
          model.rotation.y = (index%4)*Math.PI/2
          model.position.y=.01;model.name='community-tree';root.add(model)
        } else {
          if(index>=18)continue
          for(const side of [-1,1]) {
            const model=fitSiteAsset(source,2.1,1.7,1.05)
            model.position.set(feature.x-50+side*Math.min(2.8,feature.width/2-1.25),.01,feature.y-50+side*.96)
            model.name='scanned-community-shrub';model.userData.siteFeature=feature.id;this.details.add(model)
          }
        }
      }
      this.group.traverse(object=>{if(object instanceof THREE.Mesh){object.castShadow=true;object.receiveShadow=true}})
      this.applyQuality()
      this.changed()
      return true
    }))
    return {loaded:results.filter(r=>r.status==='fulfilled'&&r.value===true).length,
      failed:results.filter(r=>r.status==='rejected').length}
  }

  setQuality(quality:'low'|'medium'|'high') {this.quality=quality;this.applyQuality()}

  private applyQuality() {
    this.details.visible=this.quality!=='low'
    let trees=0
    this.group.traverse(object=>{
      if(object.name==='community-tree')object.visible=this.showAllTrees||this.quality==='high'||trees++<(this.quality==='medium'?24:14)
      if(object instanceof THREE.Mesh)object.castShadow=this.quality!=='low'
    })
  }

  private release(roots:THREE.Object3D[]) {
    const geometries=new Set<THREE.BufferGeometry>(),materials=new Set<THREE.Material>(),textures=new Set<THREE.Texture>()
    for(const root of roots)root.traverse(object=>{
      if(!(object instanceof THREE.Mesh))return
      geometries.add(object.geometry)
      for(const material of Array.isArray(object.material)?object.material:[object.material]) {
        materials.add(material)
        for(const value of Object.values(material))if(value instanceof THREE.Texture)textures.add(value)
      }
    })
    geometries.forEach(g=>g.dispose());materials.forEach(m=>m.dispose());textures.forEach(t=>t.dispose())
  }

  dispose() {
    this.closed=true;this.controllers.forEach(c=>c.abort());this.controllers.clear()
    this.release([this.group,...this.sources]);this.group.clear();this.sources=[];this.roots.clear()
  }
}
