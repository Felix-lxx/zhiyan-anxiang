import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'
import ts from 'typescript'
import * as THREE from 'three'
import {kitchenPreview} from './kitchen-fixture.mjs'
import {OBB} from 'three/examples/jsm/math/OBB.js'

// Compile pure rendering factories without a browser or generated source files.
const require = createRequire(import.meta.url)
const threeUrl = pathToFileURL(require.resolve('three').replace(/three\.cjs$/, 'three.module.js')).href
const moduleUrls=new Map()
async function moduleUrl(name){
  if(moduleUrls.has(name))return moduleUrls.get(name)
  const pending=(async()=>{
    const source=await readFile(new URL('../src/three/'+name+'.ts',import.meta.url),'utf8')
    let code=ts.transpileModule(source,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.ESNext}}).outputText
    // Match Vite's build-time asset base replacement in this Node harness.
    code=code.replaceAll('import.meta.env.BASE_URL',JSON.stringify('/'))
    code=code.replace(/from ['"]three['"]/g,`from '${threeUrl}'`).replace(/from ['"](three\/examples\/[^'"]+)['"]/g,(_,path)=>`from '${pathToFileURL(require.resolve(path)).href}'`)
    for(const match of [...code.matchAll(/from ['"]\.\/([^'"]+)['"]/g)])code=code.replace(match[0],`from '${await moduleUrl(match[1])}'`)
    return 'data:text/javascript;base64,'+Buffer.from(code).toString('base64')
  })()
  moduleUrls.set(name,pending);return pending
}
async function load(name){return import(await moduleUrl(name))}
const { displayHeight, SceneMaterials } = await load('sceneMaterials')
const { createFiretruckEquipment } = await load('firetruckEquipment')
const { createFallbackVehicle } = await load('vehicleFallback')
const { fitActorHeight } = await load('actorFit')
const { supplyHoseCurve, HOSE_RADIUS } = await load('supplyHose')
const { ROAD_SURFACE_Y } = await load('roadSurface')
const { BuildingReleaseVisuals } = await load('buildingReleaseVisuals')
const { indoorPlanFrame } = await load('../domain/indoor-plan')
const { createResidentialEntry } = await load('residentialEntry')
const {defaultPopulationProfile,populationIssue}=await load('../domain/population')

test('actor fitting removes imported offsets once and preserves authored proportions',()=>{
  const body=new THREE.Group()
  body.position.set(4,2,-3);body.scale.set(2,3,1.5);body.rotation.y=.4
  const mesh=new THREE.Mesh(new THREE.BoxGeometry(.4,2,.3),new THREE.MeshStandardMaterial())
  mesh.position.set(.1,1,.2);body.add(mesh)
  const before=new THREE.Box3().setFromObject(body).getSize(new THREE.Vector3())
  fitActorHeight(body,1.75)
  const box=new THREE.Box3().setFromObject(body),size=box.getSize(new THREE.Vector3())
  assert.ok(Math.abs(size.y-1.75)<1e-6&&Math.abs(box.min.y)<1e-6)
  assert.ok(Math.abs(box.min.x+box.max.x)<1e-6&&Math.abs(box.min.z+box.max.z)<1e-6)
  assert.ok(Math.abs(size.x/size.y-before.x/before.y)<1e-6)
  assert.throws(()=>fitActorHeight(new THREE.Group(),1.75))
})

test('fallback emergency vehicles retain full size, ground contact and an openable loading compartment',async()=>{
  const {poseAmbulanceRearDoors}=await load('vehicleModel')
  for(const firetruck of [true,false]){
    const {body,length,wheels}=createFallbackVehicle(firetruck)
    body.updateMatrixWorld(true)
    const box=new THREE.Box3().setFromObject(body)
    assert.ok(box.min.y>=-1e-6&&box.min.y<1e-6)
    assert.ok(box.max.x<=1.225+1e-6&&box.min.x>=-1.225-1e-6)
    assert.ok(box.max.z<=length/2+1e-6&&box.min.z>=-length/2-1e-6)
    assert.equal(wheels.length,4)
    if(firetruck)continue
    const ray=()=>new THREE.Raycaster(new THREE.Vector3(0,1.15,3.3),new THREE.Vector3(0,0,-1),0,3.5).intersectObject(body,true)
    assert.ok(ray().length>0,'Closed rear door must remain solid')
    assert.equal(poseAmbulanceRearDoors(body,1),true)
    body.updateMatrixWorld(true)
    assert.equal(ray().length,0,'Opening must reveal free space, not a fallback box')
    const loadingLane=new THREE.Box3(new THREE.Vector3(-.4,.82,.1),new THREE.Vector3(.4,1.3,3.3))
    for(const name of ['door-left','door-right'])assert.equal(new THREE.Box3().setFromObject(body.getObjectByName(name)).intersectsBox(loadingLane),false)
  }
})

test('member needs can overlap while each count and response parameter stays valid',()=>{
  const profile={...defaultPopulationProfile(8),mobility_count:8,direct_contact_count:8,sleeping_count:8}
  assert.equal(populationIssue(profile,8),'')
  assert.notEqual(populationIssue({...profile,mobility_count:9},8),'')
  assert.notEqual(populationIssue({...profile,mobility_walking_speed:1.2,walking_speed:1},8),'')
  assert.notEqual(populationIssue({...profile,sleeping_preparation_seconds:1},8),'')
  assert.notEqual(populationIssue({...profile,sleeping_count:NaN},8),'')
  assert.equal(populationIssue(null,8),'')
})

test('composite assistance needs do not imply grey hair or a cane and only pose after meeting',async()=>{
  const {createPerson,posePerson}=await load('actors')
  const ordinary=createPerson('same-id',false,false,true)
  const resident=createPerson('same-id',true,false,true)
  assert.equal(resident.getObjectByName('resident-hair').material.color.getHex(),ordinary.getObjectByName('resident-hair').material.color.getHex())
  assert.equal(resident.getObjectByName('legacy-mobility-aid'),undefined)
  assert.ok(createPerson('old-world',true).getObjectByName('legacy-mobility-aid'))
  posePerson(resident,false,0,false,false)
  assert.equal(resident.userData.limbs[0].rotation.z,0)
  const position=resident.position.clone()
  resident.userData.assisted=true
  posePerson(resident,false,0,false,false)
  assert.equal(resident.userData.limbs[0].rotation.z,-.1)
  assert.ok(resident.position.equals(position))
})

test('private entrance furnishings preserve the walking lane and distinguish entry doors',async()=>{
  const finish={surface:()=>new THREE.MeshStandardMaterial()}
  const zone={x:0,y:0,height:0,width:2.8,depth:.85}
  const passage={kind:'room',width_meters:.9,start:{x:0,y:-2,height:0},end:{x:0,y:1,height:0}}
  const {group}=createResidentialEntry(zone,[passage],finish)
  group.updateMatrixWorld(true)
  const walking=new THREE.Box3(new THREE.Vector3(-.45,.03,-.425),new THREE.Vector3(.45,1.8,.425))
  group.traverse(object=>{
    if(object.isMesh&&object.name!=='entry-floor')assert.equal(new THREE.Box3().setFromObject(object).intersectsBox(walking),false,object.name)
  })
  const {ResidentialDoor}=await load('residentialDoor')
  const entry=new ResidentialDoor(.9,.28,.1,undefined,true)
  const inner=new ResidentialDoor(1.2,.28,.1)
  const colors=object=>{const values=new Set();object.traverse(mesh=>{if(mesh.isMesh)for(const material of Array.isArray(mesh.material)?mesh.material:[mesh.material])values.add(material.color?.getHex())});return values}
  assert.ok(colors(entry.leaf).has(0x53635d))
  assert.ok(colors(inner.leaf).has(0x9c8267))
  entry.setOpen(true);entry.step(0,false);entry.frame.updateMatrixWorld(true)
  const leaf=new THREE.Box3().setFromObject(entry.leaf)
  inner.frame.position.z=-1.03;inner.setOpen(false);inner.step(0,false);inner.frame.updateMatrixWorld(true)
  assert.equal(leaf.intersectsBox(new THREE.Box3().setFromObject(inner.leaf.getObjectByName('door-leaf-panel'))),false)
  // The open entry leaf may extend through the larger kitchen aperture,
  // but cannot intersect either of its retained front wall panels.
  for(const side of [-1,1]){
    const panel=new THREE.Box3(new THREE.Vector3(side<0?-1.4:.68,0,-1.07),new THREE.Vector3(side<0?-.68:1.4,2.45,-.99))
    assert.equal(leaf.intersectsBox(panel),false)
  }
})

test('indoor plan preserves world geometry and fits rooms without displacing actors',()=>{
  const zones=[{id:'a',x:20,y:30,width:4,depth:3},{id:'b',x:27,y:29,width:4,depth:3}]
  const frame=indoorPlanFrame(zones)
  for(const zone of zones){const r=frame.rect(zone);assert.ok(r.x>=0&&r.y>=0&&r.x+r.width<=480&&r.y+r.height<=300)}
  const a=frame.point(20,30),b=frame.point(27,30)
  assert.ok(Math.abs((b.x-a.x)/frame.scale-7)<1e-8)
  assert.equal(a.y,b.y)
  assert.equal(indoorPlanFrame([]),null)
})

test('building annotations reuse textures and release removed state without changing geometry',()=>{
 const originalDocument=globalThis.document
 const context=new Proxy({}, {get:()=>()=>{},set:()=>true})
 globalThis.document={createElement:()=>({width:0,height:0,getContext:()=>context})}
 const visual=new BuildingReleaseVisuals()
 try{
  const building={id:'b',x:60,y:55,floors:6,entry:{x:53,y:55}}
  const signal={id:'b',name:'一号楼',wave:1,state:'waiting',total:4,arrived:0,reason:'等待喷水'}
  visual.sync([signal],[building])
  const group=visual.layer.children[0],sprite=group.children.find(item=>item.isSprite),texture=sprite.material.map
  assert.ok(Math.abs(sprite.position.y-23)<1e-9)
  let disposed=0;texture.addEventListener('dispose',()=>disposed++)
  visual.sync([signal],[building]);assert.equal(sprite.material.map,texture)
  visual.sync([{...signal,state:'executing'}],[building]);assert.equal(disposed,1)
  visual.sync([signal,{...signal,id:'b2'}],[building,{...building,id:'b2'}])
  const camera=new THREE.PerspectiveCamera(50,1.5,.1,500)
  camera.position.set(10,40,50);camera.lookAt(10,23,5);camera.updateMatrixWorld()
  visual.step(camera,true)
  assert.equal(visual.layer.children.filter(group=>group.children.find(item=>item.isSprite)?.visible).length,1,'overlapping roof labels must not stack')
  visual.sync([],[]);assert.equal(visual.layer.children.length,0)
  assert.equal(building.entry.x,53)
 }finally{visual.dispose();if(originalDocument===undefined)delete globalThis.document;else globalThis.document=originalDocument}
})

test('software rendering limits only the drawing buffer and tolerates masked GPU info', async () => {
  const { drawingRatio, usesSoftwareRendering } = await load('renderProfile')
  const renderer = (name, masked = false) => ({ getContext: () => ({
    getExtension: () => masked ? null : {UNMASKED_RENDERER_WEBGL: 1},
    RENDERER: 2, getParameter: key => key === (masked ? 2 : 1) ? name : '',
  }) })
  assert.ok(usesSoftwareRendering(renderer('ANGLE (Google, Vulkan SwiftShader Device)')))
  assert.ok(usesSoftwareRendering(renderer('llvmpipe', true)))
  assert.equal(usesSoftwareRendering(renderer('Intel(R) UHD Graphics')), false)
  assert.equal(usesSoftwareRendering(renderer('WebGL 2', true)), false)
  const ratio = drawingRatio(1920, 1080, 2, 1, true)
  assert.ok(Math.abs(1920 * 1080 * ratio ** 2 - 420000) < .01)
  assert.equal(drawingRatio(1920, 1080, 2, 1.5, false), 1.5)
  assert.equal(drawingRatio(0, 0, 1, 1.5, true), 1)
})

test('low detail defers physical map downloads until an upgrade and never repeats them', t => {
  const original = globalThis.document
  const context = new Proxy({}, { get: () => () => {}, set: () => true })
  globalThis.document = { createElement: () => ({ getContext: () => context }) }
  const urls = []
  t.mock.method(THREE.ImageLoader.prototype, 'load', url => urls.push(url))
  const materials = new SceneMaterials()
  try {
    materials.setQuality('low')
    const surface = materials.surface('plaster', 0xeeeeee)
    assert.equal(urls.length, 1)
    assert.match(urls[0], /_diff_/)
    assert.equal(surface.normalMap, null)
    materials.setQuality('medium')
    assert.equal(urls.length, 3)
    assert.ok(surface.normalMap && surface.roughnessMap)
    materials.setQuality('low')
    materials.setQuality('high')
    assert.equal(urls.length, 3)
  } finally {
    materials.dispose()
    if (original === undefined) delete globalThis.document
    else globalThis.document = original
  }
})

test('building facade clones follow quality changes and release their materials once', t => {
  const originalDocument = globalThis.document
  const context = new Proxy({}, { get: () => () => {}, set: () => true })
  globalThis.document = { createElement: () => ({ width: 0, height: 0, getContext: () => context }) }
  t.mock.method(THREE.ImageLoader.prototype, 'load', () => undefined)
  const materials = new SceneMaterials()
  try {
    const base = materials.surface('plaster', 0xeeeeee)
    const facade = materials.cloneSurface(base)
    const normal = facade.normalMap
    const roughness = facade.roughnessMap
    assert.ok(normal && roughness)
    assert.ok(facade.map === base.map, 'LOD facades share the decoded texture rather than duplicating it')
    materials.setQuality('low')
    assert.equal(facade.normalMap, null)
    assert.equal(base.roughnessMap, null)
    materials.setQuality('high')
    assert.equal(facade.normalMap, normal)
    assert.equal(facade.roughnessMap, roughness)
    let released = 0
    facade.addEventListener('dispose', () => released++)
    materials.dispose()
    assert.equal(released, 1)
  } finally {
    materials.dispose()
    if (originalDocument === undefined) delete globalThis.document
    else globalThis.document = originalDocument
  }
})

test('supply hose stays above pavement across short, long and angled connections', () => {
  const source = new THREE.Vector3(0, .7, 0)
  for (const pump of [new THREE.Vector3(.3, .4, .2), new THREE.Vector3(20, .5, 0), new THREE.Vector3(-8, 1, 14)]) {
    const curve = supplyHoseCurve(source, pump)
    assert.ok(curve.getPoint(0).distanceTo(source) < 1e-8)
    assert.ok(curve.getPoint(1).distanceTo(pump) < 1e-8)
    const tube = new THREE.TubeGeometry(curve, 120, HOSE_RADIUS, 12, false)
    tube.computeBoundingBox()
    assert.ok(tube.boundingBox.min.y >= ROAD_SURFACE_Y, 'The tube surface, including spline overshoot, must clear the road')
    assert.ok(source.equals(new THREE.Vector3(0, .7, 0)), 'Rendering must preserve confirmed source coordinates')
    tube.dispose()
  }
})

test('confirmed hose detours preserve corners instead of interpolating through the building', () => {
  const source = new THREE.Vector3(-5, .6045, 0), pump = new THREE.Vector3(5, .844, 0)
  const route = [source.clone(), new THREE.Vector3(-2.2, 0, 2.2), new THREE.Vector3(2.2, 0, 2.2), pump.clone()]
  const curve = supplyHoseCurve(source, pump, route)
  const geometry = new THREE.TubeGeometry(curve, Math.ceil(curve.getLength()/.08), HOSE_RADIUS, 8, false)
  const positions = geometry.attributes.position
  for (let index = 0; index < positions.count; index++) {
    const x = positions.getX(index), z = positions.getZ(index)
    assert.ok(Math.abs(x) >= 2 || Math.abs(z) >= 2, 'The complete hose surface must avoid the wall footprint')
    assert.ok(positions.getY(index) >= ROAD_SURFACE_Y)
  }
  assert.ok(curve.getPoint(0).distanceTo(source) < 1e-8)
  assert.ok(curve.getPoint(1).distanceTo(pump) < 1e-8)
  geometry.dispose()
})
test('firetruck pump fittings stay inside the road body footprint and have real hose anchors',()=>{
  const equipment=createFiretruckEquipment(2.4)
  const bounds=new THREE.Box3().setFromObject(equipment.group)
  assert.ok(bounds.max.x<=1.225+1e-6 && bounds.min.x>=-1.225-1e-6)
  assert.ok(bounds.max.z<=3.1 && bounds.min.z>=-3.1)
  equipment.group.updateMatrixWorld(true)
  assert.ok(equipment.pump.getWorldPosition(new THREE.Vector3()).x>1.2)
  assert.ok(equipment.muzzle.getWorldPosition(new THREE.Vector3()).y>2.4)
})
const { createPerson, posePerson, createPatrolRobot } = await load('actors')
const { RoadVisuals } = await load('roadVisuals')
const { CrowdRenderer } = await load('crowdRenderer')
const { presentHelpers, meetingRoute } = await load('helperPresentation')
const { createRouteGuide } = await load('routeGuide')
const {zoneSignState}=await load('indoorZoneSign')
test('indoor signs project confirmed smoke and door state without inventing passage availability',()=>{
  const zone={name:'三层东侧厨房',smoke_density:.42,temperature:71.2}
  const blocked=zoneSignState(zone,{state:'open',can_close:false},true)
  assert.equal(blocked.environment,'烟气 42% · 71 ℃')
  assert.equal(blocked.passage,'房门开启 · 暂不能关闭')
  assert.ok(blocked.title.startsWith('起火房间'))
  assert.equal(zoneSignState(zone,{state:'closed'},false).passage,'房门关闭')
  assert.equal(zoneSignState(zone,undefined,false).passage,'房门状态未提供')
  assert.equal(zoneSignState(zone,{state:'open'},false).passage,'房门开启 · 占用待核对')
})
const { cutFloor, stairOpenings, furnitureFits, floorContainsHeight, doorPortal, doorWallPanels, fireSourceCamera, kitchenCamera } = await load('indoorGeometry')

test('fire selection camera keeps every candidate footprint inside wide and narrow viewports', () => {
  const objects = [{x:-20,y:-15,width:10,depth:6},{x:20,y:15,width:10,depth:6}]
  for (const aspect of [2.1,1,.45]) {
    const camera = new THREE.PerspectiveCamera(48,aspect,.1,400)
    const frame = fireSourceCamera(objects,aspect)
    camera.position.copy(frame.position); camera.lookAt(frame.target); camera.updateMatrixWorld()
    for (const object of objects) for (const dx of [-5,5]) for (const dz of [-3,3]) {
      const projected = new THREE.Vector3(object.x+dx,4,object.y+dz).project(camera)
      assert.ok(Math.abs(projected.x)<1 && Math.abs(projected.y)<1,'Candidate must be visible and clickable')
    }
  }
})

test('kitchen front partitions leave the frozen door and body clearance open', () => {
  const room = {x:10,y:10,width:4,depth:4}
  const opening = doorPortal(room,{x:10,y:13},.9)
  const panels = doorWallPanels(room,opening)
  assert.equal(panels.length,2)
  const passage = {kind:'room',width_meters:.9,start:{x:10,y:10,height:0},end:{x:10,y:13,height:0}}
  for(const panel of panels) {
    assert.ok(furnitureFits(panel,0,[passage]))
    assert.ok(panel.x-panel.width/2>=8-1e-8 && panel.x+panel.width/2<=12+1e-8)
  }
})

test('door portal follows passage orientation and open leaf clears the walking envelope', () => {
  const room={x:10,y:10,width:4,depth:4}
  for(const hall of [{x:10,y:16},{x:16,y:10},{x:10,y:4},{x:4,y:10}]) {
    const portal=doorPortal(room,hall,1.2)
    assert.equal(Math.hypot(portal.x-room.x,portal.y-room.y),2)
    const direction=new THREE.Vector3(0,0,1).applyAxisAngle(new THREE.Vector3(0,1,0),portal.rotation)
    assert.ok(direction.dot(new THREE.Vector3(hall.x-room.x,0,hall.y-room.y).normalize())>.9999)
    const leaf=new THREE.Mesh(new THREE.BoxGeometry(portal.width,2.1,.045))
    leaf.position.set(portal.width/2,1.05,0)
    const hinge=new THREE.Group();hinge.add(leaf);hinge.position.x=portal.hingeX;hinge.rotation.y=portal.openAngle
    const handle=new THREE.Mesh(new THREE.BoxGeometry(.035,.12,.08))
    handle.position.set(portal.width-.12,1,-.05);hinge.add(handle)
    const bounds=new THREE.Box3().setFromObject(hinge)
    assert.ok(bounds.max.x < -portal.width/2,'Open leaf must stay outside navigable width')
    assert.ok(bounds.max.z < .03,'Open leaf must not extend into the corridor')
    leaf.geometry.dispose();leaf.material.dispose();handle.geometry.dispose();handle.material.dispose()
  }
})

test('only indoor passages reserve space behind the ground-floor kitchen wall',()=>{
  const wall={x:30.19,y:23.11,width:.08,depth:2.02}
  const lane={kind:'outdoor',width_meters:1.2,start:{x:30.49,y:30.24,height:0},end:{x:30.49,y:21.76,height:0}}
  assert.ok(furnitureFits(wall,.9,[lane]))
  assert.equal(furnitureFits(wall,.9,[{...lane,kind:'corridor'}]),false)
})

test('indoor floors leave a stair opening and reject furnishings intersecting walking space', () => {
  const stair={kind:'stairs',width_meters:1.2,start:{x:2,y:2,height:.18},end:{x:2,y:6,height:3.38}}
  const rect={x:5,y:5,width:10,depth:10}, holes=stairOpenings([stair],3.38)
  const slabs=cutFloor(rect,holes)
  assert.ok(slabs.length>1)
  const hole=holes[0]
  for(const slab of slabs)assert.ok(Math.abs(slab.x-hole.x)>=(slab.width+hole.width)/2-.0001||Math.abs(slab.y-hole.y)>=(slab.depth+hole.depth)/2-.0001)
  assert.ok(slabs.reduce((sum,slab)=>sum+slab.width*slab.depth,0)<100)
  assert.equal(furnitureFits({x:2,y:4,width:1,depth:1},.18,[stair]),false)
  assert.equal(furnitureFits({x:8,y:8,width:1,depth:1},.18,[stair]),true)
  for(let height=.3;height<=3.38;height+=.2)assert.equal(floorContainsHeight(height,3.38,.24),true)
  assert.equal(floorContainsHeight(6.58,3.38,.24),false)
  assert.deepEqual(stairOpenings([stair],.18),[],'An ascending flight does not remove the floor beneath its lower landing')
  assert.ok(Math.abs(holes[0].depth-4)<1e-8,'Do not extend the shaft beyond the actual flight run')
  assert.ok(Math.abs(holes[0].y+holes[0].depth/2-(stair.end.y-.12))<1e-8,'The upper landing keeps its floor support')
})

test('route arrows retain confirmed corners and stair height with a bounded mesh count', () => {
  const points=[new THREE.Vector3(0,0,0),new THREE.Vector3(0,0,10),new THREE.Vector3(10,3,10)]
  const guide=createRouteGuide(points,0x85ddff)
  assert.equal(guide.children.length,2)
  const line=guide.children[0].geometry.getAttribute('position')
  points.forEach((p,i)=>assert.ok(new THREE.Vector3().fromBufferAttribute(line,i).distanceTo(p)<.00001))
  const arrows=guide.getObjectByName('route-direction-marks').geometry.getAttribute('position')
  assert.ok(arrows.count<=24)
  for(let i=0;i<arrows.count;i+=4) {
    const tip=new THREE.Vector3().fromBufferAttribute(arrows,i)
    assert.ok(Math.abs(tip.x)<.00001 ? tip.z>=0&&tip.z<=10 : Math.abs(tip.z-10)<.00001&&Math.abs(tip.y-tip.x*.3)<.00001)
  }
  assert.equal(createRouteGuide([points[0],points[0]],0xffffff).children.length,0)
})

test('staff reuse keeps one physical actor and meeting paths preserve corridor corners', () => {
  const route = [{x:0,y:0,height:0},{x:0,y:10,height:0},{x:10,y:10,height:3}]
  const old = {id:'old',staff_id:'staff-1',state:'completed',x:0,y:0}
  const active = {id:'new',staff_id:'staff-1',state:'approaching',x:0,y:0,route_points:route}
  assert.deepEqual(presentHelpers([old,active]),[active])
  assert.deepEqual(presentHelpers([active,old]),[active])
  assert.deepEqual(meetingRoute(active),route)
  assert.deepEqual(meetingRoute({...active,route_reachable:false}),[])
  assert.deepEqual(meetingRoute({...active,route_points:[]}),[])
})

test('1000 residents share five instance batches; detail pool stays bounded and selection survives reuse', () => {
  const actors = Array.from({length:1000}, (_, i) => {
    const actor = new THREE.Group(); actor.name = `resident-${i}`
    actor.position.set(i % 32, 0, Math.floor(i / 32)); actor.userData.selection = { residentId: actor.name }
    return actor
  })
  let created = 0
  const crowd = new CrowdRenderer(actors, () => { created++; return new THREE.Group() })
  const camera = new THREE.PerspectiveCamera(); camera.position.set(0, 5, 5)
  crowd.update(camera, new Set(), 12, 1, true, () => {})
  assert.equal(created, 12)
  assert.equal(crowd.group.children.filter(o=>o.isInstancedMesh).length, 5)
  assert.equal(crowd.selection(999).residentId, 'resident-999')
  for(let t=2;t<30;t++) {
    camera.position.x = t
    crowd.update(camera, new Set(['resident-999']), 12, t, true, () => {})
  }
  assert.equal(created, 12)
  assert.equal(actors[999].children.length, 1)
  assert.equal(actors[999].children[0].userData.selection.residentId, 'resident-999')
  crowd.update(camera, new Set(), 6, 31, true, () => {})
  assert.equal(actors.filter(a=>a.children.length).length, 6)
  assert.equal(crowd.group.children.filter(o=>!o.isInstancedMesh).length, 6, 'unused slots remain owned for disposal')
})

test('road risk updates reuse meshes, refresh selection and rebuild only on topology changes', () => {
  const visuals = new RoadVisuals()
  const road = { id: 'north', name: '北门通道', start: { x: 50, y: 20 }, end: { x: 50, y: 40 }, width_meters: 4, status: 'open', risk_score: 0 }
  assert.equal(visuals.update([road], edge => edge.status), true)
  const mesh = visuals.meshes.get(road.id), geometry = mesh.geometry, heat = visuals.heat
  for (let risk = 1; risk <= 100; risk++) {
    assert.equal(visuals.update([{ ...road, risk_score: risk, density_percent: risk }], edge => edge.status), false)
    assert.equal(visuals.meshes.get(road.id).geometry, geometry)
    assert.equal(visuals.heat, heat)
  }
  visuals.update([{ ...road, status: 'blocked' }], edge => edge.status)
  assert.equal(mesh.userData.selection.detail, 'blocked')
  assert.equal(mesh.userData.selection.action, undefined)
  assert.equal(mesh.material.opacity, .72)
  assert.equal(visuals.update([{ ...road, width_meters: 2 }], edge => edge.status), true)
  assert.notEqual(visuals.meshes.get(road.id).geometry, geometry)
  visuals.dispose()
  assert.equal(visuals.group.children.length, 0)
})
const { createApartment } = await load('communityModels')
const { FireEffects } = await load('fireEffects')
const { ActorMotion } = await load('actorMotion')

test('actual lane trace bridges snapshots without snapping or cutting the turn', () => {
  const motion = new ActorMotion(), actor = new THREE.Group()
  const p=(x,z)=>new THREE.Vector3(x,0,z)
  motion.accept(actor,p(0,0),[p(0,0),p(4,0),p(4,4)],0,true,0)
  const trace=[p(0,0),p(2,.25),p(4,0),p(4.25,2)]
  motion.accept(actor,trace[3],[trace[3],p(4,4)],1,true,1000,trace)
  assert.ok(actor.position.equals(trace[0]),'A lateral offset must not force an immediate snap')
  motion.step(actor,1/3,true)
  assert.ok(actor.position.distanceTo(trace[1])<1e-8,'Follow the confirmed curved lane before the corner')
  motion.step(actor,10,true)
  assert.ok(actor.position.distanceTo(trace[3])<1e-8,'Stop exactly at confirmed position')
})

test('a newly closed door never animates delayed actors through its leaf', () => {
  const motion=new ActorMotion(),actor=new THREE.Group()
  const a=new THREE.Vector3(0,0,0),b=new THREE.Vector3(0,0,2)
  motion.accept(actor,a,[a,b],0,true,0)
  const barrier={position:new THREE.Vector3(0,0,1),normal:new THREE.Vector3(0,0,1),width:.9,radius:.28}
  motion.accept(actor,b,[b],1,true,1000,[a,b],[barrier])
  assert.ok(actor.position.equals(b),'Reconcile to authority when visual history crosses a now-closed door')
  assert.equal(motion.step(actor,.5,true),0)
  motion.clear()
  motion.accept(actor,a,[a,b],0,true,0)
  motion.accept(actor,b,[b],1,true,1000,[a,b])
  assert.ok(actor.position.equals(a))
  motion.accept(actor,b,[b],1,true,1100,[a,b],[barrier])
  assert.ok(actor.position.equals(b),'A door-only update must cancel an already queued crossing')
})
const { assemblyAttendance } = await load('assemblyPoint')

test('assembly marker only counts confirmed arrivals at its own node', () => {
  const people = [
    {id:'1',status:'evacuated',node_id:'assembly:north',counted:true,exit:'north'},
    {id:'2',status:'evacuated',node_id:'assembly:north',counted:false,exit:'north'},
    {id:'3',status:'moving',node_id:'road:north',counted:false,exit:'north'},
    {id:'4',status:'evacuated',node_id:'assembly:south',counted:true,exit:'south'},
    {id:'5',status:'missing',node_id:'home:room',counted:false,exit:'north'},
  ]
  assert.deepEqual(assemblyAttendance(people,'assembly:north'),{arrived:2,counted:1,pending:1,inbound:2})
  assert.deepEqual(assemblyAttendance(people,'assembly:south'),{arrived:1,counted:1,pending:0,inbound:0})
  assert.equal(assemblyAttendance(people.map(p=>({...p,status:'waiting',counted:false})),'assembly:north').arrived,0,'historical rewind must clear arrival counts')
})

test('confirmed movement follows route corners, stops at snapshot and snaps on rewind', () => {
  const motion = new ActorMotion(), actor = new THREE.Group()
  const p = (x, z) => new THREE.Vector3(x, 0, z)
  motion.accept(actor, p(0, 0), [p(0, 0), p(1, 0), p(1, 2)], 0, true, 0)
  motion.accept(actor, p(1, 1), [p(1, 1), p(1, 2)], 1, true, 1000)
  motion.step(actor, .25, true)
  assert.ok(actor.position.distanceTo(p(.5, 0)) < 1e-8, 'must follow first corridor, not cut diagonally')
  motion.step(actor, .5, true)
  assert.ok(actor.position.distanceTo(p(1, .5)) < 1e-8)
  motion.step(actor, 5, true)
  assert.ok(actor.position.distanceTo(p(1, 1)) < 1e-8, 'must never predict beyond confirmed position')
  motion.accept(actor, p(0, 0), [], 0, true, 1300)
  assert.equal(actor.position.length(), 0, 'history seek is not a reverse walk')
})

test('full robot routes are trimmed, selection does not restart motion, pause reconciles', () => {
  const motion = new ActorMotion(), actor = new THREE.Group()
  const p = x => new THREE.Vector3(x, 0, 0), route = [p(0), p(10), p(20)]
  motion.accept(actor, p(12), route, 10, true, 0)
  motion.accept(actor, p(14), route, 11, true, 1000)
  motion.step(actor, .25, true)
  assert.equal(actor.position.x, 12.5)
  motion.accept(actor, p(14), route, 11, true, 1100)
  motion.step(actor, .25, true)
  assert.equal(actor.position.x, 13)
  motion.step(actor, .01, false)
  assert.equal(actor.position.x, 14)
  motion.clear()
})

test('replanned or disconnected positions reconcile without an invented diagonal', () => {
  const motion = new ActorMotion(), actor = new THREE.Group()
  motion.accept(actor, new THREE.Vector3(), [new THREE.Vector3(), new THREE.Vector3(10, 0, 0)], 1, true, 0)
  const changed = new THREE.Vector3(0, 0, 2)
  motion.accept(actor, changed, [changed, new THREE.Vector3(0, 0, 10)], 2, true, 1000)
  assert.ok(actor.position.equals(changed))
  assert.equal(motion.step(actor, 1, true), 0)
})

test('missing routes cannot invent movement and continuous reversal preserves corners', () => {
  const motion = new ActorMotion(), actor = new THREE.Group()
  const p = (x, z) => new THREE.Vector3(x, 0, z)
  motion.accept(actor, p(0, 0), [], 0, true, 0)
  motion.accept(actor, p(4, 4), [], 1, true, 1000)
  assert.ok(actor.position.equals(p(4, 4)), 'no geometry means reconcile, not diagonal animation')
  assert.equal(motion.step(actor, .2, true), 0)
  motion.clear()
  motion.accept(actor, p(1, 1), [p(1, 1), p(1, 2)], 0, true, 0)
  motion.accept(actor, p(.5, 0), [p(1, 1), p(1, 0), p(0, 0)], 1, true, 1000)
  motion.step(actor, .5, true)
  assert.ok(actor.position.distanceTo(p(1, .25)) < 1e-8, 'retreat follows actual corner')
})

test('both apartment detail levels have a real unobstructed front doorway', () => {
  const building = createApartment(12, 8, 5, 4, true)
  building.updateMatrixWorld(true)
  const ray = new THREE.Raycaster(new THREE.Vector3(0, 1.4, 6), new THREE.Vector3(0, 0, -1), 0, 4)
  for (const level of building.levels) {
    assert.equal(ray.intersectObject(level.object, true).length, 0, 'doorway must not be backed by a solid shell or door leaf')
    const wall = new THREE.Raycaster(new THREE.Vector3(4, 1.4, 6), new THREE.Vector3(0, 0, -1), 0, 4)
    assert.ok(wall.intersectObject(level.object, true).length > 0)
  }
})

test('legacy snapshots align rooms, floors and full-height facades without changing simulation coordinates', () => {
  assert.equal(displayHeight(0), 0)
  for(let floor=1;floor<=12;floor++) {
    const foot=displayHeight(floor*1.92)
    assert.ok(Math.abs(foot-((floor-1)*3.2+.18))<1e-9)
    assert.ok(foot+1.92<floor*3.2, 'resident fits below its floor ceiling')
  }
  for(let h=0;h<=24;h+=.1)assert.ok(displayHeight(h+.1)>=displayHeight(h),'continuous monotonic stair elevation')
  const building=createApartment(12,9,7,12,true)
  assert.equal(building.scale.y,1)
  assert.equal(building.levels.length,2)
  assert.ok(new THREE.Box3().setFromObject(building).max.y>=7*3.2)
})

test('resident motion stops cleanly and risk changes never alter its physical scale', () => {
  const person=createPerson('resident-08',true)
  const scale=person.scale.clone()
  posePerson(person,true,1,false,false)
  assert.ok(person.userData.limbs.some(l=>Math.abs(l.rotation.x)>0))
  posePerson(person,false,2,false,false)
  assert.ok(person.userData.limbs.every(l=>l.rotation.x===0))
  posePerson(person,false,2,true,true)
  assert.equal(person.userData.torso.rotation.x,-.22)
  assert.deepEqual(person.scale,scale)
  assert.equal(createPatrolRobot().userData.wheels.length,4)
})

test('fire and smoke are deterministic, bounded, quality-scaled and extinguish at zero intensity', () => {
  const effects=new FireEffects(), camera=new THREE.PerspectiveCamera()
  effects.update(18,40,12,'东风',camera,1)
  assert.equal(effects.group.children.length,2)
  const before=effects.group.children.map(mesh=>Array.from(mesh.instanceMatrix.array))
  effects.update(18,40,12,'东风',camera,1)
  effects.group.children.forEach((mesh,i)=>assert.deepEqual(Array.from(mesh.instanceMatrix.array),before[i]))
  effects.update(18,40,12,'东风',camera,.45)
  assert.deepEqual(effects.group.children.map(mesh=>mesh.count),[29,40])
  effects.group.children.forEach(mesh=>assert.ok(Array.from(mesh.instanceMatrix.array).every(Number.isFinite)))
  effects.update(18,0,12,'东风',camera,1)
  assert.equal(effects.group.visible,false)
})

async function readBlenderGeometry(name) {
  const { GLTFLoader } = await import('three/examples/jsm/loaders/GLTFLoader.js')
  const { MeshoptDecoder } = await import('three/examples/jsm/libs/meshopt_decoder.module.js')
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
  // Parse the delivered geometry and animation without needing a browser image decoder.
  loader.register(parser => ({
    name:'GeometryOnly',
    beforeRoot(){ parser.json.materials = parser.json.materials.map(() => ({})) },
  }))
  const file = await readFile(new URL('../public/assets/blender/'+name+'.glb',import.meta.url))
  return loader.parseAsync(file.buffer.slice(file.byteOffset,file.byteOffset+file.byteLength),'')
}

const {IndoorSmoke}=await load('indoorSmoke')
const {kitchenWindowWall}=await load('interiorArchitecture')

test('delivered kitchen modules fit both households and keep the sink open and wok under the fire',async()=>{
  const {scene}=await readBlenderGeometry('stove')
  const {arrangeKitchen,planKitchen}=await load('kitchenLayout')
  const {simulation}=kitchenPreview(), indoor=simulation.environment.indoor
  for(const cool of [false,true]) {
    const room=indoor.zones.find(zone=>zone.id==='indoor:home:2:'+(cool?'west':'east'))
    const layout=indoor.equipment_layouts.find(item=>item.room_id===room.id)
    const kitchen=scene.clone(true)
    arrangeKitchen(kitchen,planKitchen(room,layout,simulation.spatial_network.edges,cool),cool)
    kitchen.updateMatrixWorld(true)
    for(const part of kitchen.children){
      const bounds=new THREE.Box3().setFromObject(part,true)
      assert.ok(bounds.min.x>=-room.width/2 && bounds.max.x<=room.width/2,part.name)
      assert.ok(bounds.min.y>=-.01 && bounds.max.y<=2.46,part.name)
      if (part.name!=='window')assert.ok(bounds.min.z>=-room.depth/2 && bounds.max.z<=room.depth/2,part.name)
    }
    const sink=kitchen.getObjectByName('sink')
    const ray=new THREE.Raycaster(sink.localToWorld(new THREE.Vector3(.56,1.1,.344)),new THREE.Vector3(0,-1,0))
    const basin=ray.intersectObject(sink,true)[0]
    assert.ok(basin && basin.point.y<.75,'A merged worktop must not seal the basin')
    const fire=layout.stove.ignition_position
    ray.set(new THREE.Vector3(fire.x-room.x,fire.height-room.height+.2,fire.y-room.y),new THREE.Vector3(0,-1,0))
    const wok=ray.intersectObject(kitchen.getObjectByName('burner'),true)[0]
    assert.ok(wok && Math.abs(wok.point.y-(fire.height-room.height))<.15)
  }
})

test('kitchen window is an opening in the wall, not glazing over an opaque box',()=>{
  const wall=kitchenWindowWall(2.8,3.2,{surface:()=>new THREE.MeshStandardMaterial()})
  wall.updateMatrixWorld(true)
  const ray=new THREE.Raycaster(new THREE.Vector3(-2.8*.103+.1,1.6,0),new THREE.Vector3(0,0,-1))
  const hits=ray.intersectObject(wall,true)
  assert.ok(hits.some(hit=>hit.object.name==='window-glass'))
  assert.ok(!hits.some(hit=>hit.object.name.startsWith('window-wall')))
})

test('room camera includes equipment height on desktop and phone without cutting the room corners',()=>{
  const room={x:4,y:3,width:2.8,depth:3.2,height:6.58}
  for(const aspect of [2,.46]){
    const frame=kitchenCamera(room,aspect),camera=new THREE.PerspectiveCamera(48,aspect,.1,400)
    camera.position.copy(frame.position);camera.lookAt(frame.target);camera.updateMatrixWorld(true)
    for(const x of [-1.4,1.4])for(const y of [0,2.7])for(const z of [-1.6,1.6]){
      const p=new THREE.Vector3(room.x+x,room.height+y,room.y+z).project(camera)
      assert.ok(Math.abs(p.x)<1 && Math.abs(p.y)<1)
    }
  }
})

test('smoke visual stays inside each zone and reduces instances in low quality',()=>{
  const smoke=new IndoorSmoke(1.2,3.2,17)
  smoke.update(.7,130);assert.equal(smoke.mesh.visible,true)
  for(const quality of [1,.45]){
    smoke.step(40,quality);assert.equal(smoke.mesh.count,quality===1?32:12)
    for(let i=0;i<smoke.mesh.count;i++){
      const matrix=new THREE.Matrix4(),position=new THREE.Vector3(),rotation=new THREE.Quaternion(),scale=new THREE.Vector3()
      smoke.mesh.getMatrixAt(i,matrix);matrix.decompose(position,rotation,scale)
      assert.ok(Math.abs(position.x)+scale.x<=.6+.00001 && Math.abs(position.z)+scale.z<=1.6+.00001)
    }
  }
  smoke.update(0,25);assert.equal(smoke.mesh.visible,false)
})

const {stairSurface,stairHeight,createStairFlight}=await load('stairFlight')
const {stairwellPlan,createStairEnclosure}=await load('kitchenStairwell')
const {plantFoot}=await load('footPlacement')
const {VisualClock}=await load('visualClock')

test('stair meshes, downward flights and foot support share the same solid tread heights',()=>{
  const low=new THREE.Vector3(1,.18,2),high=new THREE.Vector3(1,3.38,6)
  const surface=stairSurface(high,low,1.2),flight=createStairFlight(surface)
  flight.group.updateMatrixWorld(true)
  for(const t of [.07,.33,.79]){
    const z=2+t*4,expected=stairHeight(surface,1,z,.18+t*3.2)
    const ray=new THREE.Raycaster(new THREE.Vector3(1,5,z),new THREE.Vector3(0,-1,0))
    const hit=ray.intersectObject(flight.group,true).find(hit=>hit.object.name==='solid-stair-treads')
    assert.ok(hit&&Math.abs(hit.point.y-expected)<1e-5)
  }
  assert.equal(stairHeight(surface,1,6,3.38),3.38)
  assert.equal(stairHeight(surface,3,4,1.78),undefined,'A foot outside the actual flight must not snap to a stair')
  assert.equal(stairHeight(surface,1,4,8),undefined,'Another floor is not the walking surface')
})

test('shared stair landing joins both doors without covering either flight or leaving a hole by the west wall',()=>{
  const {stairwells,edges}=kitchenPreview().simulation.spatial_network
  const core=stairwells.home, {floor,opening,edge}=stairwellPlan(core)
  const slabs=cutFloor(floor,[opening])
  const supported=(x,y)=>slabs.some(s=>Math.abs(x-s.x)<=s.width/2+.0001 && Math.abs(y-s.y)<=s.depth/2+.0001)
  assert.ok(edge-core.front>=2.6)
  assert.ok(supported(floor.x-floor.width/2+.1,core.front-1))
  const doors=edges.filter(e=>e.kind==='room' && e.start.floor===2)
  assert.equal(doors.length,2)
  for(const {end} of doors){
    assert.ok(supported(end.x,core.front) && supported(end.x,end.y))
    assert.ok(Math.abs(end.x-core.x)>core.width/2+1.2)
  }
  const flights=edges.filter(e=>e.kind==='stairs' && e.start.floor===2 && e.start.height>e.end.height)
  assert.equal(flights.length,2)
  for(const {start,end} of flights)assert.equal(supported(start.x,(start.y+end.y)/2),false)
  const enclosure=createStairEnclosure(core,3.2)
  enclosure.position.set(core.x,4.10,core.front)
  enclosure.updateMatrixWorld(true)
  const ray=new THREE.Raycaster(new THREE.Vector3(core.x,4,core.back+core.landing_depth/2),new THREE.Vector3(0,-1,0))
  const turn=ray.intersectObject(enclosure,true)[0]
  assert.ok(turn && Math.abs(turn.point.y-2.5)<.001)
  assert.ok(enclosure.children.length<=6,'Static enclosure fittings stay batched by material')
})

test('foot placement preserves the authoritative root and leg lengths while clearing a tread',()=>{
  const root=new THREE.Group();root.position.set(3,0,5);root.rotation.y=.7
  const hip=new THREE.Bone(),knee=new THREE.Bone(),foot=new THREE.Bone()
  hip.position.y=1;knee.position.set(0,-.4,.15);foot.position.set(0,-.45,-.15)
  root.add(hip);hip.add(knee);knee.add(foot);root.updateMatrixWorld(true)
  const position=root.position.clone(),upper=hip.getWorldPosition(new THREE.Vector3()).distanceTo(knee.getWorldPosition(new THREE.Vector3())),lower=knee.getWorldPosition(new THREE.Vector3()).distanceTo(foot.getWorldPosition(new THREE.Vector3()))
  const rotation=foot.getWorldQuaternion(new THREE.Quaternion())
  assert.equal(plantFoot({hip,knee,foot},.26),true)
  assert.ok(Math.abs(foot.getWorldPosition(new THREE.Vector3()).y-.26)<1e-5)
  assert.ok(root.position.equals(position))
  assert.ok(Math.abs(upper-hip.getWorldPosition(new THREE.Vector3()).distanceTo(knee.getWorldPosition(new THREE.Vector3())))<1e-5)
  assert.ok(Math.abs(lower-knee.getWorldPosition(new THREE.Vector3()).distanceTo(foot.getWorldPosition(new THREE.Vector3())))<1e-5)
  assert.ok(Math.abs(rotation.dot(foot.getWorldQuaternion(new THREE.Quaternion())))>1-1e-6)
})

test('indoor flames stay above the burner and below the ceiling from tilted cameras',()=>{
  const effects=new FireEffects(),camera=new THREE.PerspectiveCamera()
  camera.position.set(2,5,3);camera.lookAt(0,0,0);camera.updateMatrixWorld(true)
  const bounds={width:.5,depth:.65,height:.8},matrix=new THREE.Matrix4()
  for(const seconds of [0,4.2,31]){
    effects.update(seconds,100,8,'微风',camera,1,true,bounds)
    const flame=effects.group.children[0]
    assert.equal(effects.group.children[1].visible,false)
    for(let i=0;i<flame.count;i++){
      flame.getMatrixAt(i,matrix)
      for(const x of [-.5,.5])for(const y of [-.5,.5]){
        const corner=new THREE.Vector3(x,y,0).applyMatrix4(matrix)
        assert.ok(Math.abs(corner.x)<=bounds.width/2+1e-6&&Math.abs(corner.z)<=bounds.depth/2+1e-6)
        assert.ok(corner.y>=0&&corner.y<=bounds.height+1e-6)
      }
    }
  }
})

test('smoke remains beneath the ceiling and replay effects use exact historical time',()=>{
  const smoke=new IndoorSmoke(2.8,3.2,7),matrix=new THREE.Matrix4()
  for(const density of [.01,.5,1]){
    smoke.update(density,45);smoke.step(80)
    for(let i=0;i<smoke.mesh.count;i++){
      smoke.mesh.getMatrixAt(i,matrix)
      const p=new THREE.Vector3(),s=new THREE.Vector3();matrix.decompose(p,new THREE.Quaternion(),s)
      assert.ok(p.y+s.y<=2.42+1e-6&&p.y-s.y>=1.1)
    }
  }
  const clock=new VisualClock()
  assert.equal(clock.at(5,true,1000),5);assert.equal(clock.at(5,true,1200),5.2)
  assert.equal(clock.at(5,true,6000),5.5);assert.equal(clock.at(5,false,6100),5)
  assert.equal(clock.at(2,false,6200),2)
})

test('fallback robot keeps a compact footprint when detailed assets are unavailable',()=>{
  const bounds=new THREE.Box3().setFromObject(createPatrolRobot()),size=bounds.getSize(new THREE.Vector3())
  assert.ok(size.x<=.72&&size.z<=1.08&&size.y<=1.2)
})

const {ResidentialDoor}=await load('residentialDoor')
const {createStreet}=await load('communityModels')
const {fitVehicleModel,poseVehicleWheels,poseAmbulanceRearDoors}=await load('vehicleModel')
const {createGasValve}=await load('gasValve')
const {createStretcher,poseStretcher}=await load('stretcherModel')
const {routeHeading}=await load('routeHeading')
const {RescueVisuals}=await load('rescueVisuals')
const {roadJunctions,createJunctionPatch,alignRoadTexture}=await load('roadJunctions')
const {createRoadPavement}=await load('roadPavement')
const {createExitMarker}=await load('exitMarker')
const {fitStaticFootprint}=await load('staticFootprint')

test('static roof and facade overhangs fit inside the frozen footprint without changing height',()=>{
  const root=new THREE.Group(),body=new THREE.Mesh(new THREE.BoxGeometry(10,9.6,12)),roof=new THREE.Mesh(new THREE.BoxGeometry(10.8,.2,14))
  body.position.y=4.8;roof.position.set(0,9.7,.3);root.add(body,roof)
  const before=new THREE.Box3().setFromObject(root)
  fitStaticFootprint(root,10,12)
  const after=new THREE.Box3().setFromObject(root)
  assert.ok(after.min.x>=-5-1e-6&&after.max.x<=5+1e-6&&after.min.z>=-6-1e-6&&after.max.z<=6+1e-6)
  assert.equal(after.max.y,before.max.y);assert.equal(root.position.length(),0)
})

test('exit structures align to the road and clear a turning fire engine at its actual node',()=>{
  for(const angle of [0,Math.PI/4,Math.PI/2])for(const width of [4,7,10]){
    const anchor={x:50,y:50},road={start:anchor,end:{x:50+Math.sin(angle)*20,y:50+Math.cos(angle)*20},width_meters:width}
    const marker=createExitMarker(anchor,[road]);marker.group.updateMatrixWorld(true)
    assert.equal(marker.group.userData.portal,true)
    const truck=new THREE.Mesh(new THREE.BoxGeometry(2.45,3.8,6.2));truck.position.y=1.914
    for(const heading of [0,.5,1,1.5,2,2.5,3]){
      truck.rotation.y=heading;truck.updateMatrixWorld(true)
      truck.geometry.computeBoundingBox()
      const body=new OBB().fromBox3(truck.geometry.boundingBox).applyMatrix4(truck.matrixWorld)
      marker.group.traverse(object=>{
        if(object.name==='exit-roadside-post'||object.name==='exit-overhead-beam'){
          object.geometry.computeBoundingBox()
          assert.equal(new OBB().fromBox3(object.geometry.boundingBox).applyMatrix4(object.matrixWorld).intersectsOBB(body),false)
        }
      })
    }
  }
})

test('an exit at a branching road omits unsafe pillars instead of occupying another carriageway',()=>{
  const anchor={x:50,y:50},roads=[{start:{x:50,y:30},end:anchor,width_meters:7},{start:{x:30,y:50},end:{x:70,y:50},width_meters:7}]
  const marker=createExitMarker(anchor,roads)
  assert.equal(marker.group.userData.portal,false)
  assert.equal(marker.group.getObjectByName('exit-roadside-post'),undefined)
  assert.ok(marker.group.getObjectByName('exit-painted-threshold'))
})
const {floorConnectionPolygons,createFloorConnections,sideEntryClearance}=await load('floorConnections')
const {declaredDoorways,renderedDoorways}=await load('interiorDoorways')
const {createFloorArchitecture,createCorridorFinish}=await load('floorArchitecture')

test('residential cutaway finishes and seating stay clear of every frozen passage',()=>{
  const rect={x:50,y:50,width:15.36,depth:11.04},height=.18
  const paths=[{kind:'room',start:{x:52,y:46.2,height},end:{x:50,y:50,height},width_meters:.9},
    {kind:'corridor',start:{x:50,y:50,height},end:{x:45.2,y:47.6,height},width_meters:1.5},
    {kind:'door',start:{x:50,y:55,height:0},end:{x:50,y:57,height:0},width_meters:1.5}]
  const fitout=createFloorArchitecture(rect,height,paths,{surface:()=>new THREE.MeshStandardMaterial()},1)
  fitout.updateMatrixWorld(true)
  assert.ok(fitout.getObjectByName('cutaway-dado'));assert.ok(fitout.getObjectByName('waiting-bench-slat'))
  fitout.traverse(object=>{
    const footprint=object.userData.clearanceRect;if(!footprint)return
    assert.ok(furnitureFits(footprint,height,paths),`${object.name} cannot occupy an entrance or walking lane`)
    const bounds=new THREE.Box3().setFromObject(object)
    assert.ok(bounds.min.x+50>=rect.x-rect.width/2-1e-5&&bounds.max.x+50<=rect.x+rect.width/2+1e-5)
    assert.ok(bounds.min.z+50>=rect.y-rect.depth/2-1e-5&&bounds.max.z+50<=rect.y+rect.depth/2+1e-5)
  })
})

test('corridor colour is a thin floor finish with unchanged widths and no fill over descending treads',()=>{
  const height=3.38,hall={x:-3,y:0,height},landing={x:0,y:0,height}
  const paths=[{kind:'corridor',start:hall,end:landing,width_meters:1.5,start_node_id:'h',end_node_id:'s'},
    {kind:'stairs',start:landing,end:{x:0,y:-4,height:.18},width_meters:1.2,start_node_id:'s',end_node_id:'low'}]
  const before=JSON.stringify(paths),finish=createCorridorFinish(paths,height,new THREE.MeshStandardMaterial())
  finish.updateMatrixWorld(true)
  const bounds=new THREE.Box3().setFromObject(finish)
  assert.ok(Math.abs(bounds.max.y-bounds.min.y)<1e-6,'The finish is not an additional raised slab')
  assert.equal(new THREE.Raycaster(new THREE.Vector3(0,height+1,-.4),new THREE.Vector3(0,-1,0)).intersectObject(finish).length,0)
  assert.equal(JSON.stringify(paths),before,'Finishes cannot move the authoritative path')
})

test('floor corners have one continuous surface on every level without extending beyond the landing',()=>{
  for(const height of [.18,3.38,6.58]){
    const a={x:-3,y:0,height},b={x:0,y:0,height},c={x:0,y:3,height}
    const edges=[{id:'ab',kind:'corridor',start_node_id:'a',end_node_id:'b',start:a,end:b,width_meters:1.2},
      {id:'bc',kind:'corridor',start_node_id:'b',end_node_id:'c',start:b,end:c,width_meters:1.2}]
    const mesh=createFloorConnections(floorConnectionPolygons(edges,height,[]),height,new THREE.MeshBasicMaterial())
    mesh.updateMatrixWorld(true)
    const cast=(x,z)=>new THREE.Raycaster(new THREE.Vector3(x,height+1,z),new THREE.Vector3(0,-1,0)).intersectObject(mesh)
    assert.equal(cast(.19,-.23).length,1,'The outside elbow cannot have a triangular hole or duplicate top faces')
    assert.ok(Math.abs(cast(.19,-.23)[0].point.y-height)<1e-5)
    assert.equal(cast(.7,-.7).length,0,'A landing must not widen into unrelated floor space')
    const separate=edges.map(e=>({...e,start_node_id:e.id+'-start',end_node_id:e.id+'-end'}))
    const plain=createFloorConnections(floorConnectionPolygons(separate,height,[]),height,new THREE.MeshBasicMaterial())
    plain.updateMatrixWorld(true)
    assert.equal(new THREE.Raycaster(new THREE.Vector3(.19,height+1,-.23),new THREE.Vector3(0,-1,0)).intersectObject(plain).length,0,'Coincident but distinct nodes do not prove a connected landing')
    for(const object of [mesh,plain]){object.geometry.dispose();object.material.dispose()}
  }
})

test('floor connections leave owned finishes uncovered and never bridge a descending stair flight',()=>{
  const height=3.38,hall={x:-3,y:0,height},landing={x:0,y:0,height},low={x:0,y:-4,height:.18}
  const edges=[{id:'hall',kind:'corridor',start:hall,end:landing,width_meters:1.5,start_node_id:'h',end_node_id:'s'},
    {id:'stair',kind:'stairs',start:landing,end:low,width_meters:1.2,start_node_id:'s',end_node_id:'low'}]
  const polygons=floorConnectionPolygons(edges,height,[{x:-2,y:0,width:2,depth:2}])
  const mesh=createFloorConnections(polygons,height,new THREE.MeshBasicMaterial());mesh.updateMatrixWorld(true)
  const cast=(x,z)=>new THREE.Raycaster(new THREE.Vector3(x,height+1,z),new THREE.Vector3(0,-1,0)).intersectObject(mesh)
  assert.equal(cast(-2,.17).length,0,'The main finish already supplies this floor')
  assert.equal(cast(0,-.4).length,0,'Upper-floor infill must not hide the lower stair treads')
  assert.equal(cast(0,-2).length,0,'The stairwell remains open')
  assert.ok(cast(-.16,.09).length>0,'The doorway/landing approach must remain supported')
  mesh.geometry.dispose();mesh.material.dispose()
})

test('stair furniture checks include headroom before feet reach the upper landing',()=>{
  const stairs={kind:'stairs',width_meters:1.2,start:{x:0,y:0,height:0},end:{x:0,y:4,height:3.2}}
  assert.equal(furnitureFits({x:0,y:2,width:.2,depth:.2},3.2,[stairs]),false)
  assert.equal(furnitureFits({x:0,y:2,width:.2,depth:.2},5.2,[stairs]),true)
})

test('entrance cabinet reserves its overhanging top, including narrow adjacent paths',()=>{
  const zone={x:0,y:0,height:0,width:2.8,depth:.85}
  const passage={kind:'room',width_meters:.9,start:{x:-.65,y:-2,height:0},end:{x:-.65,y:1,height:0}}
  const {group}=createResidentialEntry(zone,[passage],{surface:()=>new THREE.MeshStandardMaterial()})
  assert.equal(group.getObjectByName('entry-shoe-cabinet'),undefined)
})

test('stair side-entry clearances keep the landing approach free while guarding the flight',()=>{
  const surface=stairSurface(new THREE.Vector3(0,.18,0),new THREE.Vector3(0,3.38,4),1.2)
  const edge={kind:'stairs',width_meters:1.2,start_node_id:'a',end_node_id:'b',start:{x:0,y:0,height:.18},end:{x:0,y:4,height:3.38}}
  const paths=[edge,...[edge.start,edge.end].map((p,i)=>({kind:'corridor',width_meters:1.5,start_node_id:i?'b':'a',end_node_id:'h'+i,start:p,end:{...p,x:3}}))]
  surface.startLandingClearance=sideEntryClearance(edge,true,paths);surface.endLandingClearance=sideEntryClearance(edge,false,paths)
  assert.equal(sideEntryClearance(edge,true,[edge]),0,'Do not shorten a rail without a connected lateral entrance')
  const flight=createStairFlight(surface);flight.group.updateMatrixWorld(true)
  const guards=[];flight.group.traverse(object=>{if(object.isMesh&&/stair-(handrail|guard|side-stringer)/.test(object.name))guards.push(object)})
  for(const guard of guards){
    const bounds=new THREE.Box3().setFromObject(guard)
    assert.ok(bounds.max.x<=-.6+1e-6||bounds.min.x>=.6-1e-6,`${guard.name} must preserve clear width`)
  }
  for(const [height,z] of [[.18,0],[3.38,4]]){
    for(const offset of [-.74,0,.74])for(const bodyHeight of [.2,.9,1.7]){
      const ray=new THREE.Raycaster(new THREE.Vector3(2,height+bodyHeight,z+offset),new THREE.Vector3(-1,0,0),0,2)
      assert.equal(ray.intersectObjects(guards).length,0,'The full lateral corridor width must clear every guard component')
    }
  }
  const middle=new THREE.Raycaster(new THREE.Vector3(2,1.78+.95,2),new THREE.Vector3(-1,0,0),0,2)
  assert.ok(middle.intersectObjects(guards).length>0,'The stair flight retains its actual side protection')
})

test('3D kitchens open into their own vestibule without dropping single entrances or simulation controls',()=>{
  const units=['east','west'].map(id=>({door_id:id+'-entry',kitchen_door_id:id+'-inner'}))
  const doors=['east-inner','west-inner','east-entry','west-entry','legacy'].map(id=>({id}))
  assert.deepEqual(renderedDoorways(doors,units).map(d=>d.id),['east-entry','west-entry','legacy'])
  assert.deepEqual(renderedDoorways(doors.slice(0,3),units).map(d=>d.id),['west-inner','east-entry'])
  assert.deepEqual(renderedDoorways(doors),doors)
  assert.equal(doors.length,5)
})

test('physical door counts come from declared kitchen and apartment entrances, never occupant nodes',()=>{
  const base={building_id:'home',floor:1,height:.18}
  const nodes=[{...base,id:'k',kind:'room',x:0,y:-3,width:3,depth:2},
    {...base,id:'v',kind:'entry_hall',x:0,y:-1,width:3,depth:2},{...base,id:'h',kind:'corridor',x:0,y:1}]
  const edges=[{id:'kitchen-door',start_node_id:'k',end_node_id:'v',width_meters:.9},
    {id:'entry-door',start_node_id:'v',end_node_id:'h',width_meters:.9}]
  const dwelling={id:'d',label:'101户',building_id:'home',floor:1,kitchen_door_id:'kitchen-door',door_id:'entry-door'}
  assert.equal(declaredDoorways(nodes,edges,[],new Set()).length,0)
  const portals=declaredDoorways(nodes,edges,[dwelling,dwelling],new Set())
  assert.equal(portals.length,2)
  assert.deepEqual(renderedDoorways(portals,[dwelling]).map(p=>p.id),['entry-door'])
  assert.deepEqual(portals.map(p=>p.kind),['kitchen','apartment_entry'])
  assert.equal(portals[0].y,-2);assert.equal(portals[1].y,0)
  assert.equal(declaredDoorways([...nodes,...Array.from({length:6},(_,i)=>({...base,id:'resident-room-'+i,kind:'room',x:i*.1,y:-3}))],edges,[dwelling],new Set()).length,2)
  assert.deepEqual(declaredDoorways(nodes,edges,[dwelling],new Set(['kitchen-door'])).map(p=>p.id),['entry-door'])
  assert.equal(declaredDoorways(nodes,edges,[dwelling],new Set(['kitchen-door','entry-door'])).length,0,'Interactive doors already own their frames')
  const reversed=[...edges,{id:'kitchen-back',start_node_id:'v',end_node_id:'k',width_meters:.9}]
  assert.equal(declaredDoorways(nodes,reversed,[dwelling,{...dwelling,kitchen_door_id:'kitchen-back'}],new Set()).length,2,'An opposite-side alias is still one physical doorway')
})

test('community overview includes tall buildings and road ends on desktop and phone',()=>{
  const objects=[{x:-18,y:-20,width:14,depth:16,height:24},{x:20,y:20,width:14,depth:16,height:12},
    {x:0,y:0,width:66,depth:6,height:2},{x:0,y:0,width:6,depth:66,height:2}]
  for(const aspect of [2.3,.46]){
    const frame=fireSourceCamera(objects,aspect),camera=new THREE.PerspectiveCamera(48,aspect,.1,1000)
    camera.position.copy(frame.position);camera.lookAt(frame.target);camera.updateMatrixWorld(true)
    for(const object of objects)for(const x of [-1,1])for(const z of [-1,1])for(const height of [0,object.height]){
      const point=new THREE.Vector3(object.x+x*object.width/2,height,object.y+z*object.depth/2).project(camera)
      assert.ok(Math.abs(point.x)<1&&Math.abs(point.y)<1,'Overview must include the roof and the full road footprint')
    }
  }
})

test('continuous pavement covers junctions once and preserves disconnected gaps',()=>{
  const road=(id,a,b,width)=>({id,name:id,start:a,end:b,width_meters:width,status:'open',risk_score:0})
  const edges=[road('a',{x:40,y:50},{x:60,y:50},4),road('b',{x:50,y:40},{x:50,y:60},4),
    road('c',{x:65,y:50},{x:75,y:50},2)]
  const pavement=createRoadPavement(edges,roadJunctions(edges).patches,new THREE.MeshBasicMaterial())
  pavement.updateMatrixWorld(true)
  const positions=pavement.geometry.attributes.position
  let area=0
  for(let i=0;i<positions.count;i+=3){
    const a=new THREE.Vector3().fromBufferAttribute(positions,i),b=new THREE.Vector3().fromBufferAttribute(positions,i+1),c=new THREE.Vector3().fromBufferAttribute(positions,i+2)
    const normal=b.sub(a).cross(c.sub(a));assert.ok(normal.y>=-1e-7);area+=normal.length()/2
  }
  assert.ok(Math.abs(area-164)<1e-4,'Overlapping strips must not produce double asphalt faces')
  for(const [x,y] of [[40.2,50.3],[49.1,50.4],[50.3,49.2],[59.8,50.1],[67.1,50.2]]){
    const hits=new THREE.Raycaster(new THREE.Vector3(x-50,2,y-50),new THREE.Vector3(0,-1,0)).intersectObject(pavement)
    assert.equal(hits.length,1,`Exactly one visible surface at ${x},${y}`)
  }
  assert.equal(new THREE.Raycaster(new THREE.Vector3(12,2,.3),new THREE.Vector3(0,-1,0)).intersectObject(pavement).length,0)
  pavement.geometry.dispose();pavement.material.dispose()
})

test('dense turn vertices cannot amplify heading damping and walking phase follows distance',()=>{
  const sparse=new ActorMotion(),dense=new ActorMotion(),a=new THREE.Group(),b=new THREE.Group()
  const start=new THREE.Vector3(),target=new THREE.Vector3(1,0,0)
  sparse.accept(a,start,[start,target],0,true,0)
  dense.accept(b,start,[start,target],0,true,0)
  sparse.accept(a,target,[start,target],1,true,1000)
  dense.accept(b,target,[start,target],1,true,1000,Array.from({length:21},(_,i)=>new THREE.Vector3(i/20,0,0)))
  sparse.step(a,.5,true);dense.step(b,.5,true)
  assert.ok(a.position.distanceTo(b.position)<1e-6)
  assert.ok(Math.abs(a.rotation.y-b.rotation.y)<1e-6,'Heading damping must be independent of path sample count')
  const person=createPerson('distance-gait')
  Object.assign(person.userData,{walkedDistance:a.userData.walkedDistance,locomotionBlend:1})
  posePerson(person,true,3,false,false);const angle=person.userData.limbs[1].rotation.x
  posePerson(person,true,300,false,false);assert.equal(person.userData.limbs[1].rotation.x,angle)
  const vehicle=new ActorMotion(true),root=new THREE.Group()
  vehicle.accept(root,start,[start,target],0,true,0);vehicle.accept(root,target,[start,target],1,true,1000)
  vehicle.step(root,.1,true);assert.ok(Math.abs(root.rotation.y+Math.PI/2)<1e-8,'Vehicle body must follow the validated segment heading')
})

test('shared road endpoints fill outer turn gaps without inventing crossing nodes',()=>{
  const road=(id,start,end)=>({id,start,end,width_meters:4,status:'open',risk_score:0,name:id})
  const a=road('west',{x:40,y:50},{x:50,y:50}),b=road('south',{x:50,y:50},{x:50,y:60})
  const {patches,cuts}=roadJunctions([a,b])
  assert.equal(patches.length,1)
  const patch=createJunctionPatch(patches[0],new THREE.MeshBasicMaterial())
  patch.updateMatrixWorld(true)
  const ray=new THREE.Raycaster(new THREE.Vector3(.7,2,-.7),new THREE.Vector3(0,-1,0))
  assert.ok(ray.intersectObject(patch).length>0,'The outer elbow gap must have an actual upward-facing surface')
  assert.ok(cuts.get('west').end>=2&&cuts.get('south').start>=2)
  assert.equal(roadJunctions([a,road('cross',{x:45,y:40},{x:45,y:60})]).patches.length,0)
  assert.equal(roadJunctions([{...a,end:{...a.end,id:'upper'}},{...b,start:{...b.start,id:'lower'}}]).patches.length,0,'Distinct frozen nodes at one coordinate must not be joined visually')
})

test('asphalt UVs agree at the same world point across rotated road pieces',()=>{
  const a=new THREE.Mesh(new THREE.PlaneGeometry(4,10)),b=new THREE.Mesh(new THREE.PlaneGeometry(10,4))
  a.rotation.x=b.rotation.x=-Math.PI/2;b.rotation.z=Math.PI/2
  a.position.set(3,.008,5);b.position.copy(a.position)
  for(const mesh of [a,b]){
    alignRoadTexture(mesh)
    const p=new THREE.Vector3().fromBufferAttribute(mesh.geometry.attributes.position,0).applyMatrix4(mesh.matrixWorld)
    const uv=mesh.geometry.attributes.uv
    assert.ok(Math.abs(uv.getX(0)-p.x/3)<1e-6&&Math.abs(uv.getY(0)-p.z/3)<1e-6)
  }
})

test('acute junctions reserve curb clearance and narrow alleys have no centre line',()=>{
  const edges=[{id:'a',start:{x:40,y:50},end:{x:50,y:50},width_meters:4},
    {id:'b',start:{x:50,y:50},end:{x:40,y:51},width_meters:4}]
  const cuts=roadJunctions(edges).cuts
  assert.ok(cuts.get('a').end>10,'A very acute junction must not retain a curb across the other road')
  const street=createStreet(10,1.2,undefined,{start:2,end:2})
  const marking=street.children.find(o=>o.isInstancedMesh&&o.geometry.parameters.depth===1.5)
  assert.equal(marking.count,0)
  const roads=new RoadVisuals()
  roads.update([{...edges[0],end:edges[0].start,status:'open',risk_score:0,name:'empty'}],()=> '')
  assert.equal(roads.meshes.size,0)
  roads.dispose()
})

test('detailed doors seal the transom and park both handles outside the frozen aperture',()=>{
  const door=new ResidentialDoor(.9,.28,.1)
  door.setOpen(false);door.frame.updateMatrixWorld(true)
  const header=new THREE.Raycaster(new THREE.Vector3(0,2.33,1),new THREE.Vector3(0,0,-1))
  assert.ok(header.intersectObject(door.frame,true).length>0,'A closed compartment must not have an unmodelled hole above its frame')
  door.setOpen(true);door.frame.updateMatrixWorld(true)
  assert.ok(new THREE.Box3().setFromObject(door.leaf).max.x<-.45)
  const opening=new THREE.Raycaster(new THREE.Vector3(0,1,1),new THREE.Vector3(0,0,-1))
  assert.equal(opening.intersectObject(door.frame,true).length,0,'The declared doorway width must stay clear')
  door.setOpen(false);door.step(.1,true);assert.ok(door.leaf.rotation.y>0&&door.leaf.rotation.y<Math.PI/2)
  door.step(0,false);assert.equal(door.leaf.rotation.y,0,'Paused/history frames settle directly to authority')
  door.setOpen(true);assert.equal(door.leaf.rotation.y,Math.PI/2,'An accepted opening must not obstruct a person already allowed through')
  door.setOccupied(true);assert.equal(door.frame.userData.passageState,'occupied')
  door.frame.updateMatrixWorld(true)
  assert.equal(opening.intersectObject(door.frame,true).length,0,'Status hardware must remain outside the real doorway')
  door.setOccupied(false);assert.equal(door.frame.userData.passageState,'clear')
})

test('narrow streets and risk geometry preserve the configured physical width',()=>{
  const street=createStreet(12,1.2)
  const bounds=new THREE.Box3().setFromObject(street)
  assert.ok(bounds.max.x-bounds.min.x<=1.2+1e-6)
  const surface=street.children[0]
  assert.ok(Math.abs(surface.position.y+surface.geometry.parameters.height/2-ROAD_SURFACE_Y)<1e-6)
  const roads=new RoadVisuals()
  roads.update([{id:'narrow',name:'窄巷',start:{x:0,y:0},end:{x:0,y:12},width_meters:1.2,status:'open',risk_score:0}],()=> '')
  assert.ok(roads.meshes.get('narrow').geometry.parameters.width<=1.2)
  assert.ok(roads.meshes.get('narrow').position.y<.05,'Risk projections must not float at ankle height')
  roads.dispose()
})

test('vehicle fitting faces the authored front toward motion and wheels do not change the root',()=>{
  const model=new THREE.Group();model.position.set(3,0,8)
  const body=new THREE.Mesh(new THREE.BoxGeometry(1.2,1,3));body.position.y=.8;model.add(body)
  for(const front of [true,false])for(const side of [-1,1]){
    const wheel=new THREE.Mesh(new THREE.BoxGeometry(.1,.6,.6));wheel.name='wheel-'+(front?'front':'back')+'-'+side
    wheel.position.set(side*.55,.3,front?.9:-.9);model.add(wheel)
  }
  const wheels=fitVehicleModel(model,6.2,2.45),bounds=new THREE.Box3().setFromObject(model),size=bounds.getSize(new THREE.Vector3())
  assert.ok(size.z<=6.2+1e-6&&size.x<=2.45+1e-6&&Math.abs(bounds.min.y)<1e-6)
  assert.ok(Math.abs(bounds.getCenter(new THREE.Vector3()).x)<1e-6&&Math.abs(bounds.getCenter(new THREE.Vector3()).z)<1e-6)
  const front=wheels.find(w=>w.front).object.getWorldPosition(new THREE.Vector3()),back=wheels.find(w=>!w.front).object.getWorldPosition(new THREE.Vector3())
  assert.ok(front.z<back.z,'The vehicle must drive forwards, not tail first')
  const rootRotation=model.quaternion.clone(),position=model.position.clone()
  poseVehicleWheels(wheels,.8,.2)
  assert.ok(wheels.every(w=>w.object.userData.wheelRoll>0))
  assert.ok(model.position.equals(position)&&model.quaternion.equals(rootRotation))
  assert.throws(()=>fitVehicleModel(new THREE.Group(),6.2,2.45),/有效三维尺寸/)
})

test('packaged ambulance rear leaves open from their own hinges during boarding',async()=>{
  const {scene:model}=await readBlenderGeometry('ambulance')
  const wheels=fitVehicleModel(model,5.2,2.3)
  assert.equal(wheels.length,4)
  assert.ok(model.getObjectByName('door-left')&&model.getObjectByName('door-right'))
  const bounds=new THREE.Box3().setFromObject(model,true)
  assert.ok(Math.abs(bounds.min.y)<1e-5 && bounds.max.z-bounds.min.z<=5.20001 && bounds.max.x-bounds.min.x<=2.30001)
  assert.ok(poseAmbulanceRearDoors(model,1))
  assert.ok(model.getObjectByName('door-left').rotation.y<0)
  assert.ok(model.getObjectByName('door-right').rotation.y>0)
  poseAmbulanceRearDoors(model,0)
  assert.ok(Math.abs(model.getObjectByName('door-left').rotation.y)<1e-8)
  assert.ok(Math.abs(model.getObjectByName('door-right').rotation.y)<1e-8)
})

test('gas hardware stays inside the counter depth and stops below the hood',()=>{
  for(const depth of [.224,.64,.8]){
    const valve=createGasValve(depth),bounds=new THREE.Box3().setFromObject(valve.group)
    assert.ok(bounds.min.z>=-depth/2-1e-6&&bounds.max.z<=depth/2+1e-6)
    assert.ok(bounds.max.y<.36,'A pipe must not continue into the hood above the valve')
    assert.equal(valve.handle.name,'gas-isolation-lever')
    assert.equal(valve.group.children.filter(part=>part.name==='gas-pipe-clamp').length,2)
    valve.setClosed(false);valve.setClosed(true)
    valve.step(.1,true)
    assert.ok(valve.handle.rotation.z>0&&valve.handle.rotation.z<Math.PI/2)
    valve.step(0,false)
    assert.equal(valve.handle.rotation.z,Math.PI/2)
    assert.equal(valve.group.userData.confirmedState,'closed')
  }
})

test('stretcher crew, gait and equipment fit the route profile without moving its root',()=>{
  const root=createStretcher();root.position.y=.014
  const position=root.position.clone(),rotation=root.quaternion.clone()
  for(const seconds of [0,.2,.6,1,3]){
    poseStretcher(root,.08,seconds,true)
    const bounds=new THREE.Box3().setFromObject(root)
    assert.ok(bounds.min.x>=-.4&&bounds.max.x<=.4,'Equipment must fit an 0.8 m assembly connector')
    assert.ok(bounds.min.z>=-2&&bounds.max.z<=2,'Walking feet are part of the crew envelope')
    // A rotated wheel's bounding box encloses empty corners below its circular
    // tread. Inspect actual surface vertices rather than that loose box.
    let ground=Infinity
    root.traverse(object=>{
      const vertices=object.geometry?.attributes.position
      if(vertices)for(let index=0;index<vertices.count;index++)ground=Math.min(ground,new THREE.Vector3().fromBufferAttribute(vertices,index).applyMatrix4(object.matrixWorld).y)
    })
    assert.ok(ground>=-1e-6,`Castors and rescuers stand on the same ground: ${ground}`)
    assert.ok(root.position.equals(position)&&root.quaternion.equals(rotation))
    for(const helper of root.userData.helpers){
      assert.equal(helper.userData.limbs[0].rotation.x,helper.userData.stretcherEnd*.5)
      assert.equal(helper.userData.limbs[2].rotation.x,helper.userData.stretcherEnd*.5)
    }
  }
  assert.ok(root.userData.wheels.every(wheel=>wheel.userData.roll!==0))
  for(const name of ['restraint-strap','strap-buckle','raised-side-rail','pillow'])assert.ok(root.getObjectByName(name))
})

test('historical heading follows the confirmed segment and ignores disconnected routes',()=>{
  const route=[new THREE.Vector3(0,0,0),new THREE.Vector3(10,0,0),new THREE.Vector3(10,0,10)]
  assert.equal(routeHeading(new THREE.Vector3(5,0,0),route),-Math.PI/2)
  assert.equal(routeHeading(new THREE.Vector3(10,0,5),route),-Math.PI)
  assert.equal(routeHeading(new THREE.Vector3(8,0,6),route),undefined)
  assert.equal(routeHeading(new THREE.Vector3(),[new THREE.Vector3(),new THREE.Vector3()]),undefined)
})

test('pickup crew meets the waiting resident and historical views use the actual crew position',()=>{
  const visuals=new RescueVisuals(()=>{})
  const action={action_id:'pickup-1',action:'load',resident_id:'r1',starts_at_seconds:0,approach_seconds:4,duration_seconds:16,remaining_seconds:14,
    pickup_points:[{x:28,y:25},{x:25,y:25}],reason:'担架组正前往集合点接人'}
  const vehicle={id:'a1',x:25,y:25,service:action}
  const resident={id:'r1',label:'居民1',x:28,y:25,medical_transfer:{phase:'pickup',vehicle_id:'a1'}}
  visuals.update([vehicle],[resident],2,false)
  const root=visuals.layer.getObjectByName('medical-stretcher-team')
  assert.ok(Math.abs(root.position.x+23.5)<1e-6)
  assert.equal(root.rotation.y,-Math.PI/2)
  assert.equal(root.userData.patient.visible,false,'The waiting resident is not simultaneously shown on an empty approaching stretcher')
  assert.equal(root.userData.selection.x,26.5,'Inspecting the crew must locate the crew, not its future destination')
  visuals.update([{...vehicle,service:{...action,action_id:'pickup-2'}}],[{...resident,x:27,medical_transfer:{phase:'loading',vehicle_id:'a1'}}],6,false)
  assert.equal(root.userData.patient.visible,true)
  assert.equal(root.position.x,-23)
  visuals.update([{...vehicle,service:null}],[resident],16,false)
  assert.equal(root.visible,false)
  visuals.dispose()
})

test('confirmed boarding folds the carriage while helpers remain beside the vehicle',()=>{
  const visuals=new RescueVisuals(()=>{})
  const action={action_id:'boarding-1',action:'load',resident_id:'r1',starts_at_seconds:0,approach_seconds:4,
    duration_seconds:16,ends_at_seconds:16,remaining_seconds:4,
    pickup_points:[{x:30,y:25},{x:28,y:25}],loading_position:{x:28,y:25},boarding_position:{x:25,y:25},reason:'车边装载'}
  const vehicle={id:'a1',x:25,y:25,service:action}
  const resident={id:'r1',label:'居民1',x:26.5,y:25,medical_transfer:{phase:'boarding',vehicle_id:'a1'}}
  visuals.update([vehicle],[resident],12,false)
  const root=visuals.layer.getObjectByName('medical-stretcher-team')
  assert.equal(root.userData.boarding,.5)
  assert.ok(root.userData.carriage.position.length()>1)
  assert.ok(root.userData.helpers.every(helper=>helper.parent===root))
  visuals.step(.016,false,12,true)
  const leg=root.getObjectByName('folding-leg')
  assert.ok(leg.scale.y<1,'The confirmed boarding phase must physically fold the stretcher legs')
  visuals.dispose()
})

test('water effects freeze at historical drill time and stopped actions release their meshes',()=>{
  const visuals=new RescueVisuals(()=>{}),action={action_id:'spray-1',action:'spray',remaining_seconds:30,target:{x:40,y:25},water_source:{x:24,y:25}}
  visuals.update([{id:'f1',x:25,y:25,service:action}],[],12,false)
  visuals.step(.016,false,200,true)
  const drops=visuals.layer.children[0].children.find(object=>object.isInstancedMesh),matrix=new THREE.Matrix4()
  drops.getMatrixAt(0,matrix);const frozen=matrix.clone()
  visuals.step(.016,false,1000,true);drops.getMatrixAt(0,matrix)
  assert.ok(matrix.equals(frozen),'Paused water must not advance with wall time or reset to its start')
  let disposed=false;drops.geometry.addEventListener('dispose',()=>{disposed=true})
  visuals.update([{id:'f1',x:25,y:25,service:null}],[],13,false)
  assert.equal(visuals.layer.children.length,0)
  assert.equal(disposed,true)
  visuals.dispose()
})

test('parked Blender ladders keep the basket and all four sections outside both cornices', async () => {
  const { BlenderVehicle } = await load('blenderVehicle')
  const truck = await readBlenderGeometry('truck')
  const south = new BlenderVehicle(truck,true,true)
  const west = new BlenderVehicle({scene:truck.scene.clone(true),animations:truck.animations},true,true)
  const box = new THREE.Box3()
  for (const rig of [south,west]) {
    const base = new THREE.Group()
    const isSouth = rig === south
    base.rotation.y = isSouth ? -Math.PI/2 : Math.PI
    base.position.set(...(isSouth ? [23.4,.014,42.4] : [-42.4,.014,-23.4]))
    base.add(rig.body)
    rig.limitSlewForBay()
    const tower = rig.body.getObjectByName('转台回转')
    assert.ok(tower && rig.basket)
    rig.seek(19)
    box.setFromObject(base,true)
    assert.ok(box.getCenter(new THREE.Vector3()).setY(.014).distanceTo(base.position) < .02)
    const size = box.getSize(new THREE.Vector3())
    assert.ok((isSouth ? size.z : size.x) < 3.94)
    assert.ok((isSouth ? size.x : size.z) < 14.94)
    let height = 0
    for (let frame=19*60; frame<=40*60; frame++) {
      rig.seek(frame/60)
      base.updateMatrixWorld(true)
      box.setFromObject(tower)
      const gap = isSouth ? box.min.z - 32.16 : -31.45 - box.max.x
      assert.ok(gap > 2.5, 'Insufficient roof clearance at frame '+frame)
      height = Math.max(height,rig.basket.getWorldPosition(new THREE.Vector3()).y)
    }
    assert.ok(height > 19.5, 'Full reach should be preserved')
    rig.dispose()
  }
})

test('curved carriageways retain islands, dropped kerbs and independent risk strips',async()=>{
  const {curbStones}=await load('roadFinish')
  const {markingSpan,roadDistance}=await load('roadSurface')
  const points=[{x:20,y:20},{x:50,y:20},{x:50,y:50},{x:20,y:50}]
  const roads=points.map((start,i)=>({id:String(i),start,end:points[(i+1)%4],width_meters:4}))
  let loops=[]
  const deck=createRoadPavement(roads,roadJunctions(roads).patches,new THREE.MeshBasicMaterial(),value=>{loops=value})
  assert.equal(loops.length,2)
  assert.ok(loops.every(loop=>loop.length>8),'Both sides of a corner should be curved')
  const cast=(x,y)=>new THREE.Raycaster(new THREE.Vector3(x-50,5,y-50),new THREE.Vector3(0,-1,0)).intersectObject(deck)
  assert.equal(cast(36,36).length,0,'No asphalt inside the island')
  assert.equal(cast(20.3,20.7).length,1)
  const path={start:{x:32,y:14},end:{x:32,y:20},width_meters:1.4}
  const curbs=curbStones(loops,roads,[path])
  assert.ok(curbs.length>100)
  for(const matrix of curbs){
    const p={x:matrix.elements[12]+50,y:matrix.elements[14]+50}
    assert.ok(roadDistance(p,path)>1.1)
    assert.ok(roads.every(e=>roadDistance(p,e)>2))
  }
  const fork={...roads[0],end:{x:50,y:34}}
  const left=markingSpan(roads[0],[roads[0],fork],1.5)
  const right=markingSpan(roads[0],[roads[0],fork],-1.5)
  assert.ok(left.length>right.length+3,'Avoid stripes crossing at the merge')
})

test('residential exteriors scale uniformly and respect frozen routes',async()=>{
  const {residentialLayout,residentialSizes}=await load('residentialLayout')
  const {fitResidence}=await load('blenderAssets')
  const objects=[{id:'home',type:'building',x:50,y:40,width:8.5,depth:8}]
  const roads=[{start:{x:20,y:45.6},end:{x:80,y:45.6},width_meters:3}]
  const original=JSON.stringify(objects)
  const display=residentialLayout({objects,roads}).get('home')
  assert.equal(JSON.stringify(objects),original)
  assert.ok(display.y+display.depth/2<44.1)
  const [width,height,depth]=residentialSizes[display.variant]
  const model=new THREE.Group()
  model.add(new THREE.Mesh(new THREE.BoxGeometry(width,height,depth)))
  fitResidence(model,display.width,display.depth)
  assert.equal(model.scale.x,model.scale.y)
  assert.equal(model.scale.z,model.scale.y)
  const box=new THREE.Box3().setFromObject(model)
  assert.ok(Math.abs(box.min.y)<1e-5&&Math.abs(box.max.y-display.height)<1e-4)
})

test('kitchen retains both wood UV layers, distinct wear masks and textured leaves',async()=>{
  const file=await readFile(new URL('../public/assets/blender/kitchen.glb',import.meta.url))
  const doc=JSON.parse(file.subarray(20,20+file.readUInt32LE(12)).toString())
  const maps=JSON.parse(await readFile(new URL('../public/assets/blender/originals/kitchen.json',import.meta.url),'utf8'))
  const original=tex=>maps[doc.images[doc.textures[tex.index].extensions.EXT_texture_webp.source].name]
  const timber=doc.materials.filter(m=>m.name.startsWith('旧红木 · 实色磨损'))
  assert.equal(timber.length,5)
  for(const m of timber){
    const {baseColorTexture:wood,metallicRoughnessTexture:mask}=m.pbrMetallicRoughness
    assert.equal(wood.texCoord??0,0)
    assert.equal(mask.texCoord,1)
    assert.equal(m.emissiveTexture.texCoord,1)
    const files=[wood,mask,m.emissiveTexture].map(original)
    assert.ok(files.every(Boolean))
    assert.equal(new Set(files).size,3)
  }
  assert.equal(doc.materials.filter(m=>m.name.startsWith('绿萝叶')&&m.pbrMetallicRoughness?.baseColorTexture).length,6)
})

const { planKitchen }=await load('kitchenLayout')
const { stoveCamera }=await load('indoorGeometry')

test('fitted kitchens have distinct furnishings, keep the wok on the ignition anchor and respect routes',()=>{
  const {simulation}=kitchenPreview()
  const indoor=simulation.environment.indoor, paths=simulation.spatial_network.edges
  for (const side of ['east','west']) {
    const room=indoor.zones.find(zone=>zone.id==='indoor:home:2:'+side)
    const layout=indoor.equipment_layouts.find(item=>item.room_id===room.id)
    const plan=planKitchen(room,layout,paths,side==='west')
    const names=plan.map(part=>part.name)
    assert.equal(names.includes('dining'),side==='east')
    assert.equal(names.includes('dresser'),side==='west')
    assert.ok(names.includes('fridge') && names.includes('sink'))
    const burner=plan.find(part=>part.name==='burner')
    const [x,y,z]=burner.position,[sx,sy,sz]=burner.scale
    const fire=layout.stove.ignition_position
    assert.ok(Math.abs(x+room.x+sx*1.68-fire.x)<1e-6)
    assert.ok(Math.abs(y+room.height+sy*.979-fire.height)<1e-6)
    assert.ok(Math.abs(z+room.y+sz*.322-fire.y)<1e-6)
    assert.deepEqual(planKitchen(room,layout,[{start:layout.stove.position,end:layout.stove.position,width_meters:.9}]),[])
    const compact=planKitchen({...room,width:2.6,depth:2.1},undefined,[])
    assert.ok(!compact.some(part=>part.name==='dining'||part.name==='dresser'))
    for(const aspect of [.5,2.2]){
      const frame=stoveCamera(room,fire,aspect)
      const camera=new THREE.PerspectiveCamera(48,aspect,.1,400)
      camera.position.copy(frame.position);camera.lookAt(frame.target);camera.updateMatrixWorld()
      const p=new THREE.Vector3(fire.x,fire.height,fire.y).project(camera)
      assert.ok(Math.abs(p.x)<.6 && Math.abs(p.y)<.6)
    }
  }
})

test('door threshold and jambs meet the floor without obstructing the open doorway',()=>{
  const door=new ResidentialDoor(.9,.28,.1)
  door.setOpen(true)
  door.frame.updateMatrixWorld(true)
  const down=new THREE.Raycaster(new THREE.Vector3(0,.12,.08),new THREE.Vector3(0,-1,0))
  const threshold=down.intersectObject(door.frame,true).find(hit=>hit.object!==door.clearance)
  assert.ok(threshold && threshold.point.y>=0 && threshold.point.y<.02)
  for (const side of [-1,1]) {
    const base=new THREE.Raycaster(new THREE.Vector3(side*.55,.03,.3),new THREE.Vector3(0,0,-1))
    assert.ok(base.intersectObject(door.frame,true).length>0)
  }
})


test('patrol footprint follows live anchor, clips at walls and keeps the old evidence ray fixed',async()=>{
  const {PatrolCoverage,rangeToObstacle}=await load('patrolCoverage')
  assert.equal(rangeToObstacle([0,0],1,0,10,[{left:4,right:5,top:-1,bottom:1,height:3}]),4)
  assert.equal(rangeToObstacle([0,0],0,1,10,[{left:4,right:5,top:-1,bottom:1,height:3}]),10)
  const point=(x,y,h=0)=>new THREE.Vector3(x-50,h,y-50)
  const layer=new PatrolCoverage()
  const sample={at:2,sequence:3,radius_m:10,fov_deg:90,sensor_xy_m:[15,20],heading_deg:0,
    target_xy_m:[23,20],first_intersection_xy_m:[19,20],required_hits:3,reason:'occluded'}
  const car={robot_id:'R-01',sensor_xy_m:[16,20],heading_deg:0,last_sample:sample,
    route:[{xy:[15,20],at:2},{xy:[18,20],at:5}],visible_polygon_xy_m:[[16,20],[20,16],[20,24]]}
  const data={...car,sensor_active:true,vehicles:[car],radius_m:10,fov_deg:90,coverage:[[0,5]],
    bounds_m:[100,100],state:'surveying',covered_m2:5}
  layer.update(data,point,3)
  assert.equal(layer.group.getObjectByName('live-R-01').position.x,-34)
  const ray=layer.group.getObjectByName('evidence-R-01')
  assert.equal(ray.geometry.attributes.position.getX(0),-35)
  assert.equal(ray.geometry.attributes.position.getX(1),-31)
  const count=layer.group.children.length
  for(let i=0;i<200;i++){
    layer.update({...data,vehicles:[{...car,sensor_xy_m:[17+i*.001,20]}]},point,4)
    layer.step(i/60,true)
  }
  assert.equal(layer.group.children.length,count)
  assert.equal(layer.group.getObjectByName('evidence-R-01').geometry.attributes.position.getX(0),-35)
  layer.dispose()
  assert.equal(layer.group.children.length,0)
})

test('patrol motion uses the timed corner and reverse pivot without extrapolating or moving after pause',async()=>{
  const {PatrolMotion}=await load('patrolMotion')
  const motion=new PatrolMotion()
  const actor=new THREE.Group(),point=(x,y)=>new THREE.Vector3(x-50,0,y-50)
  const route=[{at:0,xy:[20,20]},{at:1,xy:[21,20]},{at:2,xy:[21,21]},{at:3,xy:[21,20]}]
  const car=(i,heading_deg)=>({robot_id:'R-01',route,sensor_xy_m:route[i].xy,heading_deg})
  motion.accept(actor,car(0,0),0,true,point,0)
  motion.accept(actor,car(2,-90),2,true,point,1000)
  motion.step(actor,true,1500)
  assert.deepEqual(actor.position.toArray(),[-29,0,-30])
  assert.ok(Math.abs(actor.rotation.y+Math.PI)<.00001)
  motion.accept(actor,car(2,-90),2,true,point,1500)
  motion.step(actor,true,2200)
  assert.deepEqual(actor.position.toArray(),[-29,0,-29])
  assert.equal(actor.rotation.y,0)
  motion.accept(actor,car(3,-90),3,true,point,2300)
  motion.step(actor,false,2301)
  assert.deepEqual(actor.position.toArray(),[-29,0,-30])
  motion.accept(actor,car(0,0),0,true,point,2350)
  assert.deepEqual(actor.position.toArray(),[-30,0,-30])
})

test('a moving second patrol robot clips the live fan at its displayed body',async()=>{
  const {PatrolCoverage}=await load('patrolCoverage')
  const point=(x,y)=>new THREE.Vector3(x-50,0,y-50)
  const cars=[10,19].map((x,i)=>({robot_id:'R-0'+(i+1),route:[],sensor_xy_m:[x,10],heading_deg:0}))
  const layer=new PatrolCoverage()
  layer.update({...cars[0],sensor_active:true,vehicles:cars,radius_m:10,fov_deg:90,coverage:[],
    bounds_m:[100,100],vehicle_occlusion:true,state:'surveying',covered_m2:0},point,1)
  const actors=new Map(cars.map(c=>{
    const actor=new THREE.Group()
    actor.position.copy(point(...c.sensor_xy_m))
    actor.rotation.y=-Math.PI/2
    return [c.robot_id,actor]
  }))
  actors.get('R-02').position.x=-35
  layer.step(0,false,actors)
  const ray=layer.group.getObjectByName('live-R-01').children.at(-1)
  assert.ok(Math.abs(ray.geometry.attributes.position.getX(1)-4.35)<.001)
  layer.dispose()
})

test('private patrol evidence must belong to the displayed drill, time and measurement',async()=>{
  const {attachEvidence,observationAt}=await load('../domain/patrol')
  const sample={sequence:23,at:13,robot_id:'R-01',consecutive_hits:2,required_hits:3}
  const live={vehicles:[{robot_id:'R-01',sensor_xy_m:[12,12],last_sample:sample}],last_sample:sample,route_revision:2,state:'surveying',target_xy_m:null}
  const reading={...sample,target_xy_m:[10,10],observations:[{hazard_id:'h2',target_xy_m:[15,19],consecutive_hits:1}]}
  const report={...live,drill_id:'B',at_seconds:14,target_xy_m:[10,10],vehicles:[{...live.vehicles[0],sensor_xy_m:[13,13],last_sample:reading}],samples:[reading]}
  assert.equal(attachEvidence(live,report,'A',14,'h2'),null)
  assert.equal(attachEvidence(live,report,'B',15,'h2'),null)
  assert.equal(attachEvidence(live,{...report,last_sample:{...reading,sequence:22}},'B',14,'h2'),null)
  const result=attachEvidence(live,report,'B',14,'h2')
  assert.deepEqual(result.vehicles[0].sensor_xy_m,[12,12])
  assert.deepEqual(result.vehicles[0].last_sample.target_xy_m,[15,19])
  assert.equal(result.vehicles[0].last_sample.sequence,23)
  assert.equal(observationAt(reading,'h2').consecutive_hits,1)
  assert.equal(live.target_xy_m,null)
})

test('patrol setup can locate a household by building and floor before choosing the first outdoor point',async()=>{
  const {populationIssue,defaultPopulationProfile}=await load('../domain/population')
  const profile={...defaultPopulationProfile(3),placed_members:[{building_id:'home',floor:12,age:78},{building_id:'home',floor:12,age:7}]}
  assert.equal(populationIssue(profile,3),'')
  const {surveyMapView}=await load('../domain/patrol')
  const site={objects:[{id:'home',type:'building',floors:12,name:'A',x:10,y:5}],nodes:[{id:'a',x:12,y:7},{id:'b',x:19,y:19}],
    edges:[{id:'e',start_node_id:'a',end_node_id:'b',status:'open',width_meters:4}],bounds_m:[100,100]}
  const base=surveyMapView(site,'19:00',['e'])
  assert.equal(base.world.objects[0].entry.x,12)
  assert.equal(base.road_network.edges[0].status,'blocked')
  assert.equal(base.world.fire_source,undefined)
  assert.equal(base.patrol,undefined)
  assert.equal(base.fire.intensity,0)
  assert.equal(site.edges[0].status,'open')
})

test('patrol scan uses a tapered sweep with a low-opacity footprint and range graduations',async()=>{
  const {PatrolCoverage}=await load('patrolCoverage')
  const layer=new PatrolCoverage()
  const data={robot_id:'R-01',route:[],sensor_xy_m:[20,20],heading_deg:90,sensor_active:true,
    radius_m:12,fov_deg:135,coverage:[[1,8]],bounds_m:[100,100],state:'surveying',covered_m2:8}
  layer.update(data,(x,y)=>new THREE.Vector3(x-50,0,y-50),2)
  const fan=layer.group.getObjectByName('live-R-01')
  const visible=fan.getObjectByName('visibility-gradient')
  assert.ok(visible?.material?.isShaderMaterial)
  assert.ok(visible.material.uniforms.baseOpacity.value<=.12)
  assert.ok(fan.getObjectByName('range-graduations').geometry.attributes.position.count>30)
  layer.step(2,true)
  const bearing=visible.material.uniforms.sweep.value
  layer.step(2.5,true)
  assert.notEqual(visible.material.uniforms.sweep.value,bearing)
  layer.step(3,false)
  assert.equal(visible.material.uniforms.running.value,0)
  layer.dispose()
})

test('the packaged southern accordion gate folds clear of its right post and both portals fit 7 m lanes',async()=>{
  const {fitDetailedExit,createExitMarker}=await load('exitMarker')
  for(const name of ['gatesouth','gatenorth']){
    const {scene}=await readBlenderGeometry(name)
    const roads=[{start:{x:50,y:50},end:{x:50,y:70},width_meters:7}]
    const {group}=createExitMarker(roads[0].start,roads)
    assert.ok(fitDetailedExit(scene,group,roads,[]),name+' must not be silently discarded for a fallback arch')
    const frames=[],posts=[]
    scene.traverse(node=>{
      if(node.name.startsWith('收拢伸缩门框'))frames.push(new THREE.Box3().setFromObject(node,true))
      if(node.name.startsWith('门柱主骨'))posts.push(new THREE.Box3().setFromObject(node,true))
    })
    assert.equal(posts.length,2)
    if(name==='gatesouth'){
      assert.ok(frames.length>=5)
      assert.ok(frames.every(f=>posts.every(p=>!p.intersectsBox(f))),'stowed gate intersected a structural pier')
    }
    assert.ok(scene.getObjectByName('车牌识别镜头'))
    assert.ok(scene.getObjectByName('岗亭_值班台与灯具')||scene.getObjectByName('岗亭·值班台与灯具')||scene.getObjectByName('岗亭值班台'))
  }
})

test('ambulance lightbar feet land on the roof and lighting is driven on the authored lenses',async()=>{
  const {scene}=await readBlenderGeometry('ambulance')
  const base=scene.getObjectByName('警灯底座'),roof=scene.getObjectByName('高顶围板')
  assert.ok(base&&roof)
  const mount=new THREE.Box3().setFromObject(base,true),cap=new THREE.Box3().setFromObject(roof,true)
  assert.ok(mount.min.z>cap.min.z&&mount.max.z<cap.max.z&&Math.abs(mount.min.y-cap.max.y)<.008,'lightbar is floating beyond the roof')
  const {setResponseLighting,collectResponseLenses}=await load('responseLighting')
  const materials=collectResponseLenses(scene)
  assert.ok(materials.left.length&&materials.right.length)
  const fallback={visible:true}, vehicle={state:'moving'}
  setResponseLighting(fallback,materials,vehicle,true,true,0)
  assert.equal(fallback.visible,false)
  const value=materials.left[0].emissiveIntensity
  setResponseLighting(fallback,materials,vehicle,true,true,.35)
  assert.notEqual(materials.left[0].emissiveIntensity,value)
  setResponseLighting(fallback,materials,{state:'arrived'},true,true,1)
  assert.equal(fallback.visible,false)
  assert.ok(materials.left[0].emissiveIntensity<1)
  setResponseLighting(fallback,null,vehicle,true,true,1)
  assert.equal(fallback.visible,true)
})

test('exit markings may touch the lane only when low, tagged and clear of building footprints',async()=>{
  const {fitDetailedExit,createExitMarker}=await load('exitMarker')
  const roads=[{start:{x:50,y:50},end:{x:50,y:65},width_meters:4}]
  const {group}=createExitMarker(roads[0].start,roads)
  const model=new THREE.Group(),bump=new THREE.Mesh(new THREE.BoxGeometry(3,.04,.3))
  bump.position.set(0,.028,4)
  model.add(bump)
  assert.equal(fitDetailedExit(model,group,roads,[]),false)
  bump.userData.road_surface=true
  assert.equal(fitDetailedExit(model,group,roads,[]),true)
  assert.equal(fitDetailedExit(model,group,roads,[{x:50,y:54,width:5,depth:2}]),false)
  bump.position.y=.07
  assert.equal(fitDetailedExit(model,group,roads,[]),false)
})

test('plate readers stand apart from both gate drives and the stone plinths',async()=>{
  for(const name of ['gatesouth','gatenorth']){
    const {scene}=await readBlenderGeometry(name)
    const readers=[],foundations=[]
    scene.updateMatrixWorld(true)
    scene.traverse(node=>{
      if(node.name.startsWith('门禁识别箱'))readers.push(new THREE.Box3().setFromObject(node,true))
      if(/^(道闸驱动箱|伸缩门机头|机制混凝土台基|岗亭防潮台基)/.test(node.name))foundations.push(new THREE.Box3().setFromObject(node,true))
    })
    assert.equal(readers.length,2)
    assert.equal(foundations.length,4)
    assert.ok(readers.every(r=>foundations.every(s=>!s.intersectsBox(r))),name+' reader embedded in gate')
  }
})

test('response models retain their mechanical assemblies within a real-time draw budget',async()=>{
  for(const [name,budget] of [['ambulance',95],['gatenorth',130],['gatesouth',160]]){
    const {scene}=await readBlenderGeometry(name)
    let calls=0,triangles=0
    scene.traverse(node=>{
      if(!node.isMesh)return
      calls++
      triangles+=(node.geometry.index?.count??node.geometry.attributes.position.count)/3
    })
    assert.ok(calls<=budget,name+' needs '+calls+' separate draws')
    assert.ok(triangles<=112000,name+' triangle budget exceeded '+triangles)
    if(name==='ambulance'){
      for(const part of ['wheel-front-left','wheel-front-right','wheel-back-left','wheel-back-right','door-left','door-right']){
        const assembly=scene.getObjectByName(part)
        assert.ok(assembly)
        const size=new THREE.Box3().setFromObject(assembly,true).getSize(new THREE.Vector3())
        assert.ok(size.y>(part.startsWith('wheel')?.73:1.8),part+' missing geometry')
      }
    }
  }
})

test('close-up cameras retain the selected local heading and frame both piers on a narrow canvas',async()=>{
  const {responseCamera}=await load('responseCamera')
  const root=new THREE.Group()
  root.position.set(3,0,2)
  const front=responseCamera('vehicle',root,1.75)
  const rear=responseCamera('rear',root,1.75)
  assert.ok(front.position.z<2 && rear.position.z>2)
  root.rotation.y=Math.PI/2
  const rotated=responseCamera('vehicle',root,1.75)
  assert.ok(rotated.position.x<3)
  assert.deepEqual(root.position.toArray(),[3,0,2])
  for(const aspect of [.85,1.7,2.7]){
    const {fov,position,target}=responseCamera('gate',root,aspect)
    const cam=new THREE.PerspectiveCamera(fov,aspect,.1,400)
    cam.position.copy(position);cam.lookAt(target);cam.updateMatrixWorld(true)
    for(const x of [-7,7.5])for(const y of [0,5.91]){
      const p=root.localToWorld(new THREE.Vector3(x,y,0)).project(cam)
      assert.ok(Math.abs(p.x)<1&&Math.abs(p.y)<1)
    }
  }
})

test('simultaneous patrol loads keep both Blender models at their own anchors with independent lamp state',async()=>{
  const {ActorAssets}=await load('actorAssets')
  const library=new ActorAssets()
  const patrol=await readBlenderGeometry('patrol')
  const [a,b]=[new THREE.Group(),new THREE.Group()]
  a.position.set(12,0,12);b.position.set(30,0,18)
  const lamp=patrol.scene.getObjectByProperty('isMesh',true)
  lamp.material=new THREE.MeshStandardMaterial({name:'警灯 · 发光单元'})
  library.load=async()=>patrol
  await Promise.all([library.robot(a),library.robot(b)])
  const first=new THREE.Box3().setFromObject(a,true),second=new THREE.Box3().setFromObject(b,true)
  assert.ok(!first.isEmpty()&&!second.isEmpty(),'Loading R-02 detached the active R-01 Blender body')
  assert.ok(first.getCenter(new THREE.Vector3()).distanceTo(a.position)<1.5)
  assert.ok(second.getCenter(new THREE.Vector3()).distanceTo(b.position)<1.5)
  assert.equal(a.userData.assetModelStatus,'ready')
  assert.equal(b.userData.assetModelStatus,'ready')
  assert.notEqual(a.children[0].children[0],b.children[0].children[0])
  assert.equal(patrol.scene.parent,null)
  library.updateRobot(a,1,'scanning',true,.11)
  library.updateRobot(b,0,'idle',false,.11)
  const lens=root=>root.getObjectByProperty('isMesh',true).material
  assert.notEqual(lens(a),lens(b))
  assert.ok(lens(a).emissiveIntensity>lens(b).emissiveIntensity)
  library.dispose()
  assert.equal(a.children.length+b.children.length,0)
})

test('inspection lighting keeps day and night distinct and hides signs before they cover nearby models',async()=>{
  const {detailVisibility,vehicleShadow}=await load('sceneDetail')
  assert.equal(detailVisibility(12,false).labels,false)
  assert.equal(detailVisibility(14,false).sky,1)
  assert.equal(detailVisibility(90,false).sky,0)
  assert.equal(detailVisibility(8,true).sky,0)
  assert.equal(detailVisibility(60,false).labels,true)
  const plane=vehicleShadow(2.05,5.2)
  assert.equal(plane.material.depthWrite,false)
  const bounds=new THREE.Box3().setFromObject(plane,true).getSize(new THREE.Vector3())
  assert.ok(bounds.x<2.301&&bounds.z<=5.21&&bounds.y<.001)
})

test('walking across a current flame is never interpolated, even on a repeated snapshot',async()=>{
  const {crossesFlame}=await load('actorMotion')
  const motion=new ActorMotion(), actor=new THREE.Group()
  const point=(x,z,y=0)=>new THREE.Vector3(x,y,z)
  const limits=[{position:point(0,0),radius:1.2}]
  const a=point(-2,0), b=point(2,0), path=[a,point(-1.5,1.5),point(1.5,1.5),b]
  assert.equal(crossesFlame([a,b],limits),true)
  assert.equal(crossesFlame([point(0,0),b],limits),false,'Actors engulfed by a new fire may exit')
  assert.equal(crossesFlame([point(-2,0,3.2),point(2,0,3.2)],limits),false,'An upstairs walk stays clear')
  assert.equal(crossesFlame([point(-2,0,-1),point(2,0,.8)],limits),true)
  assert.equal(crossesFlame(path,limits),false)
  motion.accept(actor,a,[a,b],0,true,0)
  motion.accept(actor,b,[b],1,true,1000,[a,b])
  assert.ok(actor.position.equals(a))
  motion.accept(actor,b,[b],1,true,1100,[a,b],[],limits)
  assert.ok(actor.position.equals(b))
  assert.equal(motion.step(actor,.5,true),0)
  motion.clear()
  motion.accept(actor,a,path,0,true,0)
  motion.accept(actor,b,[b],1,true,1000,path,[],limits)
  for(let i=0;i<60;i++){
    motion.step(actor,1/60,true)
    assert.ok(actor.position.length()>=1.2)
  }
  assert.ok(actor.position.distanceTo(b)<1e-6)
})

test('signs leave room for burning objects and entrances in compact and full views',async()=>{
  const {placeSceneLabels}=await load('sceneLabels')
  const camera=new THREE.PerspectiveCamera(44,1.8,.05,400)
  camera.position.set(0,0,40)
  camera.lookAt(0,0,0)
  const signs=[0,1,2].map(priority=>{
    const sprite=new THREE.Sprite()
    Object.assign(sprite.userData,{labelPriority:priority,aspect:2.5})
    return sprite
  })
  const viewport=new THREE.Vector2(900,500)
  for(const compact of [false,true]){
    const flame=new THREE.Vector3()
    placeSceneLabels(camera,viewport,signs,[flame],compact)
    const visible=signs.filter(s=>s.visible)
    assert.ok(visible.length>=1 && visible[0].userData.labelPriority===2)
    const h=compact?22:26
    const offsets=visible.map(s=>(s.center.y-.5)*h)
    for(const offset of offsets)assert.ok(Math.abs(offset)>h)
    for(let i=1;i<offsets.length;i++)assert.ok(Math.abs(offsets[i]-offsets[i-1])>=h+3)
    placeSceneLabels(camera,viewport,signs,[],compact)
    assert.equal(signs.filter(s=>s.visible).length,3)
    assert.equal(signs[0].center.y,.5)
    assert.ok(Math.abs(signs[0].scale.y*camera.projectionMatrix.elements[5]*viewport.y/(2*40)-h)<1e-6)
  }
  camera.position.set(0,0,-5)
  placeSceneLabels(camera,viewport,signs,[],false)
  assert.ok(!signs.some(s=>s.visible))
})

test('the mounted nozzle follows the ballistic tangent in world space on a turned truck',async()=>{
  const {flightTime,jetDirection,jetPosition,WaterJet}=await load('waterJet')
  const {createWaterMonitor}=await load('firetruckEquipment')
  const monitor=createWaterMonitor(), truck=new THREE.Group()
  truck.rotation.y=-1.15
  truck.position.set(-4,2.4,3)
  truck.add(monitor.group)
  const jet=new WaterJet(new THREE.Group())
  const geometry=jet.core.geometry, positions=geometry.getAttribute('position')
  const vector=()=>new THREE.Vector3()
  for(const target of [new THREE.Vector3(11,.14,6),new THREE.Vector3(-8,6,-6),new THREE.Vector3(-4,9,3)]) {
    monitor.aim(target)
    const start=monitor.muzzle.getWorldPosition(vector()), flight=flightTime(start,target)
    const axis=new THREE.Vector3(0,1,0).applyQuaternion(monitor.muzzle.getWorldQuaternion(new THREE.Quaternion()))
    assert.ok(axis.dot(jetDirection(vector(),start,target,0,flight))>.99999)
    assert.ok(jetPosition(vector(),start,target,0,flight).equals(start))
    assert.ok(jetPosition(vector(),start,target,1,flight).distanceTo(target)<1e-9)
    const mid=jetPosition(vector(),start,target,.5,flight)
    assert.ok(mid.y>(start.y+target.y)/2)
    jet.pose(start,target,15.1)
    assert.equal(jet.core.geometry,geometry)
    assert.ok(positions.array.every(Number.isFinite))
    const version=positions.version
    jet.pose(start,target,15.1)
    assert.equal(positions.version,version,'paused snapshots never rebuild the stream')
  }
})

test('a moving target reuses the stream while selecting another hazard releases the old geometry',()=>{
  const muzzle=new THREE.Vector3(0,2,0), impact=new THREE.Vector3(13,.2,2)
  const service={action_id:'start-1',action:'spray',remaining_seconds:42,hazard_id:'tree',
    target:{x:63,y:52},water_source:{x:50,y:53}}
  const vehicle={id:'firetruck',x:50,y:50,state:'arrived',service}
  const visuals=new RescueVisuals(()=>{},()=>({muzzle,pump:new THREE.Vector3(0,.8,0)}),
    ({hazard_id})=>hazard_id==='tree'?impact.clone():new THREE.Vector3(8,.1,-4))
  const stream=()=>visuals.layer.getObjectByName('water-pressure-core')
  visuals.update([vehicle],[],3,false)
  const core=stream(), buffers=core.geometry.getAttribute('position')
  const first=buffers.array.slice()
  impact.x+=.7
  muzzle.z+=.2
  visuals.update([vehicle],[],4,false)
  assert.equal(stream(),core)
  assert.notDeepEqual(first,buffers.array)
  let disposed=false
  core.geometry.addEventListener('dispose',()=>{disposed=true})
  vehicle.service={...service,action_id:'start-2',hazard_id:'shed'}
  visuals.update([vehicle],[],6,false)
  assert.equal(disposed,true)
  assert.notEqual(stream(),core)
  vehicle.service.remaining_seconds=0
  visuals.update([vehicle],[],48,false)
  assert.equal(stream(),undefined)
  visuals.dispose()
})

test('spray focus keeps the whole stream, impact and truck in frame without placing the eye behind a building',async()=>{
  const {sprayCamera}=await load('responseCamera')
  const {flightTime,jetPosition}=await load('waterJet')
  const root=new THREE.Group()
  root.rotation.y=.85
  const muzzle=new THREE.Vector3(0,2.7,0)
  const wall=new THREE.Box3(new THREE.Vector3(-30,0,-8),new THREE.Vector3(35,24,-3))
  for(const impact of [new THREE.Vector3(24,.18,0),new THREE.Vector3(0,3.7,0),new THREE.Vector3(4,1,5)]){
    for(const aspect of [.72,1.45,2.1]) {
      const frame=sprayCamera(root,muzzle,impact,aspect,[wall])
      const view=new THREE.PerspectiveCamera(frame.fov,aspect,.1,400)
      view.position.copy(frame.position)
      view.lookAt(frame.target)
      view.updateMatrixWorld(true)
      assert.ok(!wall.containsPoint(view.position))
      const samples=[root.localToWorld(new THREE.Vector3(1.2,0,3.1)),root.localToWorld(new THREE.Vector3(-1.2,2,-3.1))]
      for(let k=0;k<=30;k++)samples.push(jetPosition(new THREE.Vector3(),muzzle,impact,k/30,flightTime(muzzle,impact)))
      for(const p of samples){
        const ndc=p.clone().project(view)
        assert.ok(ndc.z<1 && ndc.z>-1 && Math.abs(ndc.x)<.9 && Math.abs(ndc.y)<.75)
        const ray=new THREE.Ray(frame.position,p.clone().sub(frame.position).normalize())
        const hit=ray.intersectBox(wall,new THREE.Vector3())
        assert.ok(!hit||hit.distanceTo(frame.position)>=p.distanceTo(frame.position))
      }
    }
  }
  assert.deepEqual(root.position.toArray(),[0,0,0])
  assert.deepEqual(muzzle.toArray(),[0,2.7,0])
})
