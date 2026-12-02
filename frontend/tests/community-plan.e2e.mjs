// Real isolated API and production home/participant maps, including SVG display scale.
import assert from 'node:assert/strict'
import {mkdirSync,writeFileSync} from 'node:fs'
const{default:pw}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
assert.ok(process.env.QA_BASE_URL&&process.env.QA_API_URL&&process.env.QA_PASSWORD,'Explicit disposable service required')
const browser=await pw.chromium.launch({headless:true,...(process.env.QA_BROWSER_PATH?{executablePath:process.env.QA_BROWSER_PATH}:{})})
const out='../output/playwright/community-plan';mkdirSync(out,{recursive:true})
try{
 const context=await browser.newContext(),page=await context.newPage(),errors=[],records=[]
 page.on('pageerror',e=>errors.push(e.message));page.setDefaultTimeout(20000)
 const login=await context.request.post(process.env.QA_API_URL+'/auth/login',{data:{username:'admin',password:process.env.QA_PASSWORD}})
 assert.ok(login.ok());const headers={Authorization:'Bearer '+(await login.json()).access_token}
 const response=await context.request.post(process.env.QA_API_URL+'/communities/demo-ready',{headers})
 assert.ok(response.ok());const demo=await response.json()
 await page.goto(process.env.QA_BASE_URL+`/communities/${demo.community.id}/participant?scene=${demo.scene_id}&drill=${demo.drill_id}`)
 const disclosure=page.locator('.atlas-task-map-disclosure')
 await disclosure.waitFor()
 if(!(await disclosure.evaluate(el=>el.open)))await disclosure.locator('summary').click()
 const map=page.locator('.atlas-task-map .community-plan')
 await map.waitFor()
 for(const width of [1440,768,390,360]){
  await page.setViewportSize({width,height:width<700?844:900});await map.scrollIntoViewIfNeeded()
  await page.waitForFunction(()=>{
   const text=document.querySelector('.atlas-task-map .community-plan svg text'),matrix=text?.getScreenCTM()
   return matrix&&Math.abs(parseFloat(getComputedStyle(text).fontSize)*Math.hypot(matrix.a,matrix.b)-14)<.5
  })
  const result=await map.evaluate(el=>{
   const text=el.querySelector('svg text'),matrix=text.getScreenCTM()
   return{overflow:document.documentElement.scrollWidth>innerWidth+1,
    markerPixels:parseFloat(getComputedStyle(text).fontSize)*Math.hypot(matrix.a,matrix.b),
    legendFont:parseFloat(getComputedStyle(el.querySelector('figcaption')).fontSize),
    entries:el.querySelectorAll('figcaption li').length}
  })
  assert.equal(result.overflow,false);assert.ok(result.legendFont>=14);assert.ok(result.entries>2)
  assert.ok(Math.abs(result.markerPixels-14)<.5);records.push({width,...result})
  await page.screenshot({path:`${out}/participant-${width}.png`,fullPage:true})
 }
 await page.goto(process.env.QA_BASE_URL+'/projects')
 await page.getByRole('button',{name:'平面图',exact:true}).click()
 await page.locator('.atlas-case__visual .community-plan').waitFor()
 for(const width of [1440,390]){
  await page.setViewportSize({width,height:width===390?844:900})
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
  await page.screenshot({path:`${out}/home-${width}.png`,fullPage:true})
 }
 assert.deepEqual(errors,[]);writeFileSync(out+'/result.json',JSON.stringify({records,errors},null,2))
 console.log(JSON.stringify({records,errors}))
}finally{await browser.close()}
