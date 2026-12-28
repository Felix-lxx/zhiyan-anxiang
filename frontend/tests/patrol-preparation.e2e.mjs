// Run against a disposable QA community. This publishes a test scene and starts a new drill.
import assert from 'node:assert/strict'
const {default:playwright}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const {QA_PASSWORD,QA_BASE_URL:base,QA_API_URL:api,QA_BROWSER_PATH:executablePath}=process.env
assert.ok(QA_PASSWORD && base && api)
const browser=await playwright.chromium.launch({headless:true,executablePath,args:process.env.QA_NO_WEBGL?['--disable-webgl']:['--enable-unsafe-swiftshader']})
const context=await browser.newContext({viewport:{width:1440,height:900}})
const page=await context.newPage()
const errors=[]
page.on('pageerror',e=>errors.push(e.stack))
let headers
async function request(path,data){
  const r=await context.request.fetch(api+path,{method:data?'POST':'GET',data,headers})
  assert.ok(r.ok(),path+' '+r.status())
  return r.json()
}
const button=name=>page.getByRole('button',{name,exact:true})
try {
  const login=await request('/auth/login',{username:'admin',password:QA_PASSWORD})
  headers={Authorization:'Bearer '+login.access_token}
  const demo=await request('/communities/demo-ready',{})
  const root='/communities/'+demo.community.id
  await page.goto(base+root+'/scenes?case=outdoor_patrol')
  await button('盲巡设置').click()
  await page.getByRole('dialog').waitFor()
  await button('知道了，开始配置').click()
  await page.locator('#scenario-name').fill('单车顺序巡检测试')
  await button('创建场景草稿').click()
  await page.locator('.patrol-form').waitFor()
  await page.locator('.patrol-map').waitFor()
  const id=new URL(page.url()).searchParams.get('scene')
  const site=await request('/scenes/'+id+'/patrol-map')
  const start=site.nodes.find(n=>n.name.includes('北侧路口'))??site.nodes[0]
  await button('试用入门示例').click()
  await button('查看采样结果').click()
  await page.locator('.patrol-coach').getByText(/第 .* 秒发现隐患/).waitFor()
  await page.getByLabel('巡检策略').selectOption('coverage')
  await page.getByLabel('巡检策略').selectOption('itinerary')
  await page.getByLabel('巡检车起点').selectOption(start.id)
  await page.getByLabel('X 坐标').fill(String(start.x))
  await page.getByLabel('Y 坐标').fill(String(start.y))
  assert.ok(await button('保存场景参数').isDisabled())
  const options=page.locator('details').filter({hasText:'自定义巡检点与初始封路'})
  await options.getByRole('checkbox',{name:start.name,exact:true}).check()
  await options.getByRole('checkbox',{name:site.nodes.find(n=>n.id!==start.id).name,exact:true}).check()
  await options.getByText('上移').last().click()
  assert.match(await options.locator('li').last().innerText(),new RegExp(start.name))
  await options.locator('li').first().getByText('移除').click()
  await page.locator('.patrol-progress').getByText('试算完成',{exact:true}).waitFor()
  await page.getByLabel('巡检车速').fill('1.5')
  await page.locator('.patrol-progress').getByText('试算完成',{exact:true}).waitFor()
  const save=page.locator('.atlas-preparation__heading').getByText('保存并检查')
  const endpoint=api+'/scenes/'+id+'/parameters'
  await page.route(endpoint,route=>route.fulfill({status:503,json:{detail:'测试保存中断'}}),{times:1})
  await save.click()
  await page.getByRole('alert').filter({hasText:'测试保存中断'}).waitFor()
  assert.equal(await page.getByLabel('巡检车速').inputValue(),'1.5')
  await save.click()
  await button('发布当前版本').waitFor()
  const saved=(await request(root+'/scenes')).find(item=>item.id===id).versions.at(-1)
  assert.equal(saved.parameters.patrol.speed_mps,1.5)
  assert.deepEqual(saved.parameters.patrol.waypoint_node_ids,[start.id])
  assert.equal(saved.parameters.patrol.strategy,'itinerary')
  assert.equal(saved.parameters.allow_missed_detection,false)
  await button('发布当前版本').click()
  const exterior = new Set()
  page.on('response', response => {
    if (response.ok() && response.url().includes('/assets/blender/')) exterior.add(new URL(response.url()).pathname.split('/').pop())
  })
  await page.getByRole('button',{name:/进入演练/}).click()
  await page.locator('.operations-center').waitFor()
  await page.locator('.director-topbar').getByRole('button',{name:'开始演练',exact:true}).click()
  await page.waitForFunction(()=>document.body.innerText.includes('暂停'))
  if (!process.env.QA_NO_WEBGL) {
    await page.locator('.twin-stage__viewport canvas').first().waitFor()
    await page.locator('.scene-starting, .scene-textures').first().waitFor({state:'hidden',timeout:60000})
    assert.ok([...exterior].some(file => /^block[0-9]+\.glb$/.test(file)), 'Original residential facades load in overview')
    assert.ok(exterior.has('tree.glb'), 'Original trees load without requiring a camera change')
  }
  await page.getByRole('button',{name:/查看核查任务/}).first().click()
  await button('总控代办此任务').click()
  await button('回执已到达目标').click()
  await page.locator('textarea[id^=evidence-]').fill('测试场次已核查巡检发现的隐患')
  await button('提交核验证据').click()
  await page.getByText('测试场次已核查巡检发现的隐患',{exact:false}).first().waitFor()
  await button('结束巡检').first().click()
  await page.getByText('结束并评分',{exact:true}).last().click()
  await page.locator('.atlas-replay').waitFor()
  assert.deepEqual(errors,[])
  console.log('Patrol setup, publish, detection and verification OK')
} catch(e) {
  console.log((await page.locator('body').innerText()).slice(-1300))
  throw e
} finally {await browser.close()}
