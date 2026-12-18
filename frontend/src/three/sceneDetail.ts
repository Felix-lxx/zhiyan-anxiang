import * as THREE from 'three'

export function detailVisibility(distance: number, indoor: boolean) {
  return {
    labels: !indoor && distance > 29,
    sky: indoor ? 0 : 1-THREE.MathUtils.smoothstep(distance,22,52),
    markerScale: THREE.MathUtils.clamp(distance/98,.19,1),
  }
}

/** A distant, non-pickable sky for eye-level views, fading to the tabletop at overview scale. */
export function closeSky(night: boolean) {
  const material = new THREE.ShaderMaterial({
    side:THREE.BackSide, depthWrite:false, fog:false, toneMapped:false,
    uniforms:{
      zenith:{value:new THREE.Color(night?0x061427:0x729dbc)},
      horizon:{value:new THREE.Color(night?0x223b48:0xc1d3d6)},
      tabletop:{value:new THREE.Color(night?0x061710:0x13261f)},
      fade:{value:0},
    },
    vertexShader:`
      varying vec3 direction;
      void main(){
        direction=position;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }`,
    fragmentShader:`
      varying vec3 direction;
      uniform vec3 zenith, horizon, tabletop;
      uniform float fade;
      void main(){
        float up=normalize(direction).y;
        vec3 sky=mix(horizon,zenith,smoothstep(-.08,.41,up));
        sky*=.66+.34*smoothstep(-.15,0.,up);
        gl_FragColor=vec4(mix(tabletop,sky,fade),1.);
        #include <colorspace_fragment>
      }`,
  })
  const sky=new THREE.Mesh(new THREE.SphereGeometry(160,32,16),material)
  sky.name='close-view-sky'
  sky.visible=false
  sky.renderOrder=-100
  sky.raycast=()=>{}
  return sky
}

/** Ground contact remains visible even if GPU pressure disables shadow maps. */
export function vehicleShadow(width:number, length:number) {
  const w=64,h=128,rgba=new Uint8Array(w*h*4)
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    const x=Math.abs((i+.5)*2/w-1),y=Math.abs((j+.5)*2/h-1)
    const factor=1-THREE.MathUtils.smoothstep(Math.max(x,y,.65*(x+y)),.57,1)
    rgba[(j*w+i)*4+3]=Math.round(213*factor)
  }
  const map=new THREE.DataTexture(rgba,w,h)
  map.magFilter=map.minFilter=THREE.LinearFilter
  map.needsUpdate=true
  const shadow=new THREE.Mesh(new THREE.PlaneGeometry(width,length),new THREE.MeshBasicMaterial({
    map,transparent:true,opacity:.72,depthWrite:false,toneMapped:false,
  }))
  shadow.rotation.x=-Math.PI/2
  shadow.name='vehicle-ground-contact'
  shadow.position.y=.0004
  shadow.raycast=()=>{}
  return shadow
}
