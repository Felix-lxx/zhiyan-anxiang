// Real offline API persistence, followed by a browser-only streaming protocol fixture.
import assert from 'node:assert/strict'
import {mkdirSync,writeFileSync} from 'node:fs'
const {default:p}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const base=process.env.QA_BASE_URL||'http://127.0.0.1:5208',api=process.env.QA_API_URL||'http://127.0.0.1:8047/api/v1'
const output='../output/playwright/assistant-stream';mkdirSync(output,{recursive:true})
const browser=await p.chromium.launch({headless:true,...(process.env.QA_BROWSER_PATH?{executablePath:process.env.QA_BROWSER_PATH}:{})})
try{
  const context=await browser.newContext(),page=await context.newPage(),errors=[]
  page.setDefaultTimeout(30000);page.on('pageerror',error=>errors.push(error.message))
  const auth=await context.request.post(api+'/auth/login',{data:{username:'admin',password:process.env.QA_PASSWORD}})
  assert.ok(auth.ok(),'QA login failed')
  const headers={Authorization:'Bearer '+(await auth.json()).access_token}
  async function request(path,body,method=body===undefined?'GET':'POST'){
    const response=await context.request.fetch(api+path,{method,headers,data:body})
    assert.ok(response.ok(),`${path}: ${response.status()} ${await response.text()}`);return response.json()
  }
  const demo=await request('/communities/demo-ready',{})
  const drill=await request(`/scenes/${demo.scene_id}/drills`,{name:'问答流式联动检查',training_mode:'teaching',time_scale:1})
  const root='/drills/'+drill.id
  await request(root+'/state',{action:'start'},'PATCH');await request(root+'/state',{action:'pause'},'PATCH')
  await page.setViewportSize({width:1440,height:900})
  await page.goto(`${base}/communities/${demo.community.id}/operations?scene=${demo.scene_id}&drill=${drill.id}`)
  await page.locator('canvas').first().waitFor()
  const assistant=page.getByLabel('场景 AI 助手',{exact:true})
  async function openChat(){
    if(!(await assistant.isVisible()))await page.locator('[data-director-action="assistant"]').click()
    await assistant.getByRole('button',{name:'场景对话',exact:true}).click()
  }
  await openChat()
  await assistant.getByLabel('向场景助手提问',{exact:true}).fill('现场情况')
  const replyResponse=page.waitForResponse(r=>r.url()===api+root+'/assistant/stream'&&r.request().method()==='POST')
  await assistant.getByRole('button',{name:'离线解读',exact:true}).click()
  const wire=await replyResponse;assert.equal(wire.status(),200)
  await assistant.locator('.scene-assistant__message[data-role="assistant"]').waitFor()
  const saved=await request(root+'/assistant/conversation')
  assert.equal(saved.items.length,1);assert.equal(saved.items[0].reply.mode,'offline')
  await page.reload();await page.locator('canvas').first().waitFor();await openChat()
  await assistant.locator('.scene-assistant__message[data-role="assistant"]').waitFor()
  const composer=assistant.getByLabel('向场景助手提问',{exact:true})
  const suggestion=assistant.locator('#scene-assistant-completion-help')
  await composer.focus()
  await suggestion.waitFor()
  await page.screenshot({path:`${output}/question-completion.png`})
  await composer.press('Tab')
  assert.ok((await composer.inputValue()).endsWith('？'),'Tab must fill a complete question')
  assert.equal(await composer.evaluate(element=>element===document.activeElement),true)
  await suggestion.waitFor({state:'hidden'})
  assert.equal((await request(root+'/assistant/conversation')).items.length,1,'Accepting a suggestion must not send it')
  await composer.fill('道路')
  await suggestion.waitFor()
  await composer.press('Escape')
  assert.equal(await composer.inputValue(),'道路')
  assert.equal(await assistant.isVisible(),true,'Esc must dismiss the prediction without closing the panel')
  await suggestion.waitFor({state:'hidden'})
  await composer.press('Tab')
  assert.equal(await composer.evaluate(element=>element===document.activeElement),false,'Tab must resume focus navigation')
  await composer.fill('道路拥堵')
  await suggestion.waitFor()
  await suggestion.click()
  assert.match(await composer.inputValue(),/^道路拥堵.+？$/)
  assert.equal((await request(root+'/assistant/conversation')).items.length,1)
  // No model/provider is invoked in this phase. Hold browser ReadableStream open
  // to inspect progress and cancellation on production components.
  await page.evaluate(reply=>{
    const original=window.fetch.bind(window)
    window.__streamCancelled=false
    window.fetch=async(input,options)=>{
      if(!String(input).endsWith('/assistant/stream'))return original(input,options)
      const encode=(event,data)=>new TextEncoder().encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`)
      const body=new ReadableStream({start(controller){
        controller.enqueue(encode('stage',{stage:'facts',label:'正在核对本时刻现场与关注对象'}))
        controller.enqueue(encode('stage',{stage:'knowledge',label:'正在检索适用的已发布资料'}))
        controller.enqueue(encode('stage',{stage:'model',label:'模型正在依据快照与检索资料生成，内容待核对'}))
        controller.enqueue(encode('delta',{text:'当前仍有住户等待收到回执。应先核对责任人与岗位占用，再比较接应安排；此段尚未取得最终回执。'}))
        window.__appendStream=()=>controller.enqueue(encode('delta',{text:'第二段已经到达，第一段继续保留。'}))
        window.__finishStream=()=>{controller.enqueue(encode('done',{...reply,answer:'流式协议最终回执已收到。[S1]'}));controller.close()}
        options.signal.addEventListener('abort',()=>{window.__streamCancelled=true;controller.error(new DOMException('cancelled','AbortError'))},{once:true})
      }})
      return new Response(body,{headers:{'Content-Type':'text/event-stream'}})
    }
  },saved.items[0].reply)
  await assistant.getByLabel('向场景助手提问',{exact:true}).fill('查看本次处理过程')
  await assistant.getByRole('button',{name:'离线解读',exact:true}).click()
  const progress=assistant.getByLabel('本次回答进度',{exact:true})
  await progress.waitFor()
  await progress.getByText(/当前仍有住户等待收到回执/).waitFor()
  await page.evaluate(()=>window.__appendStream())
  await progress.getByText(/此段尚未取得最终回执。第二段已经到达，第一段继续保留。/).waitFor()
  assert.equal(await assistant.locator('.scene-assistant__message[data-role="assistant"]').count(),1,'Partial text is not a completed message')
  const sizes=[]
  for(const [width,height]of [[1440,900],[1366,650],[768,1024],[390,844]]){
    await page.setViewportSize({width,height});await progress.scrollIntoViewIfNeeded()
    assert.ok(await assistant.evaluate(el=>el.scrollWidth<=el.clientWidth+1))
    await page.screenshot({path:`${output}/progress-${width}.png`});sizes.push({width,overflow:false})
  }
  await assistant.getByRole('button',{name:'停止等待',exact:true}).click()
  await progress.waitFor({state:'hidden'})
  assert.ok(await page.evaluate(()=>window.__streamCancelled))
  assert.equal((await request(root+'/assistant/conversation')).items.length,1)
  await assistant.getByRole('button',{name:'离线解读',exact:true}).click()
  await progress.waitFor();await page.evaluate(()=>window.__finishStream())
  await assistant.getByText('流式协议最终回执已收到。',{exact:false}).waitFor()
  await progress.waitFor({state:'hidden'})
  assert.equal(await assistant.locator('.scene-assistant__message[data-role="assistant"]').count(),2,'Final receipt replaces the draft once')
  assert.equal((await request(root+'/assistant/conversation')).items.length,1,'Browser protocol fixture must not write real exchanges')
  assert.deepEqual(errors,[])
  const report={realApi:{stream:true,mode:'offline',saved:1,reload:true},browserProtocol:{stages:true,partialText:true,cancel:true,finalReceipt:true,sizes,questionCompletion:{tab:true,escape:true,pointer:true,requiresSend:true}},externalModelCalls:0,errors}
  writeFileSync(output+'/result.json',JSON.stringify(report,null,2));console.log(JSON.stringify(report))
}finally{await browser.close()}
