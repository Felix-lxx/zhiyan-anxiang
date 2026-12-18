import * as THREE from 'three'
import type { PointM, SurveyProjection } from '../domain/patrol'

export class PatrolCoverage {
  readonly group = new THREE.Group()
  private sampleKey=''
  private readonly surface=new THREE.MeshBasicMaterial({color:0x42ced3,transparent:true,opacity:.28,side:THREE.DoubleSide,depthWrite:false})
  private readonly envelope=new THREE.LineDashedMaterial({color:0x8be4e3,dashSize:.57,gapSize:.35,transparent:true,opacity:.8})
  private readonly covered=new THREE.MeshBasicMaterial({color:0x57b3a0,transparent:true,opacity:.19,side:THREE.DoubleSide,depthWrite:false})

  update(project:SurveyProjection|undefined, point:(x:number,y:number,h?:number)=>THREE.Vector3){
    const sample=project?.last_sample
    const key=sample?`${sample.sequence}:${project?.covered_m2}:${sample.at}`:''
    if(key===this.sampleKey)return
    this.clear()
    this.sampleKey=key
    if(!sample||!project)return
    const polygon=(sample.visible_polygon_xy_m??[]).map(([x,y])=>new THREE.Vector2(x-50,50-y))
    if(polygon.length>=3){
      const region=new THREE.Mesh(new THREE.ShapeGeometry(new THREE.Shape(polygon)),this.surface)
      region.rotation.x=-Math.PI/2;region.position.y=.043;region.raycast=()=>{}
      this.group.add(region)
    }
    const centre=sample.sensor_xy_m
    const outline=new THREE.Line(new THREE.BufferGeometry().setFromPoints(Array.from({length:97},(_,i)=>{
      const angle=(sample.heading_deg-sample.fov_deg/2+i*sample.fov_deg/96)*Math.PI/180
      return point(centre[0]+sample.radius_m*Math.cos(angle),centre[1]+sample.radius_m*Math.sin(angle),.066)
    })),this.envelope)
    outline.computeLineDistances();outline.raycast=()=>{};this.group.add(outline)
    const positions:number[]=[]
    const width=project.bounds_m[0]
    function corners(x:number,y:number,length:number){
      const coords:PointM[]=[[x,y],[x+length,y],[x+length,y+1],[x,y],[x+length,y+1],[x,y+1]]
      for(const [px,py] of coords)positions.push(...point(px,py,.036).toArray())
    }
    for(const [start,count] of project.coverage){
      for(let index=start,rest=count;rest>0;){
        const length=Math.min(rest,width-index%width)
        corners(index%width,Math.floor(index/width),length);index+=length;rest-=length
      }
    }
    const ground=new THREE.BufferGeometry()
    ground.setAttribute('position',new THREE.Float32BufferAttribute(positions,3))
    const mesh=new THREE.Mesh(ground,this.covered)
    mesh.raycast=()=>{};this.group.add(mesh)
  }

  private clear(){
    for(const item of this.group.children)if(item instanceof THREE.Mesh||item instanceof THREE.Line)item.geometry.dispose()
    this.group.clear()
  }

  dispose(){
    this.clear();this.group.removeFromParent();this.surface.dispose();this.envelope.dispose();this.covered.dispose()
  }
}
