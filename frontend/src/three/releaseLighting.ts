import type { Material, Mesh, Object3D, Texture, WebGLRenderer } from 'three'

interface LitProgram {
  uniforms?: { dfgLUT?: { value?: Texture } }
}

/**
 * Three r185 shares a physical-lighting lookup texture across renderers.
 * Its dispose listeners otherwise retain every retired WebGL context and canvas.
 * Dispose before the material properties disappear. Other live renderers can
 * re-upload this 16 x 16 LUT from its preserved CPU data on their next draw.
 */
export function releaseLighting(renderer: WebGLRenderer, ...scenes: Object3D[]) {
  let lookup: Texture | undefined
  for (const scene of scenes) {
    scene.traverse(object => {
      if (lookup) return
      const value = (object as Mesh).material
      if (!value) return
      for (const material of (Array.isArray(value) ? value : [value]) as Material[]) {
        if (!renderer.properties.has(material)) continue
        const compiled = renderer.properties.get(material) as LitProgram | undefined
        const texture = compiled?.uniforms?.dfgLUT?.value
        if (texture?.isTexture && texture.name === 'DFG_LUT') {
          lookup = texture
          break
        }
      }
    })
    if (lookup) break
  }
  lookup?.dispose()
}
