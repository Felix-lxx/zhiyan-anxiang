// Production road/actor renderers. Vehicles use actual deterministic Python
// planning/runtime projections; pedestrian samples are presentation fixtures.
// This is geometry/interaction acceptance, not a new full exercise or score run.
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {mkdirSync,existsSync,writeFileSync} from 'node:fs'
import {fileURLToPath} from 'node:url'

const root=fileURLToPath(new URL('../../',import.meta.url))
const localPython=root+'backend/.venv/'+(process.platform==='win32'?'Scripts/python.exe':'bin/python')
const python=process.env.QA_PYTHON||(existsSync(localPython)?localPython:'python3')
const data=JSON.parse(execFileSync(python,['-c',String.raw`
import json
from types import SimpleNamespace
from app.services.vehicle_dispatch import fleet, plan_vehicle, vehicle_runtime
from app.services.navigation_geometry import building_obstacles
nodes=[dict(id=k,name=k,x=x,y=y,is_exit=k=='a') for k,x,y in [('a',20,50),('b',50,50),('c',50,80),('d',80,50),('e',50,20)]]
lookup={n['id']:n for n in nodes}
edges=[dict(id=a+b,name='社区通道 '+a+b,start_node_id=a,end_node_id=b,start=lookup[a],end=lookup[b],width_meters=6,status='open',risk_score=0) for a,b in [('a','b'),('b','c'),('b','d'),('b','e')]]
objects=[dict(id=k,name=name,type='building',x=x,y=y,width=14,depth=16,floors=3,entry=dict(x=x,y=y+8)) for k,name,x,y in [('home-a','安宁一栋',32,30),('home-b','安宁二栋',70,30),('home-c','安宁三栋',70,70)]]
objects.append(dict(id='exit-a',name='北门疏散出口',type='exit',x=21,y=51,width=1.3,depth=1.3,floors=1,entry=dict(x=20,y=50)))
world=dict(schema_version=3,spatial_units=dict(height_mode='meters'),parameters=dict(start_time='10:00'),objects=objects,fire_origin=dict(x=80,y=80),road_network=dict(nodes=nodes,edges=edges))
world['road_network']['vehicle_obstacles']=building_obstacles(world)
vehicle=fleet(world)[0]
plan=plan_vehicle(world['road_network'],vehicle,'c')
assert plan['can_apply'],plan['notice']
event=SimpleNamespace(id='geometry-trip',sequence=1,elapsed_seconds=0,event_type='vehicle.dispatched',payload={**plan,'vehicle_id':vehicle['id']})
frames=[dict(at=i*.5,vehicle=vehicle_runtime(world,[event],i*.5)[0]) for i in range(plan['planned_duration_seconds']*2+1)]
print(json.dumps(dict(world=world,frames=frames),ensure_ascii=True))
`],{cwd:root+'backend',encoding:'utf8'}))

const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const browser=await chromium.launch({headless:true,...(process.env.QA_BROWSER_PATH?{executablePath:process.env.QA_BROWSER_PATH}:{})})
const output=root+'output/playwright/road-motion/'
mkdirSync(output,{recursive:true})
try{
  const page=await browser.newPage({viewport:{width:1440,height:900}})
  const errors=[];page.on('pageerror',e=>errors.push(e.message))
  const simulation={world:data.world,road_network:data.world.road_network,spatial_network:{nodes:[],edges:[]},
    fire:{intensity:0,smoke_radius:0,temperature:22},environment:{south_lane:'open',east_hydrant:'available',visibility:100},
    sensors:{temperature:22,smoke_ppm:0,alarm:false},vehicles:[data.frames[0].vehicle],helpers:[],
    residents:[{id:'walking-resident',label:'居民通行',x:60,y:48.1,height:0,vulnerable:false,status:'moving',progress:0,
      route_points:[{x:60,y:48.1},{x:72,y:48.1}]}],summary:{total:1,evacuated:0,moving:1,vulnerable:0}}
  await page.addInitScript(value=>{window.__roadMotion=value},{status:'running',elapsedSeconds:0,robot:null,simulation})
  await page.route('**/tools/arena-preview.html*',async route=>{
    const response=await route.fetch()
    const body=(await response.text()).replace('window.arenaPreview=state','Object.assign(state,window.__roadMotion);window.arenaPreview=state')
    await route.fulfill({response,body})
  })
  await page.goto((process.env.QA_BASE_URL||'http://127.0.0.1:5173')+'/tools/arena-preview.html')
  await page.locator('.twin-stage canvas').waitFor().catch(async error=>{
    await page.screenshot({path:output+'load-failure.png'})
    writeFileSync(output+'load-failure.json',JSON.stringify({errors,body:await page.locator('body').innerText()},null,2))
    throw new Error(`Road arena failed to mount: ${errors.join('; ')}; ${error.message}`)
  })
  await page.getByRole('combobox',{name:'选择沙盘对象'}).selectOption('vehicle:firetruck-1')
  await page.getByRole('button',{name:'关闭对象详情',exact:true}).click()
  await page.waitForTimeout(900)
  await page.screenshot({path:output+'exit-clearance-desktop.png'})
  const samples=await page.evaluate(async frames=>{
    const {VehicleVisuals}=await import('/src/three/vehicleVisuals.ts')
    const visuals=new VehicleVisuals(()=>{},()=>{}),result=[]
    for(const frame of frames){
      visuals.update([frame.vehicle],frame.at,true)
      for(let i=0;i<5;i++)visuals.step(.24,true,frame.at,false)
      const root=visuals.models.get(frame.vehicle.id)
      result.push({at:frame.at,x:root.position.x+50,y:root.position.z+50,heading:root.rotation.y,
        target:[frame.vehicle.x,frame.vehicle.y],trace:frame.vehicle.motion_trace.length})
    }
    visuals.dispose();return result
  },data.frames)
  for(const sample of samples){
    assert.ok(Math.hypot(sample.x-sample.target[0],sample.y-sample.target[1])<.001)
    assert.ok(Number.isFinite(sample.heading)&&sample.trace<=64)
    const halfX=Math.abs(Math.sin(sample.heading))*3.1+Math.abs(Math.cos(sample.heading))*1.225
    const halfY=Math.abs(Math.cos(sample.heading))*3.1+Math.abs(Math.sin(sample.heading))*1.225
    for(const building of data.world.objects.filter(item=>item.type==='building')){
      assert.ok(Math.abs(sample.x-building.x)>halfX+building.width/2||Math.abs(sample.y-building.y)>halfY+building.depth/2,
        `Vehicle body overlaps ${building.id} at ${sample.at}s`)
    }
  }
  // Show the actual production arena receiving a bend snapshot and a walker sample.
  const bend=data.frames[Math.floor(data.frames.length*.5)]
  await page.evaluate(frame=>{
    const state=window.arenaPreview
    state.elapsedSeconds=frame.at;state.simulation.vehicles=[frame.vehicle]
    Object.assign(state.simulation.residents[0],{x:69,motion_trace:[{x:60,y:48.1,height:0,at_seconds:0},{x:69,y:48.1,height:0,at_seconds:frame.at}]})
  },bend)
  await page.waitForTimeout(1500)
  await page.screenshot({path:output+'vehicle-bend-desktop.png'})
  await page.locator('.twin-stage__viewport').press('Home')
  await page.waitForTimeout(1000)
  await page.screenshot({path:output+'roads-desktop.png'})
  const layout=[]
  for(const {width,height} of [{width:1366,height:650},{width:1024,height:844},{width:390,height:844}]){
    await page.setViewportSize({width,height})
    await page.waitForTimeout(250)
    const check=await page.evaluate(()=>({width:innerWidth,overflow:document.documentElement.scrollWidth>innerWidth,
      canvas:document.querySelector('.twin-stage canvas')?.getBoundingClientRect().width}))
    assert.equal(check.overflow,false);assert.ok(check.canvas>250);layout.push(check)
    await page.screenshot({path:output+`roads-${width}.png`})
  }
  assert.deepEqual(errors,[])
  const report={vehicleSamples:samples.length,maxTrace:Math.max(...samples.map(s=>s.trace)),layout,errors,scoreRun:false}
  writeFileSync(output+'result.json',JSON.stringify(report,null,2))
  console.log(JSON.stringify(report))
}finally{await browser.close()}
