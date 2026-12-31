// Use an isolated QA service, with a default-sized profile and animations on.
// No business records or profile settings are changed by this test.
import assert from 'node:assert/strict'

const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright')
const {QA_USERNAME:username,QA_PASSWORD:password,QA_BASE_URL:base,QA_API_URL:api,QA_BROWSER_PATH:executablePath}=process.env
assert.ok(username&&password&&base&&api,'Provide the four QA connection variables')
const errors=[]
let session

async function check(webgl) {
  const browser=await chromium.launch({executablePath,args:webgl?['--enable-unsafe-swiftshader']:['--disable-webgl']})
  try {
    const context=await browser.newContext({
      viewport:{width:1440,height:900},reducedMotion:'no-preference',storageState:session,
    })
    if(!session) {
      const r=await context.request.post(api+'/auth/login',{data:{username,password}})
      assert.ok(r.ok(),'QA login failed')
      session=await context.storageState()
    }
    const page=await context.newPage()
    page.setDefaultTimeout(13000)
    page.on('pageerror',e=>errors.push(e.message))
    page.on('response',r=>{if(r.status()>=400&&r.url().includes('/assets/'))errors.push(r.url())})
    page.on('console',m=>{
      if(/Invalid property|GSAP target|too many active WebGL contexts|ResizeObserver loop/.test(m.text()))errors.push(m.text().slice(0,150))
    })
    const el=selector=>page.locator(selector).first()
    const button=name=>page.getByRole('button',{name,exact:true}).first()
    const nav=name=>page.locator('.atlas-sidebar').getByRole('button',{name,exact:true})
    const settled=section=>page.waitForFunction(expected=>{
      const root=document.querySelector('.atlas-home')
      return root?.dataset.section===expected&&!root.classList.contains('is-switching')
        &&root.querySelector('.atlas-trail').width===0
    },section)
    const fits=async()=>{
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'horizontal overflow')
    }
    await page.goto(base+'/projects')
    await el('.atlas-case__enter:enabled').waitFor()
    await page.waitForFunction(()=>[...document.querySelectorAll('.case-symbol canvas')].length===3&&
      [...document.querySelectorAll('.case-symbol canvas')].every(c=>c.clientWidth>0))
    if(webgl){
      const model=el('.case-symbol canvas')
      const pose=await model.evaluate(c=>c.toDataURL())
      await el('.home-case-switch button').hover()
      await page.waitForFunction(before=>document.querySelector('.case-symbol canvas').toDataURL()!==before,pose)
      await page.mouse.move(1,1)
      await page.waitForFunction(before=>document.querySelector('.case-symbol canvas').toDataURL()===before,pose)
      await button('打开账户菜单').click()
      await page.keyboard.press('End')
      assert.equal(await page.locator('[role=menuitem]:focus').innerText(),'登录与安全')
      await page.keyboard.press('Escape')
      assert.ok(await el('.operator-toggle').evaluate(e=>e.matches(':focus')))
      await button('打开账户菜单').click()
      await page.keyboard.press('ArrowDown')
      await page.keyboard.press('Enter')
      await page.locator('#profile-community').waitFor()
      await settled('account')
      await context.setOffline(true)
      await el('.operator').getByText('网络已断开').waitFor()
      await context.setOffline(false)
      await el('.operator').getByText('系统在线').waitFor()
      await page.evaluate(()=>{
        window.transitionEvidence={moving:false,ink:false}
        const canvas=document.querySelector('.atlas-trail')
        const start=performance.now()
        function sample(){
          if(canvas.width&&canvas.height){
            window.transitionEvidence.moving=getComputedStyle(document.querySelector('.atlas-glider')).visibility==='visible'
            const pixels=canvas.getContext('2d').getImageData(0,0,canvas.width,canvas.height).data
            window.transitionEvidence.ink=pixels.some(c=>c>0)
          }
          if(!window.transitionEvidence.ink&&performance.now()-start<2400)requestAnimationFrame(sample)
        }
        requestAnimationFrame(sample)
      })
      await nav('复盘记录').click()
      await settled('history')
      assert.deepEqual(await page.evaluate(()=>window.transitionEvidence),{moving:true,ink:true})
      await el('.review-dial canvas').waitFor()
      for(const name of ['社区管理','个人中心','知识与预案','使用说明','演练首页','社区管理','使用说明']){
        await nav(name).click()
      }
      await settled('guide')
      await el('.guide-article').waitFor()
      assert.equal(await page.locator('.atlas-sidebar [aria-current=page]').innerText(),'使用说明')
      await page.emulateMedia({reducedMotion:'reduce'})
    }else await page.emulateMedia({reducedMotion:'reduce'})
    await nav('知识与预案').click()
    await settled('knowledge')
    const exhibit=el('.knowledge-showcase')
    await exhibit.locator(webgl?'canvas[data-rendered=true]':'img').waitFor()
    if(!webgl)assert.ok(await exhibit.locator('img').evaluate(async img=>{await img.decode();return img.naturalWidth>0}))
    const labels=exhibit.locator('.exhibit-label')
    await labels.first().waitFor()
    assert.equal(await labels.count(),4)
    const topic=await labels.first().locator('span').innerText()
    await labels.first().click()
    assert.equal(await labels.first().getAttribute('aria-pressed'),'true')
    assert.ok((await el('.topic-trigger').innerText()).includes(topic))
    await el('.catalog-reset').click()
    await page.waitForFunction(()=>document.querySelectorAll('.exhibit-label[aria-pressed=true]').length===0)
    for(const [width,height] of [[1100,768],[768,900],[390,844],[320,660]]){
      await page.setViewportSize({width,height})
      await fits()
      await button('打开账户菜单').click()
      const rect=await el('.operator-menu').boundingBox()
      assert.ok(rect.x>=0&&rect.x+rect.width<=width+.5,'Account menu stays visible')
      await page.keyboard.press('Escape')
      await fits()
      assert.equal(await el('.atlas-trail').getAttribute('width'),'0')
    }
    await page.setViewportSize({width:1440,height:900})
    await nav('社区管理').click()
    await settled('communities')
    await nav('知识与预案').click()
    await settled('knowledge')
    await el(webgl?'.knowledge-showcase canvas[data-rendered=true]':'.knowledge-showcase img').waitFor()
    assert.deepEqual(errors,[])
    console.log(webgl?'Canvas turntable, GSAP trace, navigation, profile menu and WebGL book passed.':'Static book, labels, responsive layout and reduced motion passed.')
  }finally{await browser.close()}
}
await check(true)
await check(false)
