import * as T from 'three'

// The parked GLB has its outriggers stowed at 19 s. Frame 1914 at 60 fps
// is the full-height demonstration pose. Play only this part of the clip.
const PARKED = 19
const DEPLOYED = 31.9

export class LadderControl {
  time = PARKED
  private target = PARKED

  get status() {
    if (this.time < this.target) return 'extending'
    if (this.time > this.target) return 'retracting'
    return this.time === PARKED ? 'stowed' : 'extended'
  }
  toggle(instant: boolean) {
    this.target = this.target === PARKED ? DEPLOYED : PARKED
    if (instant) this.time = this.target
  }
  step(dt: number) {
    if (this.time === this.target) return false
    const amount = Math.max(0, dt) * 2.35
    this.time = this.time < this.target
      ? Math.min(this.time + amount, this.target) : Math.max(this.time - amount, this.target)
    return true
  }
}

/** A single burst from the patrol sensor. The origin stays at the emission
 * point, so the moving vehicle never drags a previous wave down the street. */
export class RadarPulse {
  private age = 0
  private reduced = false
  private readonly time = {value: 0}
  private readonly material = new T.ShaderMaterial({
    transparent: true, depthWrite: false, depthTest: true, side: T.DoubleSide,
    toneMapped: false,
    uniforms: {phase: this.time},
    vertexShader: `
      varying vec2 plane;
      void main() {
        plane=position.xy;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }
    `,
    fragmentShader: `
      varying vec2 plane;
      uniform float phase;
      float band(float d, float w) {
        return 1.0-smoothstep(w,w+max(fwidth(d),.014),abs(d));
      }
      void main(){
        float d=length(plane);
        float angle=atan(plane.y,plane.x);
        float edge=phase*11.5+.12;
        float fade=(1.-smoothstep(.63,1.,phase))*smoothstep(0.,.05,phase);
        float inside=1.-smoothstep(edge-.04,edge+.03,d);
        float tail=max(0.,edge-d);
        float arc=mod(phase*9.4-angle+6.283185,6.283185);
        float sweep=exp(-arc*2.4)*inside;
        float ticks=step(.72,cos(angle*60.))*band(d-edge+.23,.11);
        float bands=band(d-edge,.048)+.68*band(d-edge+1.68,.032)+.45*band(d-edge+3.36,.026);
        float energy=inside*(.06+.34*exp(-tail*2.))+.45*sweep;
        float a=(energy+bands+.68*ticks)*fade;
        if(a<.003)discard;
        gl_FragColor=vec4(mix(vec3(.018,.77,.48),vec3(.64,1.,.86),min(1.,bands+sweep)),min(1.,a));
        #include <colorspace_fragment>
      }
    `,
  })
  private readonly disk = new T.Mesh(new T.PlaneGeometry(24,24),this.material)
  private readonly ringMaterial = new T.MeshBasicMaterial({
    color:0x8fffd5, depthWrite:false, transparent:true, toneMapped:false, side:T.DoubleSide,
  })
  private readonly ring = new T.Mesh(new T.RingGeometry(.972,1,96),this.ringMaterial)
  readonly group = new T.Group()

  constructor() {
    this.group.name='巡逻车 · 探测波'
    this.group.visible=false
    this.disk.rotation.x=this.ring.rotation.x=-Math.PI/2
    this.disk.renderOrder=3
    this.ring.renderOrder=4
    this.group.add(this.disk,this.ring)
  }

  start(origin:T.Vector3, reduced:boolean) {
    this.age=0
    this.reduced=reduced
    this.group.visible=true
    this.group.position.set(origin.x,.092,origin.z)
    this.ring.position.y=Math.max(.45,origin.y-.092)
    this.step(0)
  }

  step(dt:number) {
    if(!this.group.visible)return false
    this.age+=Math.max(0,dt)
    const t=this.age/2.75
    if(t>=1) this.group.visible=false
    this.time.value=this.reduced ? .48 : 1-(1-t)**1.65
    this.ring.scale.setScalar(this.reduced?1.35:.24+Math.min(1,t*2.4)*2.15)
    this.ringMaterial.opacity=this.reduced ? .65 : Math.max(0,1-t*2.45)
    return true
  }

  dispose(){
    this.group.removeFromParent()
    this.disk.geometry.dispose()
    this.ring.geometry.dispose()
    this.material.dispose()
    this.ringMaterial.dispose()
  }
}
