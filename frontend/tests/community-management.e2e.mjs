// Disposable local database: actual create/edit/conflict recovery and preparation feedback.
import assert from 'node:assert/strict'
import {mkdirSync,writeFileSync} from 'node:fs'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const base=process.env.QA_BASE_URL,api=process.env.QA_API_URL
assert.ok(base&&api&&process.env.QA_PASSWORD,'Explicit disposable service credentials required')
assert.ok(['127.0.0.1','localhost'].includes(new URL(api).hostname))
const out='../output/playwright/community-management';mkdirSync(out,{recursive:true})
const browser=await chromium.launch({headless:true,...(process.env.QA_BROWSER_PATH?{executablePath:process.env.QA_BROWSER_PATH}:{})})
try{
 const context=await browser.newContext(),page=await context.newPage(),errors=[]
 page.on('pageerror',e=>errors.push(e.message));page.setDefaultTimeout(20000)
 const login=await context.request.post(api+'/auth/login',{data:{username:'admin',password:process.env.QA_PASSWORD}})
 assert.ok(login.ok());const headers={Authorization:'Bearer '+(await login.json()).access_token}
 await page.goto(base+'/projects?section=communities')
 await page.getByRole('button',{name:'新建社区项目',exact:true}).click()
 const name='社区资料闭环 '+Date.now()
 await page.getByLabel('社区名称',{exact:true}).fill(name)
 await page.locator('#community-address').fill('演练路18号')
 await page.locator('#community-description').fill('夜间两名值守员，训练分户通知与重点接应。')
 const creating=page.waitForResponse(r=>r.url()===api+'/communities'&&r.request().method()==='POST')
 await page.getByRole('button',{name:'创建社区项目',exact:true}).click()
 const response=await creating;assert.equal(response.status(),201);const created=await response.json()
 const search=page.getByRole('searchbox',{name:'搜索社区项目',exact:true})
 await search.fill(name)
 const row=page.locator('.home-project-row').filter({has:page.getByRole('heading',{name,exact:true})})
 await row.waitFor();await row.getByRole('button',{name:'编辑资料',exact:true}).click()
 await page.locator('#community-description').fill('我的未保存接应安排')
 // A second authorized editor changes the same version before this form saves.
 const other=await context.request.patch(api+'/communities/'+created.id,{headers,data:{name,address:created.address,description:'另一位编辑者已更新岗位安排',expected_updated_at:created.updated_at}})
 assert.ok(other.ok())
 const saving=page.waitForResponse(r=>r.url()===api+'/communities/'+created.id&&r.request().method()==='PATCH')
 await page.getByRole('button',{name:'保存资料',exact:true}).click()
 assert.equal((await saving).status(),409)
 assert.equal(await page.locator('#community-description').inputValue(),'我的未保存接应安排')
 assert.ok(await page.getByRole('button',{name:'保存资料',exact:true}).isDisabled())
 page.once('dialog',dialog=>dialog.accept())
 await page.getByRole('button',{name:'载入最新资料',exact:true}).click()
 await page.waitForFunction(()=>document.querySelector('#community-description')?.value==='另一位编辑者已更新岗位安排')
 await page.locator('#community-description').fill('合并后的岗位与接应安排')
 const merged=page.waitForResponse(r=>r.url()===api+'/communities/'+created.id&&r.request().method()==='PATCH')
 await page.getByRole('button',{name:'保存资料',exact:true}).click();assert.ok((await merged).ok())
 await page.reload();await page.getByRole('searchbox',{name:'搜索社区项目',exact:true}).fill(name)
 await row.getByRole('button',{name:'编辑资料',exact:true}).click()
 assert.equal(await page.locator('#community-description').inputValue(),'合并后的岗位与接应安排')
 await page.getByRole('button',{name:'取消编辑',exact:true}).click()
 await row.getByRole('button',{name:'准备检查',exact:true}).click()
 await page.locator('.community-readiness li').first().waitFor()
 const widths=[]
 for(const width of [1440,1024,768,390,360]){
  await page.setViewportSize({width,height:900})
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
  await page.locator('.community-readiness').scrollIntoViewIfNeeded()
  await page.screenshot({path:`${out}/readiness-${width}.png`,fullPage:true});widths.push(width)
 }
 await page.getByRole('searchbox',{name:'搜索社区项目',exact:true}).fill('不存在的社区-'+Date.now())
 await page.getByRole('heading',{name:'没有找到符合条件的社区',exact:true}).waitFor()
 assert.deepEqual(errors,[])
 const result={community_id:created.id,widths,checks:['real create','version conflict retains input','load latest and merge','refresh persistence','preparation gaps','empty search'],pageErrors:errors}
 writeFileSync(out+'/result.json',JSON.stringify(result,null,2));console.log(JSON.stringify(result))
}finally{await browser.close()}
