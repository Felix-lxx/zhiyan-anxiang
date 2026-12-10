// Disposable local service: real candidate computation, saved plan and spatial navigation.
import assert from 'node:assert/strict'
import {mkdirSync,writeFileSync} from 'node:fs'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const base=process.env.QA_BASE_URL,api=process.env.QA_API_URL
assert.ok(base&&api&&process.env.QA_PASSWORD,'Explicit QA service and password required')
for(const url of [base,api])assert.ok(['127.0.0.1','localhost'].includes(new URL(url).hostname))
const out='../output/playwright/staged-preview';mkdirSync(out,{recursive:true})
const browser=await chromium.launch({headless:true,...(process.env.QA_BROWSER_PATH?{executablePath:process.env.QA_BROWSER_PATH}:{})})
const context=await browser.newContext(),page=await context.newPage(),errors=[],sizes=[]
page.setDefaultTimeout(30000);page.on('pageerror',e=>errors.push(e.message))
let headers={},root
async function call(path,data,method=data===undefined?'GET':'POST'){
 const r=await context.request.fetch(api+path,{method,headers,...(data===undefined?{}:{data})})
 assert.ok(r.ok(),`${path}: ${r.status()} ${r.ok()?'':await r.text()}`);return r.json()
}
try{
 headers={Authorization:'Bearer '+(await call('/auth/login',{username:'admin',password:process.env.QA_PASSWORD})).access_token}
 const community=await call('/communities/demo',{})
 const template=(await call('/scene-templates')).find(t=>t.code==='night_charging_shed_fire')
 const scene=await call(`/communities/${community.id}/scenes`,{template_id:template.id,name:'逐栋压制放行预演'})
 const sr='/scenes/'+scene.id
 await call(sr+'/parameters',{...scene.versions.at(-1).parameters,resident_count:12,community_profile:'night_shift',
  duty_staff_count:2,hydrant_status:'available',south_lane_status:'open',stair_width:1.2,
  population_profile:{mobility_count:0,direct_contact_count:0,sleeping_count:0}},'PATCH')
 await call(sr+'/publish',{})
 const drill=await call(sr+'/drills',{name:'逐栋放行与空间定位验证',training_mode:'teaching',time_scale:4});root='/drills/'+drill.id
 await call(root+'/state',{action:'start'},'PATCH')
 let state=await call(root),limit=Date.now()+20000
 while(!state.events.some(e=>e.event_type==='robot.alarm_confirmed')&&Date.now()<limit){await page.waitForTimeout(500);state=await call(root)}
 assert.ok(state.events.some(e=>e.event_type==='robot.alarm_confirmed'))
 const byBuilding=new Map()
 for(const p of state.simulation.residents)if(!p.vulnerable&&!byBuilding.has(p.building_id))byBuilding.set(p.building_id,p.id)
 const ids=[...byBuilding.values()].slice(0,2);assert.equal(ids.length,2)
 for(const house of state.simulation.community.households){
  if(!house.resident_ids.some(id=>ids.includes(id)))continue
  for(const action of ['household_notified','household_confirmed'])await call(root+'/participant-actions',{
   role:'物业/网格员',name:'值守协调员',action,household_id:house.id,channel:'phone',message:'核对本户收到通知'})
 }
 const plan=await call(root+'/agent/runs',{request_id:'browser-staged-preview',goal:'组织两栋居民分流并安排机器人逐栋广播',
  resident_ids:ids,priority_assist:false,robot_broadcast:true,pause_for_review:true})
 const candidate=plan.candidates.find(c=>c.vehicle_support);assert.ok(candidate?.can_apply,JSON.stringify(plan.candidates))
 assert.equal(candidate.schedule_assessment.kind,'bounded_simulation')
 assert.equal(candidate.schedule_assessment.waves.length,2)
 const assessment=candidate.schedule_assessment
 assert.ok(assessment.dispatched_groups>=1&&assessment.dispatched_groups<=2)
 assert.equal(assessment.dispatched_groups+assessment.pending_groups,2)
 if(assessment.pending_groups){
  assert.equal(assessment.complete,false)
  assert.equal(assessment.estimated_completion_at,null)
  assert.ok(assessment.waves.some(w=>w.state==='waiting'&&w.reason),'Uncovered later waves must retain their wait reason')
 }
 await page.goto(`${base}/communities/${community.id}/operations?scene=${scene.id}&drill=${drill.id}`)
 await page.locator('[data-director-action="assistant"]').click()
 const assistant=page.getByLabel('场景 AI 助手',{exact:true})
 await assistant.getByRole('button',{name:'目标计划',exact:true}).click()
 await assistant.getByRole('radio',{name:/^先压制后分批撤离/}).check()
 const report=assistant.getByRole('region',{name:'各批次预演结果'})
 await report.waitFor();assert.equal(await report.locator('li').count(),2)
 for(const [width,height]of [[1440,900],[1366,650],[768,1024],[390,844]]){
  await page.setViewportSize({width,height});await report.scrollIntoViewIfNeeded()
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
  assert.ok(await report.evaluate(e=>e.scrollWidth<=e.clientWidth+1))
  const readable=await report.locator('p,dt,dd,button').evaluateAll(es=>es.every(e=>parseFloat(getComputedStyle(e).fontSize)>=14))
  assert.ok(readable,'Batch forecast uses readable type')
  sizes.push({width,overflow:false,readable});await page.screenshot({path:`${out}/waves-${width}.png`})
 }
 await page.setViewportSize({width:1440,height:900})
 await report.getByRole('button',{name:'定位楼栋',exact:true}).last().click()
 assert.equal(await report.count(),0,'Navigation reuses the existing single workspace')
 assert.deepEqual(errors,[])
 writeFileSync(out+'/result.json',JSON.stringify({drill:drill.id,plan:plan.id,sizes,report:candidate.schedule_assessment,errors},null,2))
 console.log(JSON.stringify({sizes,errors,dispatched:candidate.schedule_assessment.dispatched_groups}))
}finally{
 if(root)await call(root+'/state',{action:'pause'},'PATCH').catch(()=>{})
 await browser.close()
}
