// Run against Vite. This uses the actual Vue plans and motion code, without API writes.
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const browser = await chromium.launch({ headless: true,
  ...(process.env.QA_BROWSER_PATH ? { executablePath: process.env.QA_BROWSER_PATH } : {}) })
try {
  const page = await browser.newPage({ viewport: { width: 1366, height: 768 } })
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.route('**/tools/arena-preview.html*', async route => {
    const response = await route.fetch()
    const body = (await response.text()).replace(/window\.arenaPreview=state[\s\S]*/, 'window.planMount={createApp,h}')
    await route.fulfill({ response, body })
  })
  await page.goto((process.env.QA_BASE_URL || 'http://127.0.0.1:5173') + '/tools/arena-preview.html')
  await page.waitForFunction(() => window.planMount)
  const data = await page.evaluate(async () => {
    const { createApp, h } = window.planMount
    const { default: CommunityPlan } = await import('/src/components/CommunityPlan.vue')
    const { default: MapStage } = await import('/src/components/MapStage.vue')
    const { VehicleVisuals } = await import('/src/three/vehicleVisuals.ts')
    const { ActorMotion } = await import('/src/three/actorMotion.ts')
    const fleet = new VehicleVisuals(() => {}, () => {}, () => {})
    const nodes = [[20,20], [36,20], [36,42]].map(([x,y], i) => ({ id: 'r'+i, x, y, is_exit: i === 0 }))
    const edges = nodes.slice(1).map((end,i) => ({ id: 'e'+i, kind: 'outdoor', status: 'open',
      start_node_id: nodes[i].id, end_node_id: end.id, start: nodes[i], end, width_meters: 5.5 }))
    const walkways = [{ id: 'space:door', kind: 'outdoor', start: {x:45,y:42}, end: nodes[2], width_meters: 1.75 }]
    const truck = { id:'truck', name:'消防车', reason:'行进中', kind:'firetruck', minimum_width:3.5,
      x:26,y:20,heading_radians:-Math.PI/2,state:'moving',route_points:nodes,remaining_seconds:10 }
    const actors = [{ id:'pedestrian', x:35,y:32, status:'moving' }]
    const site = { nodes, edges, walkways, objects:[] }
    const simulation = { road_network:{ nodes,edges }, spatial_network:{ edges:[...edges,...walkways] },
      world:{ objects:[] },residents:actors, vehicles:[truck] }
    createApp({render:()=>h('div', [
      h(CommunityPlan, { simulation }),
      h(MapStage, { site, vehicles:[truck], residents:actors, flat:true, live:true, pins:[], active:null, closures:[] })
    ])}).mount('#app')

    // The renderer is one snapshot behind. The next packet no longer includes the first
    // turn. The unfinished, confirmed path still has to go through that junction.
    const point = (x,z,time) => Object.assign(fleet.layer.position.clone().set(x,0,z), {at_seconds:time})
    const a=point(20,20,0), b=point(36,20,.8), c=point(36,24,1), d=point(36,42,2)
    const actor=fleet.layer, motion=new ActorMotion(), trail=[a]
    motion.accept(actor,a,[],0,true,0)
    motion.accept(actor,c,[],1,true,1000,[a,b,c])
    motion.step(actor,.25,true,trail)
    const snapped=motion.accept(actor,d,[],2,true,2000,[c,d])
    motion.step(actor,1,true,trail)
    const bends=trail.map(p=>[p.x,p.z])

    // A return through the same crossing must not replay an old side trip.
    const old = [point(36,42,0),point(36,52,1),point(36,42,2),point(47,42,3)]
    motion.accept(actor,old[3],[],3,true,3000,old)
    motion.step(actor,.5,true)
    const afterReturn=[actor.position.x,actor.position.z]
    fleet.update([truck],0,true)
    fleet.update([{...truck,x:c.x,y:c.z,motion_trace:[a,b,c].map(p=>({x:p.x,y:p.z,at_seconds:p.at_seconds}))}],1,true)
    const samples=[]
    for(let frame=0;frame<48;frame++) {
      fleet.step(.005,true,.005*frame,false)
      const p=fleet.models.get(truck.id).position
      samples.push([p.x+50,p.z+50])
    }
    fleet.dispose()
    return { snapped,bends,afterReturn,samples }
  })
  assert.equal(data.snapped, false)
  assert.deepEqual(data.bends, [[20,20],[36,20],[36,24],[36,42]])
  assert.deepEqual(data.afterReturn, [41.5,42])
  assert(data.samples.some(([x,y]) => x > 26 && x < 36 && y === 20))
  assert(data.samples.some(([x,y]) => y > 20 && y < 24 && x === 36))
  assert(data.samples.every(([x,y]) => x === 36 || y === 20))
  assert.deepEqual(await page.locator('.community-plan line').evaluateAll(lines =>
    lines.map(line => Number(line.getAttribute('stroke-width')))), [1.75,5.5,5.5])
  const poses=await page.locator('.plan-vehicle').evaluateAll(groups=>groups.map(g=>g.getAttribute('transform')))
  assert.deepEqual(poses, ['translate(26 20) rotate(90)','translate(26 20) rotate(90)'])
  assert.deepEqual(errors, [])
  console.log('Delayed turns, repeated junctions, 48 vehicle poses, road width and both plan views passed')
} finally {
  await browser.close()
}
