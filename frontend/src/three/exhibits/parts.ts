import * as T from 'three'
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'

export type V3 = [number, number, number]
export type Finish = 'paint' | 'satin' | 'metal' | 'lamp'
export const ink = {
  pine: 0x184738, fir: 0x276958, mint: 0x87c9a6, dark: 0x19332e,
  brass: 0xd6a452, straw: 0xf5c46d, chalk: 0xfff3d7, paper: 0xe9d6b7,
  red: 0xc73b27, vermilion: 0xef5635, coral: 0xff8561, clay: 0xb95d39,
  slate: 0x506963, glass: 0x30515b, smoke: 0x91aaa5, tire: 0x182422,
  nickel: 0xc8d5c9, leaf: 0x468463, olive: 0x9bae60,
}

export function group(parent:T.Object3D, pos:V3=[0,0,0], yaw=0) {
  const g = new T.Group()
  g.position.set(...pos)
  g.rotation.y = yaw
  parent.add(g)
  return g
}

// Geometry is authored in local space and baked by finish once per exhibit.
// Keep moving parts and pickable objects separate, not every window and rivet.
export class Miniature {
  readonly root = new T.Group()
  readonly anchors = new Map<string,T.Object3D>()
  readonly animated: Array<(progress:number)=>void> = []
  private buckets = new Map<T.Object3D,Map<Finish,T.BufferGeometry[]>>()
  private finishes = new Map<Finish,T.MeshStandardMaterial>()

  part(parent:T.Object3D, pos:V3, id='', yaw=0) {
    const g=group(parent,pos,yaw)
    g.userData.id=id
    this.buckets.set(g,new Map())
    return g
  }
  anchor(parent:T.Object3D,id:string,pos:V3) { this.anchors.set(id,group(parent,pos)) }
  rise(g:T.Group, delay:number) {
    const height=g.scale.y
    this.animated.push(progress=>{
      const t=T.MathUtils.clamp((progress-delay)/(1-delay),0,1)
      g.scale.y=height*(.02+.98*(1-(1-t)**4))
    })
  }
  shape(parent:T.Object3D,geometry:T.BufferGeometry,color:number,pos:V3=[0,0,0],rotation:V3=[0,0,0],finish:Finish='paint') {
    // Move a static primitive into its nearest independently animated group.
    let target=parent
    while (!this.buckets.has(target) && target.parent) target=target.parent
    if(!this.buckets.has(target))this.buckets.set(target,new Map())
    const bucket=this.buckets.get(target)!
    const pieces=bucket.get(finish)??[]
    const g=geometry.index?geometry.toNonIndexed():geometry
    if(g!==geometry)geometry.dispose()
    g.deleteAttribute('uv')
    g.clearGroups()
    if(!g.hasAttribute('normal'))g.computeVertexNormals()
    const matrix=new T.Matrix4().makeRotationFromEuler(new T.Euler(...rotation)).setPosition(...pos)
    for(let item=parent;item!==target&&item.parent;item=item.parent) {
      item.updateMatrix()
      matrix.premultiply(item.matrix)
    }
    g.applyMatrix4(matrix)
    if (matrix.determinant()<0) {
      // Mirrored book leaves need the original outward face winding.
      for(const attribute of [g.getAttribute('position'),g.getAttribute('normal')]) {
        for(let i=0;i<attribute.count;i+=3) {
          const x=attribute.getX(i),y=attribute.getY(i),z=attribute.getZ(i)
          attribute.setXYZ(i,attribute.getX(i+1),attribute.getY(i+1),attribute.getZ(i+1))
          attribute.setXYZ(i+1,x,y,z)
        }
      }
    }
    const tint=new T.Color(color)
    const colors=new Float32Array(g.getAttribute('position').count*3)
    for(let i=0;i<colors.length;i+=3)tint.toArray(colors,i)
    g.setAttribute('color',new T.BufferAttribute(colors,3))
    pieces.push(g)
    bucket.set(finish,pieces)
  }
  box(p:T.Object3D,pos:V3,size:V3,color:number,r=0,rotation:V3=[0,0,0],finish:Finish='paint') {
    const geo=r?new RoundedBoxGeometry(...size,1,Math.min(r,...size.map(n=>n/2))):new T.BoxGeometry(...size)
    this.shape(p,geo,color,pos,rotation,finish)
  }
  cylinder(p:T.Object3D,pos:V3,r:number,h:number,color:number,rotation:V3=[0,0,0],top=r,finish:Finish='paint',sides=24) {
    this.shape(p,new T.CylinderGeometry(top,r,h,sides),color,pos,rotation,finish)
  }
  ball(p:T.Object3D,pos:V3,size:V3,color:number,faceted=false,finish:Finish='paint') {
    const geo=faceted?new T.DodecahedronGeometry(1,0):new T.SphereGeometry(1,24,16)
    this.shape(p,geo.scale(...size),color,pos,[0,0,0],finish)
  }
  rod(p:T.Object3D,a:V3,b:V3,r:number,color:number,finish:Finish='paint') {
    const start=new T.Vector3(...a),end=new T.Vector3(...b)
    const length=end.distanceTo(start)
    if(length<.0001)return
    const q=new T.Quaternion().setFromUnitVectors(new T.Vector3(0,1,0),end.clone().sub(start).normalize())
    this.shape(p,new T.CylinderGeometry(r,r,length,10).applyQuaternion(q),color,start.lerp(end,.5).toArray(),[0,0,0],finish)
  }
  tube(p:T.Object3D,points:V3[],r:number,color:number,finish:Finish='paint',loop=false) {
    const path=new T.CatmullRomCurve3(points.map(v=>new T.Vector3(...v)),loop)
    this.shape(p,new T.TubeGeometry(path,Math.max(24,points.length*5),r,8,loop),color,[0,0,0],[0,0,0],finish)
  }
  ring(p:T.Object3D,pos:V3,r:number,t:number,color:number,rotation:V3=[Math.PI/2,0,0],finish:Finish='metal') {
    this.shape(p,new T.TorusGeometry(r,t,8,80),color,pos,rotation,finish)
  }
  finish() {
    for(const [part,bucket] of this.buckets)for(const [key,geometries] of bucket) {
      const geometry=mergeGeometries(geometries)
      geometries.forEach(g=>g.dispose())
      if(!geometry)throw new Error('展台几何合并失败')
      let material=this.finishes.get(key)
      if(!material) {
        material=new T.MeshStandardMaterial({
          vertexColors:true,side:T.DoubleSide,
          roughness:key==='satin'?.3:key==='metal'?.32:.72,
          metalness:key==='metal'?.46:.02,
          emissive:key==='lamp'?0xffb244:0,emissiveIntensity:key==='lamp'?.85:0,
        })
        this.finishes.set(key,material)
      }
      const mesh=new T.Mesh(geometry,material)
      mesh.castShadow=true
      mesh.receiveShadow=true
      part.add(mesh)
    }
    this.buckets.clear()
    return this
  }
  dispose() {
    this.root.traverse(item=>{if(item instanceof T.Mesh)item.geometry.dispose()})
    this.finishes.forEach(m=>m.dispose())
    this.root.clear()
    this.anchors.clear()
    this.animated.length=0
  }
}
