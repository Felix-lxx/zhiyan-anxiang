// Production loaders under the application's CSP; no replacement model responses.
import assert from 'node:assert/strict'
const {default:playwright}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const browser=await playwright.chromium.launch({headless:true,...(process.env.QA_BROWSER_PATH?{executablePath:process.env.QA_BROWSER_PATH}:{})})
try {
  const page=await browser.newPage();page.setDefaultTimeout(25000)
  const errors=[];page.on('pageerror',error=>errors.push(error.message))
  await page.goto((process.env.QA_BASE_URL||'http://127.0.0.1:5181')+'/tests/kitchen-director.html')
  await page.locator('.twin-stage canvas').waitFor()
  await page.route('**/assets/blender/truck.glb',route=>route.abort())
  await page.route('**/assets/blender/ambulance.glb',route=>route.abort())
  await page.evaluate(async()=>{
    window.__vehiclePolicyViolations=[]
    document.addEventListener('securitypolicyviolation',event=>window.__vehiclePolicyViolations.push(event.effectiveDirective))
    const {VehicleVisuals}=await import('/src/three/vehicleVisuals.ts')
    const visuals=new VehicleVisuals(()=>{},()=>{})
    const base={x:25,y:25,state:'arrived',reason:'隔离资源检查',target_name:'',target_node_id:null,mission_id:null,current_edge_id:null,progress:1,remaining_seconds:null,route_points:[{x:20,y:25},{x:25,y:25}],route_edge_ids:[],heading_radians:-Math.PI/2}
    const data=[{...base,id:'firetruck',name:'消防车',kind:'firetruck',minimum_width:3.5},{...base,id:'ambulance',name:'救护车',kind:'ambulance',minimum_width:2.8}]
    window.__vehicleAssetCheck={visuals,data};visuals.update(data,20,false)
  })
  await page.waitForFunction(()=>window.__vehicleAssetCheck.visuals.loadingCount===0)
  assert.equal(await page.evaluate(()=>window.__vehicleAssetCheck.visuals.failedCount),2)
  await page.unroute('**/assets/blender/truck.glb')
  await page.unroute('**/assets/blender/ambulance.glb')
  await page.evaluate(()=>window.__vehicleAssetCheck.visuals.retryFailed())
  const result=await page.evaluate(async()=>{
    const THREE=await import('/node_modules/.vite/deps/three.js')
    const {OBB}=await import('/node_modules/three/examples/jsm/math/OBB.js')
    const {createExitMarker,fitDetailedExit}=await import('/src/three/exitMarker.ts')
    const {loadBlenderAsset,releaseAsset}=await import('/src/three/blenderAssets.ts')
    const {createAssemblyPoint}=await import('/src/three/assemblyPoint.ts')
    const {visuals,data}=window.__vehicleAssetCheck
    const records=[...visuals.models.values()].map(root=>{
      let mapped=true,count=0,textures=0
      const names=new Set()
      root.userData.body.traverse(mesh=>{
        if(!mesh.isMesh)return
        for(const material of Array.isArray(mesh.material)?mesh.material:[mesh.material]){count++;names.add(material.name);if(material.map){textures++;mapped=mapped&&material.map.image?.width>0}}
      })
      return {status:root.userData.assetStatus,mapped:mapped&&(textures>0||names.size>=8),count,heading:root.rotation.y}
    })
    visuals.update(data.map(v=>({...v,heading_radians:0})),19,false)
    const replay=[...visuals.models.values()].map(root=>root.rotation.y)
    // A disconnected authoritative snapshot reconciles both position and yaw.
    visuals.update(data.map(v=>({...v,x:70,y:60,route_points:[],heading_radians:Math.PI/4})),30,true)
    const reconciled=[...visuals.models.values()].map(root=>({x:root.position.x+50,y:root.position.z+50,heading:root.rotation.y}))
    const roads=[{start:{x:50,y:50},end:{x:50,y:70},width_meters:7}]
    const exit=createExitMarker({x:50,y:50},roads)
    const gates=await Promise.all(['gatenorth','gatesouth'].map(name=>loadBlenderAsset(name,new AbortController().signal)))
    const gateFits=gates.every(({scene})=>fitDetailedExit(scene,exit.group,roads,[]))
    gates.forEach(({scene})=>exit.group.add(scene))
    exit.group.updateMatrixWorld(true)
    const exitContacts=[],vehicleHeights=[]
    const assembly=createAssemblyPoint('集合点净空核对'),assemblySolids=[]
    assembly.group.updateMatrixWorld(true)
    assembly.group.traverse(part=>{
      if(part.isMesh&&new THREE.Box3().setFromObject(part).max.y>.05)assemblySolids.push(part.name)
    })
    for(const root of visuals.models.values()){
      root.position.set(0,.014,0);root.rotation.y=0;root.updateMatrixWorld(true)
      const localBox=new THREE.Box3().setFromObject(root).applyMatrix4(root.matrixWorld.clone().invert())
      vehicleHeights.push(localBox.max.y)
      for(const heading of [0,.4,.8,1.2,1.6,2,2.4,2.8]){
        root.rotation.y=heading;root.updateMatrixWorld(true)
        const body=new OBB().fromBox3(localBox).applyMatrix4(root.matrixWorld)
        exit.group.traverse(part=>{
          if(!part.isMesh||part.name==='exit-painted-threshold')return
          part.geometry.computeBoundingBox()
          if(new OBB().fromBox3(part.geometry.boundingBox).applyMatrix4(part.matrixWorld).intersectsOBB(body))exitContacts.push({vehicle:root.userData.vehicle.kind,heading,part:part.name})
        })
      }
    }
    visuals.dispose()
    gates.forEach(({scene})=>releaseAsset(scene))
    return {records,replay,reconciled,gateFits,exitContacts,vehicleHeights,assemblySolids,violations:window.__vehiclePolicyViolations}
  })
  assert.ok(result.records.every(record=>record.status==='ready'&&record.mapped&&record.count>0&&record.heading===-Math.PI/2))
  assert.deepEqual(result.replay,[0,0])
  assert.ok(result.reconciled.every(p=>p.x===70&&p.y===60&&p.heading===Math.PI/4))
  assert.deepEqual(result.violations,[])
  assert.equal(result.gateFits,true)
  assert.deepEqual(result.exitContacts,[],'Actual loaded vehicles must clear the exit structure in every checked heading')
  assert.deepEqual(result.assemblySolids,[],'Wayfinding cannot add solid poles inside arrival berths')
  assert.deepEqual(errors,[])
  console.log(JSON.stringify({checks:['材质和本地贴图','模型失败回退与重试','两门净空','现有CSP下加载','暂停与回放朝向'],...result}))
} finally { await browser.close() }
