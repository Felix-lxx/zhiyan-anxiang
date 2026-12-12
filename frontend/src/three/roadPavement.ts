import * as THREE from 'three'
import type { VisualRoad } from './roadVisuals'
import { ROAD_SURFACE_Y, roadWidth } from './roadSurface'
import { roadContours } from './roadContours'
import { unionPolygons, type PlanPoint as Point } from './planarGeometry'

/** A single non-overlapping asphalt deck, with world-aligned texture coordinates. */
export function createRoadPavement(edges:VisualRoad[],junctions:Point[][],material:THREE.Material, finish?:(loops:THREE.Vector2[][])=>void) {
  const footprints:Point[][]=[]
  for(const edge of edges){
    const dx=edge.end.x-edge.start.x,dy=edge.end.y-edge.start.y,length=Math.hypot(dx,dy)
    if(![edge.start.x,edge.start.y,edge.end.x,edge.end.y,length].every(Number.isFinite)||length<.001)continue
    const nx=-dy/length*roadWidth(edge.width_meters)/2,ny=dx/length*roadWidth(edge.width_meters)/2
    footprints.push([{x:edge.start.x+nx,y:edge.start.y+ny},{x:edge.start.x-nx,y:edge.start.y-ny},
      {x:edge.end.x-nx,y:edge.end.y-ny},{x:edge.end.x+nx,y:edge.end.y+ny}])
  }
  for(const junction of junctions)if(junction.length>=3&&junction.every(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)))footprints.push(junction)
  const positions:number[]=[],uv:number[]=[]
  const faces=unionPolygons(footprints)
  const {loops,triangles}=roadContours(faces,edges)
  finish?.(loops)
  for(const piece of triangles)for(let i=1;i<piece.length-1;i++){
    // Frozen XY becomes renderer XZ. Reverse winding for an upward normal.
    for(const p of [piece[0]!,piece[i+1]!,piece[i]!]){
      positions.push(p.x-50,0,p.y-50);uv.push((p.x-50)/3,(p.y-50)/3)
    }
  }
  const geometry=new THREE.BufferGeometry()
  geometry.setAttribute('position',new THREE.Float32BufferAttribute(positions,3))
  geometry.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));geometry.computeVertexNormals()
  const mesh=new THREE.Mesh(geometry,material)
  mesh.name='continuous-road-pavement';mesh.position.y=ROAD_SURFACE_Y;mesh.receiveShadow=true
  return mesh
}
