import { SiteClearance, type SiteInput, type SiteRect } from './communitySite'

// Full GLB envelopes including stairs, eaves and rooftop stairwells, in metres.
export const residentialSizes = {
  block1:[17.924,17.98,12.207],
  block2:[21.354,18.134,13.828],
  block4:[18.939,18.019,13.1],
  block5:[32.853,17.756,12.987],
} as const
export type Residence = SiteRect & { variant:keyof typeof residentialSizes; height:number }
type Lot = SiteRect & { id:string; type:string }

/** Only the exterior changes. Keep the south approach, the simulation's
 * floor plan and the pedestrian network in their original coordinates. */
export function residentialLayout(input:Omit<SiteInput,'objects'> & {objects:Lot[]}) {
  const residences = new Map<string,Residence>()
  const buildings = input.objects.filter(lot=>lot.type==='building')
  const models = ['block1','block2','block4'] as const
  let longBlocks=0
  for (const [index,lot] of buildings.entries()) {
    const clearance=new SiteClearance({...input,objects:input.objects.filter(o=>o!==lot).map(o=>({
      ...o,...residences.get(o.id),
    }))})
    const primary=lot.width>lot.depth*2.1 ? 'block5' : models[index%models.length]!
    const [w,h,d]=residentialSizes[primary]
    // Some edited maps already overlap an access way. Never enlarge those
    // footprints unless a separate, clear envelope can be found.
    const fit=Math.min(1,lot.width/w,lot.depth/d)
    let best:Residence={variant:primary,width:w*fit,height:h*fit,depth:d*fit,x:lot.x,y:lot.y+(lot.depth-d*fit)/2}
    let score=fit
    const candidates:Array<keyof typeof residentialSizes>=[primary]
    // Keep double entrances for open plots so one long facade cannot fill
    // the space between two neighbouring single-unit blocks.
    const openPlot=!buildings.some(b=>b!==lot && Math.hypot(b.x-lot.x,b.y-lot.y)<24)
    if (primary!=='block5' && openPlot && longBlocks<Math.ceil(buildings.length/4)) candidates.push('block5')
    for (const variant of candidates) {
      const [width,height,depth]=residentialSizes[variant]
      const double=variant==='block5'
      // Align one of the long block's two doors with the existing path.
      for (const side of double ? [-1,1] : [0,-1,1]) {
        for (let scale=1;scale>=Math.max(fit,double ? .79 : .4);scale-=.02) {
          const door=double ? side*width*scale*.25 : 0
          for (const shift of side===0?[0]:[0,.6,1.2,1.8,2.4,3]) {
            const value=scale-shift*.022+(double ? .035 : 0)
            if (value<=score) break
            const rect={
              x:lot.x+door+shift*side, y:lot.y+lot.depth/2-.55-depth*scale/2,
              width:width*scale, depth:depth*scale,
            }
            if (!clearance.fits(rect,.16)) continue
            best={...rect,variant,height:height*scale}
            score=value
          }
        }
      }
    }
    if (best.variant==='block5') longBlocks++
    residences.set(lot.id,best)
  }
  return residences
}
