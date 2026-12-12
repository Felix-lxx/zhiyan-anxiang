// Local production geometry, no database writes or business-state replacement.
import assert from 'node:assert/strict'
import {mkdirSync,writeFileSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const browser=await chromium.launch({headless:true,...(process.env.QA_BROWSER_PATH?{executablePath:process.env.QA_BROWSER_PATH}:{})})
const base=process.env.QA_BASE_URL||'http://127.0.0.1:5174'
const output=fileURLToPath(new URL('../../output/playwright/model-clearance/',import.meta.url))
mkdirSync(output,{recursive:true})
try{
  const page=await browser.newPage({viewport:{width:1440,height:900}})
  const errors=[];page.on('pageerror',error=>errors.push(error.message))
  await page.goto(base+'/tools/actors-preview.html')
  await page.waitForFunction(()=>window.actorPreview?.ready)
  await page.evaluate(()=>{
    document.querySelector('h1').textContent='三维模型 · 净空与构造核验'
    document.querySelector('footer')?.remove()
  })
  const vehicles=await page.evaluate(async()=>{
    const THREE=await import('/node_modules/.vite/deps/three.js')
    const {VehicleVisuals}=await import('/src/three/vehicleVisuals.ts')
    const preview=window.actorPreview
    preview.setPaused(true);preview.people.forEach(p=>p.visible=false);preview.robot.visible=false
    const visuals=new VehicleVisuals(()=>{},()=>{})
    preview.scene.add(visuals.layer)
    const common={y:50,state:'arrived',reason:'模型净空检查',target_name:'',target_node_id:null,mission_id:null,current_edge_id:null,progress:1,remaining_seconds:null,route_points:[],route_edge_ids:[],heading_radians:0}
    // Abort asset downloads to exercise the real fallback branch, not a parallel renderer.
    window.__clearance={visuals,data:[{...common,id:'firetruck',kind:'firetruck',name:'消防车',x:47,minimum_width:3.5},
      {...common,id:'ambulance',kind:'ambulance',name:'救护车',x:53,minimum_width:2.8,service:{action:'load',remaining_seconds:6,label:'装载',reason:'核对开口'}}]}
    preview.camera.position.set(11,7,13);preview.controls.target.set(0,1,0);preview.controls.update()
    return typeof THREE.Box3==='function'
  })
  assert.equal(vehicles,true)
  await page.route('**/assets/blender/truck.glb',route=>route.abort())
  await page.route('**/assets/kenney-car-kit/**',route=>route.abort())
  await page.evaluate(()=>window.__clearance.visuals.update(window.__clearance.data,20,false))
  await page.waitForFunction(()=>window.__clearance.visuals.loadingCount===0)
  const fallback=await page.evaluate(()=>({failed:window.__clearance.visuals.failedCount,
    open:window.__clearance.visuals.layer.getObjectByName('door-left')?.rotation.y}))
  assert.equal(fallback.failed,2);assert.ok(fallback.open< -1)
  await page.waitForTimeout(300);await page.screenshot({path:output+'vehicles-fallback.png'})
  await page.evaluate(async()=>{
    window.__clearance.visuals.dispose()
    const THREE=await import('/node_modules/.vite/deps/three.js')
    const {createStairFlight,stairSurface}=await import('/src/three/stairFlight.ts')
    const surface=stairSurface(new THREE.Vector3(0,0,0),new THREE.Vector3(0,3.2,4),1.2)
    surface.endLandingClearance=.6
    const flight=createStairFlight(surface)
    const preview=window.actorPreview
    preview.scene.add(flight.group)
    preview.camera.position.set(5,4.6,7);preview.controls.target.set(0,1.5,2);preview.controls.update()
  })
  await page.waitForTimeout(200);await page.screenshot({path:output+'stair-details.png'})
  // The existing kitchen fixture exercises the production room/door component.
  await page.unroute('**/assets/blender/truck.glb')
  await page.unroute('**/assets/kenney-car-kit/**')
  await page.goto(base+'/tests/kitchen-director.html')
  await page.locator('.twin-stage canvas').waitFor()
  const indoor=page.getByRole('button',{name:'查看楼内透视',exact:true})
  if(await indoor.isVisible())await indoor.click()
  const floors=page.getByRole('combobox',{name:'透视楼层'})
  if(await floors.isVisible())await floors.selectOption('2')
  await page.waitForTimeout(800)
  const layouts=[]
  for(const width of [1440,1024,390]){
    await page.setViewportSize({width,height:900});await page.waitForTimeout(200)
    const layout=await page.evaluate(()=>({width:innerWidth,overflow:document.documentElement.scrollWidth>innerWidth,
      canvas:document.querySelector('.twin-stage canvas').getBoundingClientRect().width}))
    assert.equal(layout.overflow,false);assert.ok(layout.canvas>250);layouts.push(layout)
    await page.screenshot({path:output+`kitchen-${width}.png`})
  }
  await page.setViewportSize({width:1440,height:900})
  await page.getByRole('button',{name:'厨房近景',exact:true}).click()
  await page.waitForTimeout(600);await page.screenshot({path:output+'kitchen-closeup.png'})
  assert.deepEqual(errors,[])
  const result={fallback,layouts,errors,scope:'Production geometry and isolated kitchen presentation; no exercise score run'}
  writeFileSync(output+'result.json',JSON.stringify(result,null,2));console.log(JSON.stringify(result))
}finally{await browser.close()}
