import * as T from 'three'

/** Fixed entrance view. Use the Cycles colour pass of the empty courtyard and
 * the depth of the actual site mesh. The three vehicles and their shadows
 * remain live, with occlusion by buildings, trees and street furniture.
 * Orbiting away from this exact direction always renders the full GLB.
 */
export class EntryProjection {
  readonly group = new T.Group()
  private reference = new T.OrthographicCamera(-66.9,66.9,37.63125,-37.63125,.1,500)
  private direction = new T.Vector3()
  private depth: T.WebGLRenderTarget
  private offset = {value:0}
  private surface: T.Mesh<T.PlaneGeometry,T.ShaderMaterial>
  private pavement: T.Mesh<T.PlaneGeometry,T.ShadowMaterial>
  private captured = false

  constructor(private color: T.Texture) {
    const ref = this.reference
    ref.position.set(-103,89,103)
    ref.lookAt(0,3.68,0)
    ref.getWorldDirection(this.direction)
    color.colorSpace = T.SRGBColorSpace
    const {width,height} = color.image as HTMLImageElement
    this.depth = new T.WebGLRenderTarget(width,height,{depthTexture:new T.DepthTexture(width,height)})
    const material = new T.ShaderMaterial({
      uniforms:{beauty:{value:color},siteDepth:{value:this.depth.depthTexture},depthOffset:this.offset},
      toneMapped:false,
      vertexShader:`
        varying vec2 tex;
        void main(){
          tex = uv;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.);
        }
      `,
      fragmentShader:`
        varying vec2 tex;
        uniform sampler2D beauty, siteDepth;
        uniform float depthOffset;
        void main(){
          float z = texture2D(siteDepth,tex).r;
          gl_FragDepth = z < 1. ? z + depthOffset : 1.;
          gl_FragColor = texture2D(beauty,tex);
          #include <colorspace_fragment>
        }
      `,
    })
    this.surface = new T.Mesh(new T.PlaneGeometry(ref.right-ref.left,ref.top-ref.bottom),material)
    this.surface.quaternion.copy(ref.quaternion)
    this.surface.position.copy(ref.position).addScaledVector(this.direction,160)
    this.surface.renderOrder = -10
    this.pavement = new T.Mesh(new T.PlaneGeometry(88.8,88.8),new T.ShadowMaterial({opacity:.68,depthWrite:false}))
    this.pavement.receiveShadow = true
    this.pavement.rotation.x = -Math.PI/2
    this.pavement.position.y = .045
    this.pavement.renderOrder = -1
    this.group.add(this.surface,this.pavement)
    this.group.visible = false
  }

  use(renderer: T.WebGLRenderer, camera: T.Camera, site: T.Scene) {
    const ref = this.reference
    const aligned = camera instanceof T.OrthographicCamera && camera.zoom <= 2.2 &&
      camera.quaternion.angleTo(ref.quaternion) < .0001
    if (aligned && !this.captured) {
      const material = new T.MeshDepthMaterial({side:T.DoubleSide,colorWrite:false})
      const previous = renderer.getRenderTarget()
      site.visible = true
      site.overrideMaterial = material
      try {
        renderer.setRenderTarget(this.depth)
        renderer.render(site,ref)
        this.captured = true
      } finally {
        renderer.setRenderTarget(previous)
        site.overrideMaterial = null
        material.dispose()
      }
    }
    if (aligned) {
      this.offset.value = ref.position.clone().sub(camera.position).dot(this.direction)/(ref.far-ref.near)
    }
    this.group.visible = aligned
    site.visible = !aligned
    return aligned
  }

  dispose() {
    this.group.removeFromParent()
    this.depth.dispose()
    this.color.dispose()
    for (const mesh of [this.surface,this.pavement]) {
      mesh.geometry.dispose()
      mesh.material.dispose()
    }
  }
}
