// Real isolated API: comparison conditions, selection invalidation and readable results.
import assert from 'node:assert/strict'
import {mkdirSync,writeFileSync} from 'node:fs'
const {default:playwright}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
assert.ok(process.env.QA_PASSWORD,'Disposable QA service credentials required')
const base=process.env.QA_BASE_URL,api=process.env.QA_API_URL
assert.ok(base&&api,'Explicit disposable service URLs required')
const browser=await playwright.chromium.launch({headless:true,...(process.env.QA_BROWSER_PATH?{executablePath:process.env.QA_BROWSER_PATH}:{})})
const output='../output/playwright/outcome-comparison';mkdirSync(output,{recursive:true})
try {
 const context=await browser.newContext(),page=await context.newPage(),errors=[]
 page.setDefaultTimeout(20000);page.on('pageerror',e=>errors.push(e.message))
 const login=await context.request.post(api+'/auth/login',{data:{username:'admin',password:process.env.QA_PASSWORD}})
 assert.ok(login.ok());const headers={Authorization:'Bearer '+(await login.json()).access_token}
 async function call(path,body,method=body===undefined?'GET':'POST'){
  const response=await context.request.fetch(api+path,{method,headers,data:body})
  assert.ok(response.ok(),`${path}: ${response.status()} ${await response.text()}`);return response.json()
 }
 const community=await call('/communities/demo',{})
 const template=(await call('/scene-templates')).find(t=>t.code==='night_charging_shed_fire')
 const scene=await call(`/communities/${community.id}/scenes`,{template_id:template.id,name:'成效对比条件核对'})
 const sr='/scenes/'+scene.id
 await call(sr+'/publish',{})
 async function ended(name){
  const drill=await call(sr+'/drills',{name,training_mode:'teaching'})
  await call('/drills/'+drill.id+'/state',{action:'start'},'PATCH')
  return call('/drills/'+drill.id+'/state',{action:'end'},'PATCH')
 }
 const first=await ended('基线：相同冻结条件'),second=await ended('复演：相同冻结条件')
 await call(sr+'/parameters',{...scene.versions.at(-1).parameters,resident_count:13},'PATCH')
 await call(sr+'/publish',{})
 const third=await ended('复演：不同人数条件')
 const comparison=await call(sr+`/outcome-comparison?baseline_id=${first.id}&candidate_id=${third.id}`)
 assert.equal(comparison.comparison.comparability.status,'different')
 assert.deepEqual(comparison.comparison.improvements,[])
 await page.setViewportSize({width:1440,height:900})
 await page.goto(`${base}/communities/${community.id}/scenes?scene=${scene.id}&step=parameters&preparation=0`)
 await page.getByRole('button',{name:'方案对比',exact:true}).click()
 const panel=page.locator('.comparison-sheet')
 await panel.getByRole('heading',{name:'冻结条件存在差异',exact:true}).waitFor()
 const selectors=panel.locator('.comparison-picker select')
 await selectors.nth(0).selectOption(first.id)
 assert.equal(await panel.locator('.comparison-result').count(),0,'Changing selection clears old results')
 await selectors.nth(1).selectOption(second.id)
 await panel.getByRole('button',{name:'生成对比',exact:true}).click()
 await panel.getByRole('heading',{name:'冻结条件一致',exact:true}).waitFor()
 await panel.getByRole('button',{name:'交换基线与复演训练',exact:true}).click()
 assert.equal(await panel.locator('.comparison-result').count(),0,'Swapping also invalidates old metrics')
 await selectors.nth(1).selectOption(third.id)
 await panel.getByRole('button',{name:'生成对比',exact:true}).click()
 await panel.getByRole('heading',{name:'冻结条件存在差异',exact:true}).waitFor()
 const sizes=[]
 for(const [width,height] of [[1440,900],[1366,650],[1024,768],[768,900],[390,844],[360,780]]){
  await page.setViewportSize({width,height});await panel.scrollIntoViewIfNeeded()
  const measurement=await panel.evaluate(el=>{
   const table=el.querySelector('table'),wrap=table.parentElement
   return {overflow:document.documentElement.scrollWidth>innerWidth+1,
    tableOverflow:wrap.scrollWidth>wrap.clientWidth+1,
    minNumericFont:Math.min(...[...table.querySelectorAll('td')].map(cell=>parseFloat(getComputedStyle(cell).fontSize)))}
  })
  assert.equal(measurement.overflow,false,`${width}: page overflow`)
  assert.equal(measurement.tableOverflow,false,`${width}: results table fits`)
  assert.ok(measurement.minNumericFont>=16,`${width}: numerical values remain legible`)
  sizes.push({width,...measurement})
  await page.screenshot({path:`${output}/comparison-${width}.png`,fullPage:true})
  await panel.getByRole('table').scrollIntoViewIfNeeded()
  await page.screenshot({path:`${output}/metrics-${width}.png`,fullPage:true})
 }
 assert.deepEqual(errors,[])
 writeFileSync(output+'/result.json',JSON.stringify({sizes,errors,changedConditions:comparison.comparison.comparability},null,2))
 console.log(JSON.stringify({sizes,errors,matchedAndDifferentConditions:true,selectionInvalidation:true},null,2))
}finally{await browser.close()}
