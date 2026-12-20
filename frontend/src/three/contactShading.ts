import * as T from 'three'
import { FullScreenQuad } from 'three/examples/jsm/postprocessing/Pass.js'

/** Short-range ambient occlusion, reconstructed from the resolved MSAA depth.
 * This needs only a fullscreen pass, even for the instanced courtyard canopy. */
export class ContactShading {
  private target = new T.WebGLRenderTarget(1,1,{
    type:T.HalfFloatType, samples:4, depthTexture:new T.DepthTexture(1,1),
  })
  private uniforms = {
    colorMap: {value:this.target.texture},
    depthMap: {value:this.target.depthTexture},
    inverseProjection: {value:new T.Matrix4()},
    pixel: {value:new T.Vector2()},
    radius: {value:1},
  }
  private material = new T.ShaderMaterial({
    depthTest:false,depthWrite:false,
    uniforms:this.uniforms,
    vertexShader:`
      varying vec2 tex;
      void main(){tex = uv; gl_Position = vec4(position,1.);}
    `,
    fragmentShader:`
      uniform sampler2D colorMap, depthMap;
      uniform mat4 inverseProjection;
      uniform vec2 pixel;
      uniform float radius;
      varying vec2 tex;
      vec3 viewPoint(vec2 uv) {
        float depth = texture2D(depthMap,uv).x;
        vec4 v = inverseProjection * vec4(uv*2.-1.,depth*2.-1.,1.);
        return v.xyz/v.w;
      }
      vec3 slope(vec3 p, vec2 d) {
        vec3 a = viewPoint(tex+d)-p, b = p-viewPoint(tex-d);
        return abs(a.z)<abs(b.z) ? a : b;
      }
      float contact() {
        vec3 p = viewPoint(tex);
        vec3 dx = slope(p,vec2(pixel.x,0)), dy = slope(p,vec2(0,pixel.y));
        vec3 normal = normalize(cross(dx,dy));
        float r = clamp(radius/max(.0001,abs(dx.x)),4.,46.);
        float angle = 6.283185 * fract(52.982 * fract(dot(gl_FragCoord.xy,vec2(.06711,.00584))));
        vec2 ray = vec2(cos(angle),sin(angle));
        float ao=0.;
        for(int i=0;i<16;i++){
          float d = (float(i)+.5)/16.;
          vec3 diff = viewPoint(tex+ray*pixel*(1.+r*d*d))-p;
          float dist = length(diff);
          float contribution = max(0., dot(normal,diff)/max(.0001,dist)-.095);
          ao += contribution * (1.-smoothstep(radius*.14,radius,dist));
          ray = mat2(-.73737,.67549,-.67549,-.73737)*ray;
        }
        return exp(-ao*.235);
      }
      void main(){
        vec3 color = texture2D(colorMap,tex).rgb;
        float depth = texture2D(depthMap,tex).r;
        if (depth < 1.) {
          gl_FragColor = vec4(color*contact(),1.);
          #include <tonemapping_fragment>
        } else {
          gl_FragColor = vec4(color,1.);
        }
        #include <colorspace_fragment>
      }
    `,
  })
  private quad = new FullScreenQuad(this.material)
  render(renderer:T.WebGLRenderer, scene:T.Scene, camera:T.Camera, radius:number) {
    const size = renderer.getDrawingBufferSize(this.uniforms.pixel.value)
    if (size.x < 1 || size.y < 1) return
    this.target.setSize(size.x,size.y)
    this.uniforms.radius.value = radius
    this.uniforms.inverseProjection.value.copy(camera.projectionMatrixInverse)
    size.set(1/size.x,1/size.y)
    renderer.setRenderTarget(this.target)
    try {
      renderer.render(scene,camera)
    } finally {
      renderer.setRenderTarget(null)
    }
    this.quad.render(renderer)
  }

  dispose() {
    this.quad.dispose()
    this.material.dispose()
    this.target.dispose()
  }
}
