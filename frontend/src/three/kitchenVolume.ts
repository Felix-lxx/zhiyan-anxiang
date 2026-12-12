import * as T from 'three'

// A periodic density field in metres, anchored in the wok. The glTF ribbon
// substitutes are removed during export. The camera can move around the volume.
function turbulence() {
  const bytes = new Uint8Array(64**3)
  let seed = 1994
  for (let i=0;i<bytes.length;i++) {
    seed = Math.imul(seed,1664525)+1013904223 | 0
    bytes[i] = seed >>> 24
  }
  const tex = new T.Data3DTexture(bytes,64,64,64)
  tex.format = T.RedFormat
  tex.minFilter = tex.magFilter = T.LinearFilter
  tex.wrapS = tex.wrapT = tex.wrapR = T.RepeatWrapping
  tex.needsUpdate = true
  return tex
}

export class KitchenVolume {
  private noise = turbulence()
  private depth = new T.WebGLRenderTarget(1,1,{depthTexture:new T.DepthTexture(1,1)})
  private depthMaterial = new T.MeshDepthMaterial({colorWrite:false,side:T.DoubleSide})
  private staticRoom = new T.Scene()
  private stage = new T.Scene()
  private views = new Map<string,T.Texture>()
  private cached = ''
  private uniforms = {
    clock: {value:0}, field:{value:this.noise}, surfaceDepth:{value:null as T.DepthTexture|null},
    screen:{value:new T.Vector2()}, fixedView:{value:false},
  }
  private material = new T.ShaderMaterial({
    side:T.BackSide, transparent:true, depthWrite:false, depthTest:false, uniforms:this.uniforms,
    vertexShader:`
      varying vec3 hit;
      void main(){
        vec4 world = modelMatrix*vec4(position,1.);
        hit = world.xyz;
        gl_Position = projectionMatrix*viewMatrix*world;
      }`,
    fragmentShader:`
      uniform highp sampler3D field;
      uniform sampler2D surfaceDepth;
      uniform vec2 screen;
      uniform float clock;
      uniform bool fixedView;
      varying vec3 hit;
      float fbm(vec3 p){
        return .54*texture(field,p).r + .28*texture(field,2.*p).r
          + .13*texture(field,4.5*p).r + .05*texture(field,p*9.).r;
      }
      void main(){
        vec3 dir = normalize(hit-cameraPosition);
        vec3 base = vec3(1.358,.976,1.68);
        vec3 orig = cameraPosition-base;
        vec3 t1=(vec3(-.42,-.07,-.42)-orig)/dir, t2=(vec3(.42,1.63,.42)-orig)/dir;
        vec3 lo=min(t1,t2), hi=max(t1,t2);
        float start=max(0.,max(max(lo.x,lo.y),lo.z));
        float end=min(min(hi.x,hi.y),hi.z);
        if(fixedView){
          float z=texture2D(surfaceDepth,gl_FragCoord.xy/screen).r;
          float eyeDepth=.025*300./(300.-z*(300.-.025));
          end=min(end,eyeDepth/max(.01,-(viewMatrix*vec4(dir,0.)).z));
        }
        if(end<=start) discard;
        float dt=(end-start)/50.;
        float jitter=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.00584))));
        vec4 sum=vec4(0.);
        float phase = clock*6.2831853/12.;
        for(int i=0;i<50;i++){
          float t=start+(float(i)+jitter)*dt;
          vec3 p=orig+dir*t;
          float h=p.y;
          vec2 axis=p.xz+.052*h*vec2(sin(19.*h-phase*9.),cos(15.*h-phase*7.));
          vec3 q=vec3(axis.x,h,axis.y)*.36;
          q.y-=clock/6.;
          float n=fbm(q+vec3(.026*sin(phase*3.),0.,.026*cos(phase*3.)));
          float width=.176-.24*h;
          float radius=length(axis);
          float heat=clamp((width-radius+.325*(n-.55)-h*h*.4)*12.,0.,1.)
            *smoothstep(-.035,.038,h)*(1.-smoothstep(.36,.53,h));
          float smoke=(1.-smoothstep(.035,.12+min(.26,.21*h),radius))
            *smoothstep(.2,.46,h)*(1.-smoothstep(1.12,1.62,h));
          float ash=smoke*smoothstep(.2,.82,fbm(q*.5+vec3(.5,0.,.6)))*2.85;
          float flame=heat*(18.+n*36.);
          float opacity=1.-exp(-dt*(flame+ash));
          vec3 emission=mix(vec3(2.5,.22,.017),vec3(12.,4.7,.75),smoothstep(.06,.82,heat));
          emission+=vec3(8.,5.,2.4)*smoothstep(.52,.74,n);
          vec3 rgb=mix(vec3(.065,.06,.074),emission,flame/max(.001,flame+ash));
          sum+=(1.-sum.a)*vec4(rgb*opacity,opacity);
          if(sum.a>.992)break;
        }
        if(sum.a<.002)discard;
        gl_FragColor=vec4(sum.rgb/sum.a,sum.a);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  })
  private gas = new T.Mesh(new T.BoxGeometry(.84,1.7,.84),this.material)

  constructor(private room:T.Group,private scene:T.Scene) {
    this.gas.position.set(1.358,1.756,1.68)
    this.gas.renderOrder=50
    scene.add(room,this.gas)
  }

  async load(signal:AbortSignal) {
    await Promise.all(['kitchen','stove','table'].map(async view=>{
      const name = view==='table' ? view : view+'-room'
      const texture = await new T.TextureLoader().loadAsync(import.meta.env.BASE_URL+'assets/blender/renders/'+name+'.png').catch(()=>null)
      if (!texture) return
      if (signal.aborted) {texture.dispose();return}
      texture.colorSpace=T.SRGBColorSpace
      this.views.set(view,texture)
    }))
  }

  setTime(t:number) {this.uniforms.clock.value=t}

  /** Native EEVEE colour and matching geometry depth for the authored shots.
   * A user orbit always switches to the lit 3D model. */
  render(renderer:T.WebGLRenderer, camera:T.Camera, view:string, fixed:boolean) {
    const background=this.views.get(view)
    const size=renderer.getDrawingBufferSize(this.uniforms.screen.value)
    const key = (fixed && background ? view : 'free')+size.x+'x'+size.y
    const usePlate=!!background && fixed
    if (this.cached!==key) {
      this.uniforms.fixedView.value=usePlate
      this.material.depthTest=!usePlate
      this.material.side=usePlate?T.BackSide:T.FrontSide
      this.material.needsUpdate=true
      if (usePlate && background) {
        const aspect=size.x/size.y, width=Math.min(1,aspect/(5/3)), height=Math.min(1,(5/3)/aspect)
        background.repeat.set(width,height)
        background.offset.set((1-width)/2,(1-height)/2)
        this.stage.background=background
        this.staticRoom.add(this.room)
        this.staticRoom.overrideMaterial=this.depthMaterial
        this.stage.add(this.gas)
        this.depth.setSize(size.x,size.y)
        const previous=renderer.getRenderTarget()
        try {
          renderer.setRenderTarget(this.depth)
          renderer.render(this.staticRoom,camera)
        } finally {renderer.setRenderTarget(previous)}
        this.uniforms.surfaceDepth.value=this.depth.depthTexture
      } else {
        this.scene.add(this.room,this.gas)
        this.uniforms.surfaceDepth.value=null
      }
      this.cached=key
    }
    if (usePlate) renderer.render(this.stage,camera)
    return usePlate
  }

  dispose() {
    this.scene.add(this.room)
    this.gas.removeFromParent()
    this.gas.geometry.dispose()
    this.material.dispose()
    this.noise.dispose()
    this.depth.dispose()
    this.depthMaterial.dispose()
    this.views.forEach(texture=>texture.dispose())
  }
}
