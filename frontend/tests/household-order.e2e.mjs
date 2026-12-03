// Real disposable local API: household goal, compiled order, navigation and forecast provenance.
import assert from 'node:assert/strict'
import {mkdirSync,writeFileSync} from 'node:fs'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const base=process.env.QA_BASE_URL,api=process.env.QA_API_URL
assert.ok(base&&api&&process.env.QA_PASSWORD,'Explicit disposable QA services required')
assert.ok(['127.0.0.1','localhost'].includes(new URL(api).hostname),'Local verification only')
const output='../output/playwright/household-order';mkdirSync(output,{recursive:true})
const browser=await chromium.launch({headless:true,...(process.env.QA_BROWSER_PATH?{executablePath:process.env.QA_BROWSER_PATH}:{})})
const context=await browser.newContext(),page=await context.newPage(),errors=[],roots=[],sizes=[]
page.setDefaultTimeout(30000);page.on('pageerror',e=>errors.push(e.message))
let headers={}
async function call(path,data,method=data===undefined?'GET':'POST'){
 const r=await context.request.fetch(api+path,{method,headers,...(data===undefined?{}:{data})})
 assert.ok(r.ok(),`${path}: ${r.status()} ${r.ok()?'':await r.text()}`);return r.json()
}
async function confirm(root,household){
 for(const action of ['household_notified','household_confirmed'])await call(root+'/participant-actions',{
  role:'物业/网格员',name:'接应协调员',action,household_id:household,channel:'phone',message:'电话核实本户已收到通知并说明行动安排'})
}
async function openPlan(community,scene,drill){
 await page.goto(`${base}/communities/${community}/operations?scene=${scene}&drill=${drill}`)
 await page.locator('[data-director-action="assistant"]').click()
 const assistant=page.getByLabel('场景 AI 助手',{exact:true})
 await assistant.getByRole('button',{name:'目标计划',exact:true}).click();return assistant
}
try{
 headers={Authorization:'Bearer '+(await call('/auth/login',{username:'admin',password:process.env.QA_PASSWORD})).access_token}
 const community=await call('/communities/demo',{})
 const template=(await call('/scene-templates')).find(t=>t.code==='kitchen_fire')
 const scene=await call(`/communities/${community.id}/scenes`,{template_id:template.id,name:'住户接应与执行预报验证'})
 const sr='/scenes/'+scene.id,source=(await call(sr+'/fire-sources'))[0]
 await call(sr+'/parameters',{...scene.versions.at(-1).parameters,fire_source_object_id:source.id,
  fire_source_type:'kitchen',fire_floor:2,fire_room:'east',resident_count:12,community_profile:'night_shift',
  duty_staff_count:1,room_door_state:'open',hydrant_status:'available',south_lane_status:'open',stair_width:1.2,
  population_profile:{mobility_count:3,direct_contact_count:2,sleeping_count:0}},'PATCH')
 await call(sr+'/publish',{})
 const drill=await call(sr+'/drills',{name:'住户顺序界面验证',training_mode:'teaching',time_scale:4})
 const root='/drills/'+drill.id;roots.push(root)
 await call(root+'/state',{action:'start'},'PATCH')
 let state=await call(root)
 for(const house of state.simulation.community.households)await confirm(root,house.id)
 await call(root+'/state',{action:'pause'},'PATCH')
 let assistant=await openPlan(community.id,scene.id,drill.id)
 await assistant.getByText('目标约束与优化取向',{exact:true}).click()
 const priority=assistant.getByLabel('优先接应住户',{exact:true})
 const ids=await priority.locator('option').evaluateAll(options=>options.map(o=>o.value))
 assert.ok(ids.length>=2)
 await priority.selectOption([ids.at(-1)])
 await assistant.getByLabel('演练目标',{exact:true}).fill('疏散本栋居民并护送重点人员，优先接应所选住户')
 await assistant.getByRole('button',{name:'核对目标范围',exact:true}).click()
 const confirmation=assistant.getByLabel('目标确认单',{exact:true});await confirmation.waitFor()
 await assistant.getByRole('button',{name:'确认目标并比较方案',exact:true}).click()
 const schedule=assistant.getByRole('region',{name:'住户接应顺序'});await schedule.waitFor()
 assert.ok(await schedule.getByText('按已确认的优先住户编排',{exact:true}).isVisible())
 for(const[width,height]of [[1440,900],[1366,650],[768,1024],[390,844]]){
  await page.setViewportSize({width,height});await schedule.scrollIntoViewIfNeeded()
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
  assert.ok(await schedule.evaluate(e=>e.scrollWidth<=e.clientWidth+1))
  const endControls=page.getByRole('button',{name:/^结束(?:并评分|评分)$/})
  assert.ok((await Promise.all((await endControls.all()).map(button=>button.isVisible()))).some(Boolean),'End control remains visible')
  sizes.push({width,overflow:false});await page.screenshot({path:`${output}/order-${width}.png`})
 }
 const ordered=(await call(root+'/agent/runs')).runs[0]
 assert.equal(ordered.scope.priority_household_ids[0],ids.at(-1))
 assert.equal(ordered.candidates[0].forecast_schedule.method,'execution_graph_events_v1')
 await page.setViewportSize({width:1440,height:900});await schedule.locator('li button').first().click()
 await page.getByText('住户情况与回执记录',{exact:true}).waitFor()
 // A separate one-resident plan reaches an observation point without fabricated clock or receipts.
 const observed=await call(sr+'/drills',{name:'双信息时刻预报界面验证',training_mode:'teaching',time_scale:4})
 const other='/drills/'+observed.id;roots.push(other)
 await call(other+'/state',{action:'start'},'PATCH')
 state=await call(other)
 const person=state.simulation.residents.find(p=>!p.vulnerable)
 const house=state.simulation.community.households.find(h=>h.resident_ids.includes(person.id))
 await confirm(other,house.id)
 const plan=await call(other+'/agent/runs',{request_id:'browser-prospective-001',goal:'疏散选定居民',
  resident_ids:[person.id],priority_assist:false,pause_for_review:true})
 const choice=plan.candidates.find(c=>c.can_apply)
 assert.ok(choice)
 await call(other+'/agent/runs/'+plan.id+'/actions',{action:'approve',revision:plan.revision,candidate_id:choice.id})
 let completed
 const deadline=Date.now()+55000
 while(Date.now()<deadline){
  completed=(await call(other+'/agent/runs')).runs.find(r=>r.id===plan.id)
  if(completed.outcomes[0]?.result)break
  await page.waitForTimeout(750)
 }
 const outcome=completed.outcomes[0]
 assert.ok(outcome.result&&outcome.execution_forecast)
 assert.ok(outcome.execution_forecast.at_seconds<outcome.due_seconds)
 await call(other+'/state',{action:'pause'},'PATCH')
 assistant=await openPlan(community.id,scene.id,observed.id)
 await assistant.getByRole('button',{name:'查看预测与实际结果差异',exact:true}).click()
 const review=assistant.getByRole('region',{name:'预测与实际结果核对'})
 for(const[width,height]of [[1440,900],[390,844]]){
  await page.setViewportSize({width,height});await review.getByRole('table').first().scrollIntoViewIfNeeded()
  assert.equal(await review.getByRole('table').count(),2)
  assert.ok(await review.getByRole('table').first().getByText(/决策时预估/).isVisible())
  assert.ok(await review.getByRole('table').last().getByText(/受理后执行预报/).isVisible())
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
  await page.screenshot({path:`${output}/forecast-${width}.png`})
 }
 assert.deepEqual(errors,[])
 writeFileSync(output+'/result.json',JSON.stringify({drill:drill.id,observationDrill:observed.id,sizes,
  originalDelta:outcome.result.delta,executionDelta:outcome.result.execution_delta,pageErrors:errors},null,2))
 console.log('Household goal, saved ordering, navigation and two forecast information times passed')
}catch(error){await page.screenshot({path:output+'/failure.png'}).catch(()=>{});throw error}
finally{for(const root of roots)await call(root+'/state',{action:'pause'},'PATCH').catch(()=>{});await browser.close()}
