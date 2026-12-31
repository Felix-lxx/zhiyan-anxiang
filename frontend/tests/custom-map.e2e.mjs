// Run only against a disposable QA service. Creates a scene and a paused drill.
import assert from 'node:assert/strict'
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const {QA_USERNAME:username,QA_PASSWORD:password,QA_BASE_URL:base,QA_API_URL:api,QA_BROWSER_PATH:executablePath}=process.env
assert.ok(username&&password&&base&&api,'Set QA_USERNAME, QA_PASSWORD, QA_BASE_URL and QA_API_URL for the test service.')
const browser=await chromium.launch({headless:true,executablePath,
  args:process.env.QA_NO_WEBGL?['--disable-webgl']:['--enable-gpu']})
const context=await browser.newContext({viewport:{width:1366,height:768}})
const page=await context.newPage()
const errors=[]
page.on('pageerror',error=>errors.push(error.message))
const find=selector=>page.locator(selector)
const click=name=>page.getByRole('button',{name,exact:true}).first().click()
const tool=kind=>find('[data-tool="'+kind+'"]').click()
async function flat(){
  await click('平面')
  await find('.map-field.is-flat .map-floor').waitFor()
}
async function pick(x,y){
  const b=await find('.map-floor').boundingBox()
  await page.mouse.click(b.x+b.width*x/100,b.y+b.height*y/100)
}
async function checkGrid(){
  await page.waitForFunction(()=>{
    const box=sel=>document.querySelector(sel)?.getBoundingClientRect()
    const a=box('.map-field'),b=box('.map-inspector'),c=box('.map-strip')
    if(!a||!b||!c||a.height<120||c.bottom>a.top+1||(a.right>b.left+1&&a.bottom>b.top+1))return false
    const strip=document.querySelector('.map-strip')
    if(strip.scrollWidth>strip.clientWidth+1)return false
    const canvas=box('.twin-stage--map-editing canvas')
    return !canvas||['width','height','left','top'].every(key=>Math.abs(canvas[key]-a[key])<1.1)
  })
}
let headers
async function request(path,data){
  const response=await context.request.fetch(api+path,{method:data?'POST':'GET',headers,data})
  assert.ok(response.ok(),path+' '+response.status())
  return response.json()
}
try{
  const login=await request('/auth/login',{username,password})
  headers={Authorization:'Bearer '+login.access_token}
  const site=await request('/communities/demo',{})
  await page.goto(base+'/communities/'+site.id+'/scenes?case=outdoor_patrol')
  await page.getByLabel('存档名称').fill('实训验收 · 手动布置 '+Date.now().toString().slice(-6))
  await click('沿用社区底图')
  await click('新建存档')
  await click('查看三维场景')
  await find('.map-board').waitFor()
  await checkGrid()
  await click('演练设置')
  await find('.map-config input[type=number]').first().fill('0')
  await find('.map-config input[type=number]').first().blur()
  await click('演练设置')
  await flat()
  await pick(55,36)
  await click('撤销')
  assert.equal(await find('.map-pin').count(),0)
  await click('重做')
  assert.equal(await find('.map-pin[data-kind=fire]').count(),1)
  await click('撤销')
  await click('保存')
  await find('.map-save-state').filter({hasText:'已保存'}).waitFor()
  await page.reload()
  await find('.map-board').waitFor()
  assert.deepEqual(await find('.map-summary b').allTextContents(),['0','0','0'])
  await click('开始演练')
  const placement=page.getByRole('button',{name:'现场布置',exact:true})
  const board=find('.has-live-map .map-board')
  await board.waitFor()
  assert.equal(await placement.getAttribute('aria-pressed'),'true')
  await placement.click()
  await board.waitFor({state:'hidden'})
  assert.equal(await placement.getAttribute('aria-pressed'),'false')
  await click('当前训练任务')
  await find('.training-journey').waitFor()
  await placement.click()
  await board.waitFor()
  await find('.training-journey').waitFor({state:'hidden'})
  assert.equal(await placement.getAttribute('aria-pressed'),'true')
  if(!process.env.QA_NO_WEBGL)await checkGrid()
  await flat()
  const responses=[]
  page.on('response',async response=>{
    if(!response.url().endsWith('/commands')||response.request().method()!=='POST')return
    responses.push({status:response.status(),body:await response.json()})
  })
  async function received(n){
    for(let i=0;i<100&&responses.length<n;i++)await page.waitForTimeout(100)
    assert.equal(responses.length,n,'Each click should have one receipt')
    assert.equal(responses.at(-1).status,200)
    return responses.at(-1).body.simulation
  }
  await tool('elder')
  for(const x of [14,20,27,34])await pick(x,43)
  const placed=await received(4)
  assert.equal(placed.summary.total,4)
  assert.deepEqual(placed.residents.map(r=>r.age),[75,75,75,75])
  await tool('fire')
  await pick(55,36)
  assert.equal((await received(5)).fire.sources.length,1)
  await click('暂停演练')
  await received(6)
  await placement.click()
  await board.waitFor({state:'hidden'})
  await placement.click()
  await board.waitFor()
  if(!await find('.map-field.is-flat').count())await flat()
  await tool('block')
  await pick(48,46)
  const blocked=await received(7)
  assert.equal(blocked.road_network.edges.filter(e=>e.status==='blocked').length,1)
  await tool('reopen')
  await pick(48,46)
  const restored=await received(8)
  assert.equal(restored.road_network.edges.filter(e=>e.status==='blocked').length,0)
  await tool('incidents')
  await tool('stampede')
  await pick(30,43)
  const impacted=await received(9)
  assert.ok(impacted.world.map_incidents.at(-1).affected_ids.length)
  if(!process.env.QA_NO_WEBGL){
    await click('三维')
    for(const [width,height] of [[865,700],[390,844],[1920,1080]]){
      await page.setViewportSize({width,height})
      await checkGrid()
      const box=await placement.boundingBox()
      assert.ok(box && box.x>=0 && box.x+box.width<=width+1 && box.y>=0,'Placement control is inside the viewport')
    }
  }
  assert.deepEqual(errors,[])
  console.log('Draft reload, empty start, continuous placement, running fire, pause, block, reopen, crowd rescue and responsive grid passed.')
}finally{await browser.close()}
