// Production arena with the real schematic spatial-world generator. No database writes.
// Tests rendering and floor selection; this is not a full evacuation/score run.
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {mkdirSync,existsSync,writeFileSync} from 'node:fs'
import {fileURLToPath} from 'node:url'

const root=fileURLToPath(new URL('../../',import.meta.url))
const localPython=root+'backend/.venv/'+(process.platform==='win32'?'Scripts/python.exe':'bin/python')
const python=process.env.QA_PYTHON||(existsSync(localPython)?localPython:'python3')
const world=JSON.parse(execFileSync(python,['-c',String.raw`
import json
from app.services.spatial_world import add_spatial_layout
home=dict(id='home',name='楼层接面核对住宅',type='building',x=50,y=50,width=16,depth=12,floors=3,entry=dict(x=50,y=56))
nodes=[dict(id=k,name=k,x=20,y=y,is_exit=True) for k,y in [('north',15),('south',85)]]
roads=dict(nodes=nodes,edges=[dict(id='road',name='社区通道',start_node_id='north',end_node_id='south',start=dict(x=20,y=15),end=dict(x=20,y=85),width_meters=5,status='open',risk_score=0)])
people=[dict(id=f'resident-{i+1:02d}',label=f'居民{i+1}',building_id='home',floor=i%3+1,vulnerable=False) for i in range(12)]
world=dict(parameters=dict(fire_source_type='charging_shed',stair_width=1.2,start_time='10:00'),objects=[home],residents=people,tasks=[],robot_origin=dict(x=20,y=15),fire_origin=dict(x=20,y=70),road_network=roads)
print(json.dumps(add_spatial_layout(world,home),ensure_ascii=True))
`],{cwd:root+'backend',encoding:'utf8'}))
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const browser=await chromium.launch({headless:true,...(process.env.QA_BROWSER_PATH?{executablePath:process.env.QA_BROWSER_PATH}:{})})
const output=root+'output/playwright/floor-connections/'
mkdirSync(output,{recursive:true})
try{
  const page=await browser.newPage({viewport:{width:1440,height:900}})
  await page.emulateMedia({reducedMotion:'reduce'})
  const errors=[];page.on('pageerror',error=>errors.push(error.message))
  const simulation={world,spatial_network:world.spatial_network,road_network:world.road_network,
    fire:{intensity:0,smoke_radius:0,temperature:22},environment:{south_lane:'open',east_hydrant:'available',visibility:100},
    sensors:{temperature:22,smoke_ppm:0,alarm:false},vehicles:[],helpers:[],
    residents:world.residents.map(person=>({...person,status:'waiting',indoor_stage:'room',progress:0})),
    summary:{total:12,evacuated:0,moving:0,vulnerable:0}}
  await page.addInitScript(value=>{window.__floorConnections=value},{status:'paused',elapsedSeconds:0,robot:null,simulation})
  await page.route('**/tools/arena-preview.html*',async route=>{
    const response=await route.fetch(),body=(await response.text()).replace('window.arenaPreview=state','Object.assign(state,window.__floorConnections);window.arenaPreview=state')
    await route.fulfill({response,body})
  })
  await page.goto((process.env.QA_BASE_URL||'http://127.0.0.1:5173')+'/tools/arena-preview.html')
  await page.locator('.twin-stage canvas').waitFor()
  const renderError=page.locator('.twin-render-error')
  if(await renderError.isVisible())throw new Error(await renderError.innerText())
  await page.getByRole('button',{name:'查看楼内透视',exact:true}).click()
  const floors=[]
  for(const floor of ['1','2','3']){
    await page.getByRole('combobox',{name:'透视楼层'}).selectOption(floor)
    await page.waitForTimeout(300)
    assert.equal(await page.getByRole('combobox',{name:'透视楼层'}).inputValue(),floor)
    await page.screenshot({path:output+`floor-${floor}-1440.png`});floors.push(Number(floor))
  }
  const portals=await page.evaluate(async()=>{
    const {declaredDoorways}=await import('/src/three/interiorDoorways.ts')
    const {world}=window.arenaPreview.simulation
    return declaredDoorways(world.spatial_network.nodes,world.spatial_network.edges,world.residential_units?.dwellings??[],new Set())
  })
  assert.deepEqual(portals,[],'Twelve occupant nodes cannot invent twelve physical doors')
  assert.equal(await page.evaluate(()=>JSON.stringify(window.arenaPreview.simulation.world.spatial_network)),JSON.stringify(world.spatial_network),'Presentation must not rewrite frozen paths')
  const layout=[]
  for(const {width,height} of [{width:1366,height:650},{width:390,height:844}]){
    await page.setViewportSize({width,height});await page.waitForTimeout(200)
    const check=await page.evaluate(()=>{
      const canvas=document.querySelector('.twin-stage canvas')?.getBoundingClientRect(),dock=document.querySelector('.spatial-tool-rack')?.getBoundingClientRect()
      return {width:innerWidth,overflow:document.documentElement.scrollWidth>innerWidth,canvas:canvas?.width,
        dockBelowCentre:canvas&&dock?dock.top>canvas.top+canvas.height*.65:false}
    })
    assert.equal(check.overflow,false);assert.ok(check.canvas>250);layout.push(check)
    if(width<600)assert.equal(check.dockBelowCentre,true,'Floor controls must leave the centre of the mobile cutaway unobstructed')
    await page.screenshot({path:output+`floor-3-${width}.png`})
  }
  assert.deepEqual(errors,[])
  const result={floors,physicalDoorFrames:portals.length,occupants:12,layout,errors}
  writeFileSync(output+'result.json',JSON.stringify(result,null,2));console.log(JSON.stringify(result))
}finally{await browser.close()}
