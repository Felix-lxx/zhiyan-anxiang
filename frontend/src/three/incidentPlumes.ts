import * as T from 'three'
import { emitterAttributes,flameVertex,flameFragment,turbulence } from './fireVolume'

export type Emitter = {
  at:number; position:T.Vector3; size:number; heat:number
  mode:'flame'|'burst'|'dust'|'arc'|'asphalt'
  radius?:number;consumed?:number;key?:string
}

const common = emitterAttributes+`
uniform vec2 wind;
varying vec2 tex;
varying vec4 tint;
const float tau=6.283185307;
float noise1(float s){return fract(sin(s*137.31+7.23)*1327.713);}
void main(){
  float index=state.x;
  float mode=state.y;
  float age=max(0.,seconds-state.z);
  float strength=state.w;
  float seed=index+history.z*29.31;
  float radius=mix(history.x,area.x,blend);
  float phase=fract(noise1(seed)*.91+index*.618034);
  float angle=2.39996*index+history.z*6.28;
  vec2 radial=vec2(cos(angle),sin(angle));
  float blast=(mode==1.)?pow(clamp(1.-age/1.3,0.,1.),2.):0.;
  float size=mix(previous.w,origin.w,blend);
  vec3 centre=mix(previous.xyz,origin.xyz,blend);
  tex=uv;
  tint=vec4(1.);
`

// Each smoke parcel has its own lift, diffusion, azimuth and lifetime. Rotating
// the camera preserves the volume and occlusion against walls and roofs.
const smoke = common+`
  float a=fract(phase+seconds*(.153+.056*noise1(seed+2.)));
  float drift=pow(a,1.4);
  float span=(.47+a*.91)*(size+.42*radius)*(.9+.42*noise1(seed+1.));
  vec2 shift=radial*(size*(.06+.25*a)+radius*.48)+wind*size*(.08+1.94*drift);
  centre.y+=size*(.44+a*2.18);
  float ignition=1.-smoothstep(.05,.48,a);
  tint=vec4(vec3(.115+.31*a)+vec3(.29,.066,.013)*ignition,
    (.34+.37*strength)*smoothstep(.0,.085,a)*(1.-smoothstep(.47,1.,a))
    *(1.-smoothstep(.05,.21,a-age*.22)));
  if(mode==2.){
    float u=max(0.,age-.22);
    float speed=.37+.61*noise1(seed+1.);
    shift=radial*size*(.14+speed*sqrt(clamp(u/1.8,0.,1.)))+wind*.36*u;
    centre.y=origin.y+.5+u*(.31+.6*phase);
    span=size*(.16+.72*sqrt(min(u*.5,1.6)))*(.76+phase*.45);
    tint=vec4(.87,.74,.61,.62*smoothstep(0.,.35,u)*(1.-smoothstep(.96,5.6,u)));
  }else if(mode==1.){
    shift+=radial*size*blast*.57;
    centre.y+=size*blast*phase;
    span*=1.+blast;
  }else if(mode==4.){
    tint.a*=.38*(1.-smoothstep(6.,27.,age));
  }
  centre.xz+=shift;
  vec4 cameraPos=viewMatrix*vec4(centre,1.);
  float theta=angle+.52*a;
  cameraPos.xy+=mat2(cos(theta),sin(theta),-sin(theta),cos(theta))*position.xy*span;
  gl_Position=projectionMatrix*cameraPos;
}`
const smokeFragment = `
uniform sampler2D base;
varying vec2 tex;
varying vec4 tint;
void main(){
  vec4 soot=texture2D(base,tex);
  float coverage=(1.-smoothstep(.31,.5,length(tex-.5)))*soot.a*tint.a;
  if(coverage<.004)discard;
  gl_FragColor=vec4((.022+soot.rgb*.73)*tint.rgb,coverage);
  #include <colorspace_fragment>
}`

const ember = common+`
  float p=fract(seconds*.81+phase);
  float speed=.29+.75*noise1(seed+5.);
  vec2 shift=radial*(.76*radius/size+p*.27)+wind*p*p*.54;
  vec3 pos=vec3(shift.x,p*(.62+speed),shift.y)*size*(1.+blast);
  vec2 extent=vec2(.007,.029)*size;
  if(mode==3.){
    p=fract(seconds*1.47+phase)*.68;
    pos=vec3(radial.x*speed*p*1.81,(2.3+speed*1.54)*p-4.905*p*p,radial.y*p*speed*1.81);
    extent=vec2(.018,.082);
    tint=vec4(1.,.754,.468,step(.25,sin(15.*seconds)+.54*sin(41.*seconds))*step(.0,pos.y)*(1.-p));
  }else tint=vec4(1.,.46,.033,smoothstep(.02,.16,p)*(1.-p)*.94);
  vec4 cameraPos=viewMatrix*vec4(centre+pos,1.);
  cameraPos.xy+=extent*position.xy;
  gl_Position=projectionMatrix*cameraPos;
}`
const glow = common+`
  vec3 p=centre+vec3(position.x,0.,position.y)*(size*.98+radius*2.52);
  float spent=mix(history.y,area.y,blend);
  tint=vec4(1.,.163,.017,(.45+.11*sin(9.*seconds+seed)+blast*.4)*(1.-.92*spent));
  gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);
}`
const glowFragment = `
varying vec2 tex;
varying vec4 tint;
void main(){
  float r=length(tex-.5)*2.;
  gl_FragColor=vec4(tint.rgb,tint.a*pow(1.-smoothstep(.02,1.,r),2.));
  #include <colorspace_fragment>
}`

const modes = ['flame','burst','dust','arc','asphalt'] as const

/** Four batches for every source in an arena. Buffer writes occur at exercise
 * updates only. The GPU interpolates between server ticks, including replay. */
export class IncidentPlumes {
  readonly layer=new T.Group()
  private clock={value:0}
  private blend={value:1}
  private tick=Number.NaN
  private prior=new Map<string,Emitter>()
  private current=new Map<string,Emitter>()
  private wind={value:new T.Vector2()}
  private streams:Array<(sources:Emitter[])=>void>=[]
  private maps:T.Texture[]=[]
  private field=turbulence()
  private closed=false
  constructor(changed:()=>void){
    this.layer.name='incident-atmosphere'
    const load=(name:string)=>{
      const map=new T.TextureLoader().load(import.meta.env.BASE_URL+'assets/incidents/'+name+'.png',
        ()=>{if(!this.closed)changed()})
      map.colorSpace=T.SRGBColorSpace
      this.maps.push(map)
      return map
    }
    this.batch(new T.BoxGeometry(2,1,2).translate(0,.5,0),flameVertex,flameFragment,load('fire'),1,['flame','burst'],10)
    this.batch(new T.PlaneGeometry(),smoke,smokeFragment,load('smoke'),17,['flame','burst','dust','asphalt'],11)
    this.batch(new T.PlaneGeometry(),ember,glowFragment,null,27,['flame','burst','arc'],12)
    this.batch(new T.PlaneGeometry(),glow,glowFragment,null,1,['flame','burst','arc'],8)
  }
  private batch(original:T.BufferGeometry,vertexShader:string,fragmentShader:string,map:T.Texture|null,
    copies:number,kinds:Emitter['mode'][],order:number){
    const create=()=>{
      const geo=new T.InstancedBufferGeometry()
      geo.setIndex(original.index)
      for(const [name,attr] of Object.entries(original.attributes))geo.setAttribute(name,attr)
      return geo
    }
    const mat=new T.ShaderMaterial({uniforms:{base:{value:map},field:{value:this.field},seconds:this.clock,wind:this.wind,blend:this.blend},
      vertexShader,fragmentShader,side:vertexShader===flameVertex?T.FrontSide:T.DoubleSide,transparent:true,depthWrite:false,toneMapped:false,
      blending:map?T.NormalBlending:T.AdditiveBlending})
    mat.forceSinglePass=true
    const mesh=new T.Mesh(create(),mat)
    mesh.frustumCulled=false;mesh.renderOrder=order;mesh.visible=false
    this.layer.add(mesh)
    let positions:T.InstancedBufferAttribute,states:T.InstancedBufferAttribute,areas:T.InstancedBufferAttribute
    let previous:T.InstancedBufferAttribute,history:T.InstancedBufferAttribute
    this.streams.push(emitters=>{
      const sources=emitters.filter(s=>kinds.includes(s.mode))
      const n=sources.length*copies
      mesh.visible=!!n
      if(!n)return
      if(!positions||positions.count<n){
        const capacity=Math.max(n*2,8*copies)
        mesh.geometry.dispose()
        mesh.geometry=create()
        positions=new T.InstancedBufferAttribute(new Float32Array(capacity*4),4)
        states=new T.InstancedBufferAttribute(new Float32Array(capacity*4),4)
        areas=new T.InstancedBufferAttribute(new Float32Array(capacity*2),2)
        previous=new T.InstancedBufferAttribute(new Float32Array(capacity*4),4)
        history=new T.InstancedBufferAttribute(new Float32Array(capacity*3),3)
        mesh.geometry.setAttribute('previous',previous)
        mesh.geometry.setAttribute('history',history)
        mesh.geometry.setAttribute('area',areas)
        mesh.geometry.setAttribute('origin',positions)
        mesh.geometry.setAttribute('state',states)
      }
      mesh.geometry.instanceCount=n
      let i=0
      for(const source of sources){
        const {x,y,z}=source.position
        const prior=(source.key&&this.prior.get(source.key))||source
        const seed=source.key??source.mode+x+','+z
        let hash=7
        for(let j=0;j<seed.length;j++)hash=(Math.imul(hash,31)+seed.charCodeAt(j))>>>0
        for(let k=0;k<copies;k++,i++){
          previous.setXYZW(i,prior.position.x,prior.position.y,prior.position.z,prior.size)
          history.setXYZ(i,prior.radius??0,prior.consumed??0,(hash%65521)/65521)
          positions.setXYZW(i,x,y,z,source.size)
          areas.setXY(i,source.radius??0,source.consumed??0)
          states.setXYZW(i,k,modes.indexOf(source.mode),source.at,source.heat)
        }
      }
      positions.needsUpdate=true;states.needsUpdate=true;areas.needsUpdate=true
      previous.needsUpdate=true;history.needsUpdate=true
    })
  }
  sync(sources:Emitter[],wind:string,time:number){
    if(time!==this.tick){
      this.prior=time===this.tick+1?this.current:new Map()
      this.tick=time
    }
    this.current=new Map(sources.flatMap(s=>s.key?[[s.key,s]]:[]))
    this.wind.value.set(wind.includes('东')?-1:wind.includes('西')?1:0,
      wind.includes('北')?1:wind.includes('南')?-1:0)
    if(this.wind.value.lengthSq())this.wind.value.normalize()
    else this.wind.value.set(.34,-.24)
    this.streams.forEach(update=>update(sources))
  }
  step(t:number,animate:boolean){
    this.clock.value=t
    this.blend.value=animate?T.MathUtils.clamp((t-this.tick+.08)/.8,0,1):1
  }
  dispose(){
    this.closed=true;this.layer.removeFromParent()
    for(const layer of this.layer.children)if(layer instanceof T.Mesh){
      layer.geometry.dispose();layer.material.dispose()
    }
    this.field.dispose();this.maps.forEach(t=>t.dispose())
  }
}
