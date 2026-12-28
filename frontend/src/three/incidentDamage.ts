import * as T from 'three'

const clamp = (n:number)=>T.MathUtils.clamp(n,0,1)

// A local material hook preserves the source GLB, including all UVs and detail
// maps. Applying it to copies also keeps neighbouring buildings and trees intact.
function modify(root:T.Object3D,prepare:(m:T.MeshStandardMaterial)=>void){
  const originals=new Map<T.Mesh,T.Material>()
  const variants=new Map<T.MeshStandardMaterial,T.MeshStandardMaterial>()
  root.traverse(obj=>{
    if(!(obj instanceof T.Mesh)||!(obj.material instanceof T.MeshStandardMaterial))return
    originals.set(obj,obj.material)
    const original=obj.material
    let variant=variants.get(original)
    if(!variant){
      variant=original.clone()
      prepare(variant)
      variants.set(original,variant)
    }
    obj.material=variant
  })
  return ()=>{
    for(const [part,mat] of originals)part.material=mat
    variants.forEach(m=>m.dispose())
  }
}

/** Irregular, dark mineral residue. The noise is anchored in site coordinates,
 * so changing wind or seeking through a simulation cannot slide the texture. */
export function residue(parent:T.Object3D,ash=false){
  const material=new T.ShaderMaterial({
    transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2,
    uniforms:{ash:{value:ash?1:0},amount:{value:1}},
    vertexShader:`
      varying vec2 coord; varying vec2 world;
      void main(){
        coord=uv*2.-1.;
        vec4 p=modelMatrix*vec4(position,1.);
        world=p.xz;
        gl_Position=projectionMatrix*viewMatrix*p;
      }`,
    fragmentShader:`
      varying vec2 coord; varying vec2 world;
      uniform float ash; uniform float amount;
      float hash(vec2 v){return fract(sin(dot(v,vec2(37.613,135.47)))*43758.5453);}
      float noise2(vec2 v){
        vec2 f=fract(v),q=f*f*(3.-2.*f),p=floor(v);
        return mix(mix(hash(p),hash(p+vec2(1,0)),q.x),
                   mix(hash(p+vec2(0,1)),hash(p+1.),q.x),q.y);
      }
      void main(){
        float n=.53*noise2(world*1.47)+.29*noise2(world*4.3)+.18*noise2(world*12.);
        float d=length(coord)+.38*(n-.5);
        float a=(1.-smoothstep(.56,.99,d))*amount;
        if(a<.01)discard;
        vec3 col=mix(vec3(.015,.011,.008),vec3(.055,.03,.017),smoothstep(.43,.8,d))*n;
        col+=ash*pow(n,2.)*.24*(1.-smoothstep(.24,.86,d));
        gl_FragColor=vec4(col,a*(.64+n*.33));
        #include <colorspace_fragment>
      }`,
  })
  const mesh=new T.Mesh(new T.PlaneGeometry(2,2),material)
  mesh.rotation.x=-Math.PI/2;mesh.position.y=.094;mesh.renderOrder=2;parent.add(mesh)
  return {mesh,set(r:number,opacity:number){
    mesh.scale.setScalar(Math.max(.01,r));material.uniforms.amount!.value=opacity
  },dispose(){mesh.removeFromParent();mesh.geometry.dispose();material.dispose()}}
}

export function carbonize(tree:T.Object3D){
  const heat={value:0}
  const originalScale=tree.scale.clone(),originalVisible=tree.visible
  const restore=modify(tree,m=>{
    const leaf=/叶|leaves|foliage/i.test(m.name)
    const twig=/枝梢/.test(m.name)
    m.customProgramCacheKey=()=> 'burning-canopy-v1'
    m.onBeforeCompile=shader=>{
      shader.uniforms.damage=heat
      shader.uniforms.combustibility={value:leaf?1:twig?.67:.23}
      shader.vertexShader='varying vec3 treePoint;\n'+shader.vertexShader.replace('#include <begin_vertex>',`
        #include <begin_vertex>
        treePoint=(modelMatrix*vec4(position,1.)).xyz;
      `)
      shader.fragmentShader='varying vec3 treePoint; uniform float damage; uniform float combustibility;\n'+
        shader.fragmentShader.replace('#include <color_fragment>',`
        #include <color_fragment>
        float n=fract(sin(dot(floor(treePoint*5.2),vec3(17.,39.,13.73)))*1481.99);
        float edge=.28+.35*n+.06*sin(treePoint.x*4.)+.09*cos(treePoint.z*3.71);
        if(combustibility>.5 && damage*combustibility>edge)discard;
        float charred=smoothstep(.0,.43,damage+.125*n);
        vec3 fuel=mix(diffuseColor.rgb,vec3(.17,.066,.016),smoothstep(.0,.2,damage));
        diffuseColor.rgb=mix(fuel,vec3(.016,.012,.009)*(.42+n),charred);
      `)
    }
  })
  return {
    set(burn:number){
      heat.value=burn
      tree.visible=burn<.999
      tree.scale.copy(originalScale).multiplyScalar(1-.97*clamp((burn-.77)/.23)**2)
    },
    restore(){
      restore();tree.scale.copy(originalScale);tree.visible=originalVisible
    },
  }
}
