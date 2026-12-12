import * as THREE from 'three'

export interface IndoorFlameBounds {width:number;depth:number;height:number}

/** Camera-facing instanced particles: two draw calls, simulation-clock driven, deterministic on replay. */
export class FireEffects {
  readonly group=new THREE.Group()
  private indoor = {value:0}
  private clock = {value:0}
  private flame: THREE.InstancedMesh
  private smoke: THREE.InstancedMesh
  private transform=new THREE.Object3D()
  private color=new THREE.Color()
  constructor() {
    const geometry=new THREE.PlaneGeometry(1,1)
    const makeMaterial=(fire:boolean)=>new THREE.ShaderMaterial({
      transparent:true,depthWrite:false,side:THREE.DoubleSide,blending:THREE.NormalBlending,
      forceSinglePass:true,
      uniforms:{uIndoor:this.indoor,uTime:this.clock,uFire:{value:fire?1:0}},
      vertexShader:`varying vec2 vUv; varying vec3 vColor;
        void main(){ vUv=uv; vColor=instanceColor; gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.0); }`,
      fragmentShader:`uniform float uFire,uIndoor,uTime; varying vec2 vUv; varying vec3 vColor;
        float noise(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
        float smoothNoise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);return mix(mix(noise(i),noise(i+vec2(1,0)),f.x),mix(noise(i+vec2(0,1)),noise(i+vec2(1,1)),f.x),f.y);}
        void main(){
          vec2 p=(vUv-.5)*2.0;
          if(uIndoor>.5){
            // One instanced batch, with a hot base and a cooler, tapering tip.
            float h=vUv.y;
            vec2 flow=vec2(vUv.x*3.+vColor.g*7.,h*4.-uTime*3.1);
            float noiseValue=smoothNoise(flow)*.7+smoothNoise(flow*2.35)*.3;
            float width=(1.-h)*.83+.09;
            float axis=p.x+.85*h*(noiseValue-.5)+.16*sin(h*7.+vColor.g*9.+uTime*4.)*h;
            float heat=(1.-smoothstep(.10,.98,abs(axis)/width))*(1.-smoothstep(.52,1.,h+.38*(noiseValue-.5)));
            float a=heat*smoothstep(.0,.12,h);
            vec3 rgb=mix(vec3(3.7,.095,.005),vec3(10.,2.9,.19),heat*(1.-h));
            rgb+=vec3(6.,4.,1.35)*smoothstep(.58,.94,heat*(1.-h));
            gl_FragColor=vec4(rgb,a*.83);
          }else{
          float n=smoothNoise(vUv*7.0)*.55+smoothNoise(vUv*17.0)*.25;
          if(uFire>.5){
            p.x+=.48*(n-.38)*vUv.y;
            p.x/=max(.12,1.0-vUv.y*.73);
          }
          float edge=1.0-smoothstep(.13,1.0,length(p)+n*.33);
          float alpha=edge*(uFire>.5 ? .36*smoothstep(.14,.62,n) : .16);
          if(alpha<.005)discard;
          vec3 tint=mix(vec3(1.,.23,.08),vec3(1.46,1.28,.95),edge);
          gl_FragColor=vec4(uFire>.5 ? vColor*tint : vColor,alpha);
          }
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`
    })
    this.flame=new THREE.InstancedMesh(geometry,makeMaterial(true),64)
    this.smoke=new THREE.InstancedMesh(geometry,makeMaterial(false),88)
    for(const mesh of [this.flame,this.smoke]) { mesh.frustumCulled=false;mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage); for(let i=0;i<mesh.count;i++)mesh.setColorAt(i,new THREE.Color(1,1,1)); this.group.add(mesh) }
  }
  update(seconds:number,intensity:number,radius:number,wind:string,camera:THREE.Camera,quality:number,indoor=false,bounds:IndoorFlameBounds={width:.5,depth:.5,height:1.2}) {
    const strength=THREE.MathUtils.clamp(intensity/100,0,1)
    this.group.visible=strength>0
    this.indoor.value=indoor?1:0
    this.clock.value=seconds%1024
    if (!this.group.visible) return
    const direction=new THREE.Vector3(wind.includes('东')?-1:wind.includes('西')?1:.2,0,wind.includes('北')?1:wind.includes('南')?-1:.1).normalize()
    const facing=camera.getWorldDirection(new THREE.Vector3())
    const indoorFacing=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,1,0),Math.atan2(facing.x,facing.z))
    for(const [mesh,isFlame,max] of [[this.flame,true,64],[this.smoke,false,88]] as const) {
      mesh.visible=isFlame||!indoor
      if (!mesh.visible) continue
      mesh.count=indoor ? Math.round(7+8*quality) : Math.max(1,Math.min(max,Math.round(max*quality)))
      for(let i=0;i<mesh.count;i++) {
        const phase=(seconds*(isFlame?.4:.095)+i*.61803398875)%1
        // Independent azimuth and age prevent a diagonal string of identical sparks.
        const angle=i*1.7982+.42*Math.sin(i*7.1+phase*4)
        const spread=isFlame?(.18+.55*(i*13%23)/23)*(1-.68*phase):1.1+phase*Math.min(7,radius*.12)
        const drift=isFlame?phase*.3:phase*phase*(3+radius*.18)
        if(indoor&&isFlame){
          const half=Math.min(.215,bounds.width/2,bounds.depth/2)
          const size=half*(.65+.6*(1-phase))
          const limit=Math.min(bounds.height,.94)
          const height=limit*(.35+.63*strength)*(.64+.36*Math.sin(angle+seconds*2.7)**2)
          const spread=(half-size/2)*.85
          const rise=Math.min(limit-height,phase*phase*.13*limit)
          this.transform.position.set(Math.sin(angle)*spread,height/2+rise,Math.cos(angle)*spread)
          this.transform.quaternion.copy(indoorFacing)
          this.transform.scale.set(size,height,1)
        }else{
          this.transform.position.set(Math.sin(angle)*spread+direction.x*drift,(isFlame?.63:1.75)+phase*(isFlame?1.5+strength*2.4:12+strength*9),Math.cos(angle)*spread+direction.z*drift)
          this.transform.quaternion.copy(camera.quaternion)
          const size=isFlame?(1-phase)*(.52+strength*.83):1.4+phase*(3+radius*.08)
          this.transform.scale.set(size,isFlame?size*1.8:size,1)
        }
        this.transform.updateMatrix();mesh.setMatrixAt(i,this.transform.matrix)
        if(isFlame)this.color.setRGB(4.2, .038+(1-phase)*.48, .002+(1-phase)*.018)
        else this.color.setRGB(.035+phase*.065,.041+phase*.065,.043+phase*.065)
        mesh.setColorAt(i,this.color)
      }
      mesh.instanceMatrix.needsUpdate=true;mesh.instanceColor!.needsUpdate=true
    }
  }
}
