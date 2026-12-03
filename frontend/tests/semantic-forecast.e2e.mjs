// Real isolated service and a completed prospective-forecast exercise. No model cloud requests.
import assert from 'node:assert/strict'
import {mkdirSync,writeFileSync} from 'node:fs'
const{default:pw}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
for(const key of ['QA_BASE_URL','QA_API_URL','QA_PASSWORD','QA_DRILL_ID','QA_COMMUNITY_ID','QA_SCENE_ID'])assert.ok(process.env[key],key+' required')
const browser=await pw.chromium.launch({headless:true,...(process.env.QA_BROWSER_PATH?{executablePath:process.env.QA_BROWSER_PATH}:{})})
const out='../output/playwright/semantic-forecast';mkdirSync(out,{recursive:true})
try{
 const context=await browser.newContext(),page=await context.newPage(),errors=[],sizes=[]
 page.setDefaultTimeout(25000);page.on('pageerror',e=>errors.push(e.message))
 const api=process.env.QA_API_URL,base=process.env.QA_BASE_URL
 const login=await context.request.post(api+'/auth/login',{data:{username:'admin',password:process.env.QA_PASSWORD}})
 assert.ok(login.ok());const headers={Authorization:'Bearer '+(await login.json()).access_token}
 async function call(path,data){const r=await context.request.fetch(api+path,{method:data===undefined?'GET':'POST',headers,data});assert.ok(r.ok(),`${path}: ${r.status()}`);return r.json()}
 const status=await call('/knowledge/status');assert.equal(status.embedding_provider,'local');assert.ok(status.embedding_configured)
 const catalog=await call('/knowledge/documents')
 for(const id of ['builtin-family-priority-assistance-01','builtin-platform-kitchen-01','builtin-platform-charging-01']){
  assert.ok(catalog.items.some(d=>d.id===id));await call(`/knowledge/documents/${id}/index`,{})
 }
 await page.goto(base+'/projects?section=knowledge')
 await page.getByRole('button',{name:'检索资料',exact:true}).click()
 await page.getByLabel('问题或关键词',{exact:true}).fill('家里有人听不清广播又走得慢，撤离前怎么照应？')
 await page.getByRole('checkbox',{name:'启用本地中文语义检索，问题不发送到外部向量服务',exact:true}).check()
 const searched=page.waitForResponse(r=>r.url()===api+'/knowledge/search'&&r.request().method()==='POST')
 await page.getByRole('button',{name:'检索发布资料',exact:true}).click()
 const result=await(await searched).json();assert.equal(result.method,'hybrid');assert.ok(result.hits.some(h=>h.document_id==='builtin-family-priority-assistance-01'))
 await page.getByText(/本地中文向量与关键词混合检索/).first().waitFor()
 await page.screenshot({path:out+'/local-rag.png',fullPage:true})
 const runs=await call('/drills/'+process.env.QA_DRILL_ID+'/agent/runs'),outcome=runs.runs[0].outcomes[0]
 assert.ok(outcome.execution_forecast.at_seconds<outcome.due_seconds)
 if(process.env.QA_EXPECT_ZERO_FORECAST!=='0')assert.deepEqual(outcome.result.execution_delta,{arrived:0,exposed:0,queue_seconds:0})
 for(const key of ['arrived','exposed','queue_seconds'])assert.equal(outcome.result.execution_delta[key],outcome.result.actual[key]-outcome.execution_forecast.predicted[key],'Delta must use the actual observation and the corresponding forecast')
 await page.goto(`${base}/communities/${process.env.QA_COMMUNITY_ID}/operations?scene=${process.env.QA_SCENE_ID}&drill=${process.env.QA_DRILL_ID}`)
 await page.locator('[data-director-action="assistant"]').click()
 const assistant=page.getByLabel('场景 AI 助手',{exact:true})
 await assistant.getByRole('button',{name:'目标计划',exact:true}).click()
 await assistant.getByRole('button',{name:'查看预测与实际结果差异',exact:true}).click()
 const panel=assistant.getByRole('region',{name:'预测与实际结果核对'})
 await panel.waitFor()
 for(const[width,height]of [[1440,900],[1366,650],[768,900],[390,844]]){
  await page.setViewportSize({width,height});await panel.getByRole('table').first().scrollIntoViewIfNeeded()
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
  assert.equal(await panel.getByRole('table').count(),2,'Original and updated forecasts are equally visible')
  const original=panel.getByRole('table').first().locator('tbody tr')
  const rows=panel.getByRole('table').last().locator('tbody tr')
  for(const[index,key]of ['arrived','exposed','queue_seconds'].entries()){
   assert.equal((await original.nth(index).locator('td').allTextContents())[0],String(outcome.predicted[key]))
   const cells=await rows.nth(index).locator('td').allTextContents()
   const delta=outcome.result.execution_delta[key]
   assert.deepEqual(cells,[String(outcome.execution_forecast.predicted[key]),String(outcome.result.actual[key]),delta>0?'+'+delta:String(delta)])
  }
  await panel.getByText(/原候选预估保留/).waitFor()
  sizes.push({width,overflow:false});await page.screenshot({path:`${out}/forecast-${width}.png`})
 }
 assert.deepEqual(errors,[])
 writeFileSync(out+'/result.json',JSON.stringify({sizes,errors,localSemantic:true,forecast:outcome},null,2))
 console.log(JSON.stringify({sizes,errors,localSemantic:true,prospectiveForecast:true,originalEstimatePreserved:true,executionDelta:outcome.result.execution_delta}))
}finally{await browser.close()}
