// Run with the project's Vite server and the actual compressed vehicle model.
import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import { resolve } from 'node:path'
const {default:playwright}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const output=process.argv[2]||process.env.QA_WATER_OUTPUT
if(output)await mkdir(output,{recursive:true})
const browser=await playwright.chromium.launch({headless:true,
  ...(process.env.QA_BROWSER_PATH?{executablePath:process.env.QA_BROWSER_PATH}:{})})
try {
  const page=await browser.newPage({viewport:{width:1440,height:810}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',message=>{if(message.type()==='error')errors.push(message.text().slice(0,350))})
  const url=(process.env.QA_BASE_URL||'http://127.0.0.1:5181')+'/tests/water-jet.html'
  await page.route(url,r=>r.fulfill({contentType:'text/html',body:'<!doctype html><body style="margin:0"></body>'}))
  await page.goto(url)
  await page.evaluate(async()=>{
    const T=await import('/node_modules/.vite/deps/three.js')
    const {VehicleVisuals}=await import('/src/three/vehicleVisuals.ts')
    const {RescueVisuals}=await import('/src/three/rescueVisuals.ts')
    const {FireEffects}=await import('/src/three/fireEffects.ts')
    const scene=new T.Scene(),camera=new T.PerspectiveCamera(38,16/9,.04,150)
    scene.background=new T.Color(0x516765)
    const renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true})
    renderer.setSize(innerWidth,innerHeight)
    document.body.appendChild(renderer.domElement)
    const ground=new T.Mesh(new T.PlaneGeometry(150,150),new T.MeshStandardMaterial({color:0x495349}))
    ground.rotation.x=-Math.PI/2
    const sun=new T.DirectionalLight(0xffead7,2.5)
    sun.position.set(8,13,10)
    scene.add(sun,ground,new T.HemisphereLight(0xf7faff,0x99988e,1.8))
    const vehicles=new VehicleVisuals(()=>{},()=>{})
    const impact=new T.Vector3(), flame=new FireEffects()
    const rescue=new RescueVisuals(()=>{},(id,target)=>vehicles.serviceAnchors(id,target),action=>{
      if(action.hazard_id!=='fixture')throw Error('Unassigned source')
      return impact.clone()
    })
    const action={action:'spray',vehicle_id:'firetruck',action_id:'spray-1',status:'executing',label:'喷水压制',
      target:{x:63,y:50},hazard_id:'fixture',duration_seconds:45,remaining_seconds:28,water_source:{x:45,y:51}}
    const data=[{id:'firetruck',kind:'firetruck',minimum_width:3.5,state:'arrived',name:'消防车',service:action,
      x:50,y:50,route_points:[],heading_radians:-.45,remaining_seconds:0,reason:'已到场'}]
    scene.add(vehicles.layer,rescue.layer,flame.group)
    vehicles.update(data,17,false)
    window.ready=()=>!vehicles.loadingCount
    window.renderJet=(view)=>{
      impact.set(...view.aim)
      flame.group.position.copy(impact)
      camera.position.set(...view.camera)
      camera.lookAt(...view.focus)
      flame.update(17,68,9,'东风',camera,1)
      vehicles.step(0,false,17,true)
      rescue.update(data,[],17,false)
      rescue.step(.1,false,17,true)
      renderer.render(scene,camera)
      const geometry=rescue.layer.getObjectByName('water-pressure-core').geometry
      const p=geometry.getAttribute('position'), n=11
      const ringCenter=index=>{
        const point=new T.Vector3()
        for(let i=0;i<n-1;i++)point.add(new T.Vector3().fromBufferAttribute(p,index+i))
        return point.multiplyScalar(1/(n-1))
      }
      const muzzle=vehicles.layer.getObjectByName('water-muzzle')
      return {failed:vehicles.failedCount,miss:ringCenter(p.count-n).distanceTo(impact),
        gap:ringCenter(0).distanceTo(muzzle.getWorldPosition(new T.Vector3())),
        drops:rescue.layer.getObjectByName('water-streaks-and-splash').count}
    }
    window.stopJet=()=>{
      rescue.update([],[],19,false)
      const visible=rescue.layer.children.length
      rescue.dispose();vehicles.dispose();renderer.dispose()
      return visible
    }
  })
  await page.waitForFunction(()=>window.ready())
  for(const view of [
    {name:'ground',aim:[13,.2,0],camera:[1,7.2,16],focus:[5,1,0]},
    {name:'canopy',aim:[-9,3.6,5],camera:[-8,6,-14],focus:[-4,2,2]},
    {name:'monitor',aim:[10,.35,-3],camera:[3,4.3,4],focus:[0,2.6,0]},
  ]){
    const result=await page.evaluate(view=>window.renderJet(view),view)
    assert.equal(result.failed,0)
    assert.ok(result.miss<1e-5 && result.gap<1e-5 && result.drops>0,JSON.stringify(result))
    if(output)await page.screenshot({path:resolve(output,view.name+'.png')})
    console.log(view.name,result)
  }
  assert.equal(await page.evaluate(()=>window.stopJet()),0)
  assert.deepEqual(errors,[])
} finally { await browser.close() }
