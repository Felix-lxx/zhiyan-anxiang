import * as THREE from 'three'
import type { Obstacle, PointM, SurveyProjection, SurveyVehicle } from '../domain/patrol'

type Point = (x:number,y:number,h?:number)=>THREE.Vector3
type Fan = { car:SurveyVehicle; root:THREE.Group; visible:THREE.Mesh; blind:THREE.Mesh; sweep:THREE.Line; radius:number; fov:number; heading:number; walls:Obstacle[]; moving:Map<string,Obstacle> }
const rad=Math.PI/180
const segments=128

/** Slab intersection at mast height, with closed faces and tangencies, as on the server. */
export function rangeToObstacle(origin:PointM,dx:number,dy:number,radius:number,walls:Obstacle[]){
  let nearest=radius
  for(const wall of walls){
    if(wall.height<1.2)continue
    let start=0,end=nearest
    if(Math.abs(dx)<1e-9){if(origin[0]<wall.left||origin[0]>wall.right)continue}
    else {
      const a=(wall.left-origin[0])/dx,b=(wall.right-origin[0])/dx
      start=Math.max(start,Math.min(a,b));end=Math.min(end,Math.max(a,b))
    }
    if(start>end+1e-8)continue
    if(Math.abs(dy)<1e-9){if(origin[1]<wall.top||origin[1]>wall.bottom)continue}
    else {
      const a=(wall.top-origin[1])/dy,b=(wall.bottom-origin[1])/dy
      start=Math.max(start,Math.min(a,b));end=Math.min(end,Math.max(a,b))
    }
    if(start<=end+1e-8)nearest=Math.min(nearest,start)
  }
  return nearest
}

function surface(color:number,opacity:number) {
  return new THREE.MeshBasicMaterial({color,transparent:true,opacity,side:THREE.DoubleSide,depthWrite:false,toneMapped:false})
}
// Metre-space patterns stay attached to the antenna. Only the already
// clipped triangles are shaded, so the sweep cannot shine through walls.
function radar(kind:'visibility'|'occlusion'){
  return new THREE.ShaderMaterial({
    transparent:true,depthWrite:false,side:THREE.DoubleSide,forceSinglePass:true,toneMapped:false,
    uniforms:{radius:{value:12},sweep:{value:0},running:{value:0},full:{value:0},
      baseOpacity:{value:kind==='visibility'?.088:.07}},
    vertexShader:`
      varying vec2 ground;
      void main(){
        ground=position.xz;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }
    `,
    fragmentShader:`
      varying vec2 ground;
      uniform float radius, sweep, running, full, baseOpacity;
      void main(){
        float r=length(ground)/radius;
        float aa=clamp(fwidth(r),.001,.06);
        float arc=1.-smoothstep(.002,.002+aa,abs(fract(r*3.+.5)-.5)/3.);
        float rim=smoothstep(.91,.997,r);
        vec3 c;
        float alpha;
        #ifdef BLIND
          float hatch=dot(ground,vec2(.83,-.56))/.75;
          float clarity=1.-smoothstep(.1,.62,fwidth(hatch));
          float pattern=1.-smoothstep(.04,.05+min(.4,fwidth(hatch)),abs(fract(hatch)-.5));
          c=vec3(.53,.59,.63);
          alpha=baseOpacity+.15*clarity*pattern+.085*rim;
        #else
          float phi=atan(ground.y,ground.x);
          float delta=sweep-phi;
          if(full>.5)delta=mod(delta+6.28318530718,6.28318530718);
          float tail=step(0.,delta)*pow(1.-smoothstep(0.,.92,delta),2.)*running;
          float glow=exp(-abs(delta)*28.)*running;
          float segment=step(.38,fract(phi*7.63944+.5));
          c=mix(vec3(.03,.79,.45),vec3(.38,1.,.83),.12+.45*tail+.4*glow);
          alpha=baseOpacity*(.24+.76*r)+.15*arc*segment+.095*rim+.30*tail+.25*glow;
        #endif
        gl_FragColor=vec4(c,alpha*smoothstep(.015,.16,r));
        #include <colorspace_fragment>
      }
    `,defines:kind==='occlusion'?{BLIND:1}:{}
  })
}
function stroke(color:number,opacity=1){
  return new THREE.LineBasicMaterial({color,transparent:true,opacity,depthWrite:false,toneMapped:false})
}
function buffer(count:number){
  const geo=new THREE.BufferGeometry()
  geo.setAttribute('position',new THREE.BufferAttribute(new Float32Array(count*3),3).setUsage(THREE.DynamicDrawUsage))
  return geo
}

export class PatrolCoverage {
  readonly group=new THREE.Group()
  private fans:Fan[]=[]
  private key=''
  private materials={
    blue:surface(0x438ddd,.032),green:radar('visibility'),gray:radar('occlusion'),
    zone:stroke(0x80beff,.75),ticks:stroke(0xb9e3ff,.84),scan:stroke(0xaaffdc,.88),trace:stroke(0x71dfcf,.85),
    sample:surface(0x9cdeff,.94),confirm:surface(0xff5347,.92),target:surface(0xffc757,.9),
    ray:stroke(0xffdd65),hit:stroke(0xff5048),occlusion:stroke(0xb5c1cb,.88),
    recent:surface(0x4fcda6,.085),middle:surface(0x32bfaf,.068),old:surface(0x398ab4,.055)
  }
  private point:Point=(x,y)=>new THREE.Vector3(x-50,0,y-50)
  private ground(p:PointM,h:number){
    const v=this.point(p[0],p[1]);v.y=h;return v
  }
  private line(points:THREE.Vector3[],material:THREE.LineBasicMaterial,name=''){
    const line=new THREE.Line(new THREE.BufferGeometry().setFromPoints(points),material)
    line.name=name;this.group.add(line);return line
  }
  private pin(xy:PointM,r:number,material:THREE.MeshBasicMaterial,h=.12){
    const ring=new THREE.Mesh(new THREE.RingGeometry(r*.68,r,32),material)
    ring.rotation.x=-Math.PI/2;ring.position.copy(this.ground(xy,h));this.group.add(ring)
  }
  update(project:SurveyProjection|undefined,point:Point,at=0){
    const cars:SurveyVehicle[]=project?.vehicles??(project?[{...project,robot_id:'R-01'}]:[])
    const key=project?JSON.stringify([at,project.state,project.covered_m2,project.radius_m,project.fov_deg,
      project.sensor_active,project.target_xy_m,project.hazards?.map(h=>[h.state,h.target_xy_m]),
      cars.map(c=>[c.sensor_xy_m,c.heading_deg,c.route_revision,c.last_sample?.sequence,c.last_sample?.target_xy_m,c.last_sample?.hazard_id])]):''
    if(this.key===key)return
    this.clear();this.key=key;this.point=point
    if(!project)return
    const width=project.bounds_m[0]
    const colors=[this.materials.recent,this.materials.middle,this.materials.old]
    for(const [age,runs] of (project.coverage_age??[project.coverage]).entries()){
      const positions:number[]=[]
      for(const [start,count] of runs)for(let index=start,rest=count;rest>0;){
        const x=index%width,y=Math.floor(index/width),n=Math.min(rest,width-x)
        const coords:PointM[]=[[x,y],[x+n,y],[x+n,y+1],[x,y],[x+n,y+1],[x,y+1]]
        for(const p of coords)positions.push(...this.ground(p,.085).toArray())
        index+=n;rest-=n
      }
      if(!positions.length)continue
      const geo=new THREE.BufferGeometry()
      geo.setAttribute('position',new THREE.Float32BufferAttribute(positions,3))
      this.group.add(new THREE.Mesh(geo,colors[age]!))
    }
    for(const car of cars){
      const sample=car.last_sample
      const route=car.route.filter(frame=>frame.at<=at).map(f=>this.ground(f.xy,.15))
      route.push(this.ground(car.sensor_xy_m,.15))
      if(route.length>1)this.line(route,this.materials.trace,'travel-'+car.robot_id)
      const radius=project.radius_m??sample?.radius_m??0, fov=project.fov_deg??sample?.fov_deg??360
      if(radius && project.sensor_active!==false){
        const root=new THREE.Group();root.name='live-'+car.robot_id
        const visible=new THREE.Mesh(buffer(segments*3),this.materials.green)
        const blind=new THREE.Mesh(buffer(segments*6),this.materials.gray)
        visible.name='visibility-gradient';blind.name='blind-hatching'
        this.materials.green.uniforms.radius!.value=radius
        this.materials.green.uniforms.full!.value=fov>=360?1:0
        this.materials.gray.uniforms.radius!.value=radius
        const sweep=new THREE.Line(buffer(2),this.materials.scan)
        sweep.name='scan-leading-edge'
        const marks:THREE.Vector3[]=[]
        const steps=Math.max(4,Math.round(fov/5))
        for(let i=0;i<=steps;i++){
          if(fov===360&&i===steps)continue
          const a=rad*fov*(i/steps-.5)
          const tick=i%9===0?.064:i%3===0?.038:.018
          for(const length of [radius*(1-tick),radius])marks.push(new THREE.Vector3(Math.cos(a)*length,.105,Math.sin(a)*length))
        }
        const scale=new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(marks),this.materials.ticks)
        scale.name='range-graduations'
        const arc=Array.from({length:segments+1},(_,i)=>{
          const a=rad*fov*(i/segments-.5)
          return new THREE.Vector3(Math.cos(a)*radius,.096,Math.sin(a)*radius)
        })
        const outline=new THREE.Line(new THREE.BufferGeometry().setFromPoints(fov===360?arc:[new THREE.Vector3(0,.096,0),...arc,new THREE.Vector3(0,.096,0)]),this.materials.zone)
        const zone=new THREE.Mesh(new THREE.CircleGeometry(radius,segments,-fov*rad/2,rad*fov),this.materials.blue)
        zone.rotation.x=Math.PI/2;zone.position.y=.092
        for(const obj of [visible,blind,sweep])obj.frustumCulled=false
        root.add(zone,visible,blind,outline,scale,sweep)
        this.group.add(root)
        const walls=[...(project.solids??[])]
        const moving=new Map<string,Obstacle>()
        if(project.vehicle_occlusion)for(const other of cars)if(other!==car){
          const [x,y]=other.sensor_xy_m
          const wall={left:x-.65,right:x+.65,top:y-.65,bottom:y+.65,height:1.45}
          moving.set(other.robot_id,wall)
          walls.push(wall)
        }
        const fan={car,root,visible,blind,sweep,radius,fov,heading:car.heading_deg*rad,walls,moving}
        this.fans.push(fan)
        this.place(fan,this.ground(car.sensor_xy_m,0),fan.heading)
      }
      if(sample){
        this.pin(sample.sensor_xy_m,.62,this.materials.sample,.16)
        const target=sample.target_xy_m,stop=sample.first_intersection_xy_m
        if(target&&(sample.reason==='hit'||sample.reason==='occluded')){
          const confirmed=sample.consecutive_hits!=null&&sample.consecutive_hits>=sample.required_hits
          const end=stop??target
          this.line([this.ground(sample.sensor_xy_m,1.2),this.ground(end,1.1)],
            stop||sample.reason!=='hit'?this.materials.occlusion:confirmed?this.materials.hit:this.materials.ray,'evidence-'+car.robot_id)
          if(stop){
            this.pin(stop,.44,this.materials.target,.17)
            const marker=new THREE.Mesh(new THREE.SphereGeometry(.18,12,8),this.materials.target)
            marker.position.copy(this.ground(stop,1.1));this.group.add(marker)
          }
        }
      }
    }
    for(const h of project.hazards??[project])if(h.target_xy_m){
      const mat=['detected','ignited'].includes(h.state)?this.materials.confirm:this.materials.target
      this.pin(h.target_xy_m,1.08,mat,.185)
      const beacon=new THREE.Mesh(new THREE.OctahedronGeometry(.38),mat)
      beacon.position.copy(this.ground(h.target_xy_m,1.45));this.group.add(beacon)
    }
    this.group.traverse(item=>{item.raycast=()=>{}})
  }
  private place(fan:Fan,position:THREE.Vector3,heading:number){
    const {root,radius,fov,walls}=fan
    root.position.copy(position);root.position.y=0;root.rotation.y=-heading;fan.heading=heading
    const origin:PointM=[position.x+50,position.z+50]
    const visible=fan.visible.geometry.getAttribute('position'),blind=fan.blind.geometry.getAttribute('position')
    let lastX=0,lastZ=0,outerX=0,outerZ=0
    for(let i=0;i<=segments;i++){
      const a=rad*fov*(i/segments-.5),dx=Math.cos(a),dz=Math.sin(a)
      const length=rangeToObstacle(origin,Math.cos(heading+a),Math.sin(heading+a),radius,walls)
      const x=dx*length,z=dz*length
      if(i){
        const k=(i-1)*3
        visible.setXYZ(k,0,.11,0);visible.setXYZ(k+1,lastX,.11,lastZ);visible.setXYZ(k+2,x,.11,z)
        blind.setXYZ(2*k,lastX,.107,lastZ);blind.setXYZ(2*k+1,outerX,.107,outerZ);blind.setXYZ(2*k+2,x,.107,z)
        blind.setXYZ(2*k+3,x,.107,z);blind.setXYZ(2*k+4,outerX,.107,outerZ);blind.setXYZ(2*k+5,dx*radius,.107,dz*radius)
      }
      lastX=x;lastZ=z;outerX=dx*radius;outerZ=dz*radius
    }
    visible.needsUpdate=blind.needsUpdate=true
  }
  step(time:number,active:boolean,actors?:Map<string,THREE.Group>){
    for(const fan of this.fans){
      const actor=actors?.get(fan.car.robot_id)
      let dirty=false
      for(const [id,wall] of fan.moving){
        const p=actors?.get(id)?.position
        if(!p)continue
        const x=p.x+50,y=p.z+50
        if(Math.abs(wall.left-x+.65)<1e-6&&Math.abs(wall.top-y+.65)<1e-6)continue
        wall.left=x-.65;wall.right=x+.65;wall.top=y-.65;wall.bottom=y+.65;dirty=true
      }
      if(actor){
        const heading=-actor.rotation.y-Math.PI/2
        if(dirty||actor.position.distanceToSquared(fan.root.position)>1e-8||Math.abs(heading-fan.heading)>1e-6)
          this.place(fan,actor.position,heading)
      }
      const a=(active?time*.36%1-.5:0)*fan.fov*rad
      this.materials.green.uniforms.sweep!.value=a
      this.materials.green.uniforms.running!.value=active?1:0
      fan.sweep.visible=active
      const x=fan.root.position.x+50,y=fan.root.position.z+50
      const length=rangeToObstacle([x,y],Math.cos(fan.heading+a),Math.sin(fan.heading+a),fan.radius,fan.walls)
      const line=fan.sweep.geometry.getAttribute('position')
      line.setXYZ(0,0,.14,0);line.setXYZ(1,Math.cos(a)*length,.14,Math.sin(a)*length);line.needsUpdate=true
    }
  }
  private clear(){
    this.group.traverse(item=>{if(item instanceof THREE.Mesh||item instanceof THREE.Line)item.geometry.dispose()})
    this.group.clear();this.fans=[]
  }
  dispose(){
    this.clear();this.group.removeFromParent();Object.values(this.materials).forEach(m=>m.dispose());this.key=''
  }
}
