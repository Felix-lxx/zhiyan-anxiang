import * as THREE from 'three'

// Positions are in scene metres. Parameter u is the fraction of flight time.
// Solve the initial vertical velocity from both endpoints, including elevation.
export function flightTime(from: THREE.Vector3, to: THREE.Vector3) {
  return THREE.MathUtils.clamp(from.distanceTo(to) / 17, .18, 1.75)
}

export function jetPosition(out: THREE.Vector3, start: THREE.Vector3, end: THREE.Vector3, u: number, flight: number) {
  out.lerpVectors(start, end, u)
  out.y += 4.905 * flight * flight * u * (1 - u)
  return out
}

export function jetDirection(out: THREE.Vector3, start: THREE.Vector3, end: THREE.Vector3, u: number, flight: number) {
  out.subVectors(end, start)
  out.y += 4.905 * flight * flight * (1 - 2 * u)
  return out.lengthSq() > 1e-8 ? out.normalize() : out.set(0, -1, 0)
}

const rings = 36, sides = 10, streaks = 176, splashes = 72
const up = new THREE.Vector3(0, 1, 0)
const fract = (v: number) => v - Math.floor(v)
const seed = (i: number) => fract(Math.sin(72.41 * (i + 1)) * 31236.39)

function waterCore() {
  const geometry = new THREE.BufferGeometry()
  const positions = new THREE.BufferAttribute(new Float32Array((rings+1)*(sides+1)*3), 3)
  geometry.setAttribute('position', positions.setUsage(THREE.DynamicDrawUsage))
  const indices: number[] = [], uv: number[] = []
  for (let j=0; j<=rings; j++) for (let i=0; i<=sides; i++) {
    uv.push(i/sides, j/rings)
    if (i===sides || j===rings) continue
    const a = j*(sides+1)+i, b = a+sides+1
    indices.push(a, a+1, b, a+1, b+1, b)
  }
  geometry.setIndex(indices)
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2))
  const material = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.DoubleSide, forceSinglePass: true,
    uniforms: { travel: { value: 0 } },
    vertexShader: `
      varying vec2 vUv;
      void main(){
        vUv=uv;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }`,
    fragmentShader: `
      uniform float travel;
      varying vec2 vUv;
      void main(){
        float u = vUv.y, a = 6.2831853 * vUv.x;
        float flow = (u - travel);
        float stripes = .5 + .5*sin(a*5.+flow*41.+1.8*sin(a*3.-flow*81.));
        float glint = pow(stripes,4.);
        float foam = .5+.5*sin(140.*flow+sin(a*4.+flow*50.)*2.6);
        float breakup = smoothstep(.38,.99,u);
        float density = mix(.76,.065,breakup)*mix(1.,.26+.74*foam,breakup);
        vec3 color = mix(vec3(.37,.63,.78),vec3(.96,1.,1.),.36*foam+.64*glint);
        gl_FragColor = vec4(color,density*(.68+.32*foam)+.20*glint);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  })
  const mesh = new THREE.Mesh(geometry, material)
  mesh.frustumCulled = false
  mesh.name = 'water-pressure-core'
  return mesh
}

// Billboards are just the fine suspended spray, with a soft edge and depth testing.
// The visible stream and larger rebound droplets are real 3D geometry.
function impactMist() {
  const mesh = new THREE.InstancedMesh(new THREE.PlaneGeometry(1,1), new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    vertexShader: `
      varying vec2 offset;
      void main(){
        offset = uv*2.-1.;
        vec4 p = modelViewMatrix * instanceMatrix[3];
        p.xy += position.xy * vec2(instanceMatrix[0].x,instanceMatrix[1].y);
        gl_Position=projectionMatrix*p;
      }`,
    fragmentShader: `
      varying vec2 offset;
      void main(){
        float soft = max(0.,1.-dot(offset,offset));
        gl_FragColor = vec4(.73,.85,.90,.115*soft*soft);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  }), 56)
  mesh.name='water-impact-mist'
  mesh.frustumCulled=false
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
  return mesh
}

/** One allocation per confirmed action. A pose change only updates the buffers. */
export class WaterJet {
  readonly core = waterCore()
  readonly drops = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1, 0),
    new THREE.MeshBasicMaterial({color:0xe0f3f9, transparent:true, opacity:.62, depthWrite:false}),streaks+splashes)
  readonly mist = impactMist()
  private readonly center = new THREE.Vector3()
  private readonly side = new THREE.Vector3()
  private readonly normal = new THREE.Vector3()
  private readonly tangent = new THREE.Vector3()
  private readonly transform = new THREE.Object3D()
  private readonly previousStart = new THREE.Vector3()
  private readonly previousEnd = new THREE.Vector3()
  private previousTime = Number.NaN
  constructor(root: THREE.Group) {
    this.drops.name='water-streaks-and-splash'
    this.drops.frustumCulled=false
    this.drops.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
    root.add(this.core,this.drops,this.mist)
  }

  pose(start: THREE.Vector3, end: THREE.Vector3, time: number) {
    if (this.previousTime===time && start.equals(this.previousStart) && end.equals(this.previousEnd)) return
    this.previousStart.copy(start)
    this.previousEnd.copy(end)
    this.previousTime=time
    const flight = flightTime(start, end), travel = time/flight
    const {center,side,normal,tangent,transform} = this
    side.set(end.z-start.z, 0, start.x-end.x)
    if (side.lengthSq()<1e-6) side.set(1,0,0)
    side.normalize()
    const pos = this.core.geometry.getAttribute('position')
    this.core.material.uniforms.travel!.value = travel % (Math.PI*2)
    for (let j=0; j<=rings; j++) {
      const u = j/rings
      jetPosition(center,start,end,u,flight)
      jetDirection(tangent,start,end,u,flight)
      normal.crossVectors(tangent,side)
      for (let i=0; i<=sides; i++) {
        const a = i/sides * Math.PI*2
        const r = (.044+.085*u*u)*(1+(.025+.18*u)*Math.cos(a*3+52*(u-travel)))
        const dx = r*Math.cos(a), dy = r*Math.sin(a)
        pos.setXYZ(j*(sides+1)+i, center.x+dx*side.x+dy*normal.x,center.y+dy*normal.y,center.z+dx*side.z+dy*normal.z)
      }
    }
    pos.needsUpdate=true
    for(let i=0; i<this.drops.count; i++){
      const random=seed(i), a=i*2.399963
      const size=.006+seed(i+251)*.014
      if (i<streaks) {
        const u = fract(random+travel*(.94+seed(i+137)*.07))
        const radius=(.018+.13*u*u+.29*u**4)*(.22+.78*seed(i+89))
        jetPosition(transform.position,start,end,u,flight)
        jetDirection(tangent,start,end,u,flight)
        normal.crossVectors(tangent,side)
        transform.position.addScaledVector(side,radius*Math.cos(a)).addScaledVector(normal,radius*Math.sin(a))
        transform.scale.set(size,.047+.14*(1-u)*seed(i+47),size)
      } else {
        const duration=.32+seed(i+431)*.52, u=fract(random+time/duration)
        const radius=.28+.82*seed(i+148)
        const dx=radius*Math.cos(a), dz=radius*Math.sin(a), h=4.905*duration*duration
        transform.position.set(end.x+u*dx,end.y+h*u*(1-u),end.z+u*dz)
        tangent.set(dx,h*(1-2*u),dz).normalize()
        transform.scale.set(size*.77,size*(1.2+Math.abs(1-2*u)),size*.77)
      }
      transform.quaternion.setFromUnitVectors(up,tangent)
      transform.updateMatrix()
      this.drops.setMatrixAt(i,transform.matrix)
    }
    this.drops.instanceMatrix.needsUpdate=true
    transform.quaternion.identity()
    for(let i=0; i<this.mist.count; i++){
      const a=i*2.399963
      if (i<28) {
        const u=fract(seed(i)+time*(.65+.45*seed(i+40)))
        const radius=(.15+.9*seed(i+91))*u
        const size=(.32+1.15*u)*Math.sin(u*Math.PI)
        transform.position.set(end.x+radius*Math.cos(a),end.y+(.35+.82*seed(i+39))*u,end.z+radius*Math.sin(a))
        transform.scale.set(size,size*.84,1)
      } else {
        // Fine spray starts to fan out downstream. It travels with the jet.
        const t=fract(seed(i)+travel*(1.6+seed(i+70)*.75)), u=.57+.43*t
        jetPosition(transform.position,start,end,u,flight)
        jetDirection(tangent,start,end,u,flight)
        normal.crossVectors(tangent,side)
        const radius=(.035+.32*t*t)*seed(i+47)
        transform.position.addScaledVector(side,radius*Math.cos(a)).addScaledVector(normal,radius*Math.sin(a))
        const size=(.09+.57*t)*Math.sin(t*Math.PI*.93)
        transform.scale.set(size,size*.95,1)
      }
      transform.updateMatrix()
      this.mist.setMatrixAt(i,transform.matrix)
    }
    this.mist.instanceMatrix.needsUpdate=true
  }
}
