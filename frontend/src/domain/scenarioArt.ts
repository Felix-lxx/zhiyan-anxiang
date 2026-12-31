/** Illustrated covers only. Never present a staged photograph as live evidence. */
const covers = {
  outdoor_patrol: {
    src:'/assets/atlas-patrol.png', thumb:'/assets/exhibits/scene-patrol.webp',
    alt:'红黑六轮巡检车在老旧小区道路巡查的场景效果图', x:.64, y:.56,
  },
  kitchen_fire: {
    src:'/assets/atlas-kitchen-night.webp', thumb:'/assets/exhibits/scene-kitchen.webp',
    alt:'住宅厨房灶台起火场景效果图', x:.72, y:.5,
  },
  night_charging_shed_fire: {
    src:'/assets/atlas-community-night.png', thumb:'/assets/exhibits/scene-charging.webp',
    alt:'夜间充电棚火灾场景效果图', x:.5, y:.5,
  },
}
export function scenarioArt(code?:string){
  return code && Object.prototype.hasOwnProperty.call(covers,code) ? covers[code as keyof typeof covers] : undefined
}
