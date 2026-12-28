import type { WebGLRenderer } from 'three'

export function usesSoftwareRendering(renderer: WebGLRenderer): boolean {
  const gl = renderer.getContext()
  const info = gl.getExtension('WEBGL_debug_renderer_info')
  const name = gl.getParameter(info?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER)
  return /swiftshader|llvmpipe|softpipe|software rasterizer|microsoft basic render|\bwarp\b/i.test(name)
}

// Keep CSS coordinates and the camera aspect unchanged when reducing raster work.
export function drawingRatio(width: number, height: number, deviceRatio: number, limit: number, software: boolean) {
  const maxRatio = software ? Math.sqrt(420000 / Math.max(1, width * height)) : limit
  return Math.min(deviceRatio, limit, maxRatio)
}
