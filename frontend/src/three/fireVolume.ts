import * as T from 'three'

/** Reusable periodic 3D noise. Hardware trilinear interpolation produces a
 * continuous field without generating, decoding or streaming animation frames. */
export function turbulence(){
  const n=64
  const data=new Uint8Array(n*n*n)
  let seed=5139
  for(let i=0;i<data.length;i++){
    seed=(Math.imul(1664525,seed)+1013904223)>>>0
    data[i]=seed>>>24
  }
  const field=new T.Data3DTexture(data,n,n,n)
  field.format=T.RedFormat
  field.wrapS=field.wrapT=field.wrapR=T.RepeatWrapping
  field.minFilter=field.magFilter=T.LinearFilter
  field.needsUpdate=true
  return field
}

// Interpolate the *same* front for flame, smoke, ground light and embers.
// The seed belongs to the ignition and must never move with the wind.
export const emitterAttributes=`
  uniform float seconds;
  uniform float blend;
  attribute vec4 origin;
  attribute vec4 previous;
  attribute vec4 state;
  attribute vec2 area;
  attribute vec3 history;
`

// A single ray-integrated volume for the entire advancing front. Camera rays
// cross a bounded world-space combustion field. The map supplies hue and fine
// density variations, independently of viewing angle. Heat is simulation data.
export const flameVertex=emitterAttributes+`
  varying vec3 sampleStart;
  varying vec3 centre;
  varying vec3 bounds;
  varying vec4 fuel;
  varying float flash;
  void main(){
    float age=max(0.,seconds-state.z);
    flash=state.y==1.?pow(clamp(1.-age/1.18,0.,1.),2.):0.;
    vec4 front=mix(previous,origin,blend);
    vec2 span=mix(history.xy,area,blend);
    centre=front.xyz;
    float r=max(.15,span.x)*(1.+flash*1.25);
    float height=front.w*(1.+flash*.77);
    fuel=vec4(r,height,span.y,history.z);
    bounds=vec3(r*1.37+height*.32,height*1.21,r*1.37+height*.32);
    sampleStart=position*bounds;
    gl_Position=projectionMatrix*viewMatrix*vec4(centre+sampleStart,1.);
  }
`

export const flameFragment=`
  precision highp sampler3D;
  uniform sampler3D field;
  uniform sampler2D base;
  uniform float seconds;
  uniform vec2 wind;
  varying vec3 sampleStart;
  varying vec3 centre;
  varying vec3 bounds;
  varying vec4 fuel;
  varying float flash;
  float noise3(vec3 p){return texture(field,p/64.).r;}
  vec3 spectrum(float temperature){
    vec3 red=vec3(.79,.037,.002);
    vec3 orange=vec3(1.55,.26,.008);
    vec3 gold=vec3(2.25,.85,.095);
    vec3 white=vec3(3.,1.71,.62);
    vec3 hot=mix(red,orange,smoothstep(.0,.44,temperature));
    hot=mix(hot,gold,smoothstep(.435,.787,temperature));
    return mix(hot,white,smoothstep(.81,1.,temperature));
  }
  void main(){
    vec3 cam=cameraPosition-centre;
    vec3 ray=normalize(sampleStart-cam);
    vec3 inv=sign(ray)/max(abs(ray),vec3(.00001));
    vec3 lo=vec3(-bounds.x,0.,-bounds.z);
    vec3 edge=max((lo-cam)*inv,(bounds-cam)*inv);
    float depth=min(edge.x,min(edge.y,edge.z))-length(sampleStart-cam);
    if(depth<.001)discard;
    float h=fuel.y;
    float r=fuel.x;
    float range=length(cam);
    int steps=range>92.?16:range>46.?22:range>23.?32:42;
    float ds=depth/float(steps);
    // A low-amplitude, non-directional screen-space dither. A full-step
    // offset creates diagonal stripes when projected against a dark wall.
    vec3 hash=fract(gl_FragCoord.xyx*vec3(.1031,.1030,.0973));
    hash+=dot(hash,hash.yzx+33.33);
    float jitter=.29+.42*fract((hash.x+hash.y)*hash.z);
    float scale=mix(.8,1.27,smoothstep(.6,4.8,r));
    vec3 velocity=vec3(wind.x*.22,1.09,wind.y*.22);
    float phase=(centre.x+centre.z)*.17;
    vec3 seed=vec3(fuel.w*24.71,3.13,fuel.w*13.17);
    float flameLength=mix(.73,.95,.5+.5*sin(seconds*3.26+phase));
    vec4 energy=vec4(0.);
    for(int j=0;j<42;j++){
      if(j>=steps||energy.a>.992)break;
      vec3 p=sampleStart+ray*((float(j)+jitter)*ds);
      float y=clamp(p.y/h,0.,1.21);
      p.xz-=wind*y*y*h*.26;
      float spread=length(p.xz)/r;
      if(spread>1.34||y>1.16)continue;
      vec3 advected=seed+(p*vec3(1.,.62,1.)-velocity*seconds*1.3)/scale;
      float n=noise3(advected*1.13);
      float m=noise3(advected*2.81+vec3(.71*n,seconds*-.38,n*.89));
      float fine=noise3(advected*6.74+vec3(m*2.4,n*2.4,seconds*-.66));
      vec2 axis=p.xz+vec2(n-.5,m-.5)*(.23+y*.49)*min(r,2.);
      float dist=length(axis)/r;
      float crest=1.03-dist*.85-y/flameLength;
      float turbulence=1.1*(n-.5)+.61*(m-.5)+.37*(fine-.5);
      float ridges=1.-abs(m*2.-1.);
      float depletion=fuel.z*(1.-smoothstep(.21,.88,dist))*(1.12+n*.37);
      float combustion=crest+turbulence+.19*ridges-.11-depletion;
      float density=smoothstep(.115,.475,combustion)*(1.-smoothstep(.85,1.16,y));
      density*=1.-smoothstep(.91,1.28,spread);
      if(density<.003)continue;
      vec2 at=vec2(.51+.38*sin(axis.x*2.31+axis.y*1.67+n*3.),.086+.79*min(1.,y*.86+m*.31));
      vec4 filament=textureLod(base,at,1.);
      density*=.56+.44*filament.a;
      float t=clamp(-.096+1.03*combustion-.12*y+.18*fine+.15*filament.g+flash*.43,0.,1.);
      float a=1.-exp(-density*ds*3.07/max(.65,sqrt(r)));
      vec3 radiance=spectrum(t)*mix(vec3(1.),filament.rgb,.17);
      energy.rgb+=(1.-energy.a)*a*radiance;
      energy.a+=(1.-energy.a)*a;
    }
    if(energy.a<.008)discard;
    vec3 color=energy.rgb/max(.01,energy.a);
    gl_FragColor=vec4(color,energy.a);
    #include <colorspace_fragment>
  }
`
