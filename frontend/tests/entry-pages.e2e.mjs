// Real API authentication; failure fixtures are local to this browser context.
import assert from 'node:assert/strict'
import { mkdirSync } from 'node:fs'
import { resolve } from 'node:path'
const { default: playwright } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
assert.ok(process.env.QA_PASSWORD, 'QA_PASSWORD required for isolated acceptance')
const base = process.env.QA_BASE_URL || 'http://127.0.0.1:5173'
const output = resolve('../output/playwright/entry-delivery')
mkdirSync(output, { recursive:true })
const browser = await playwright.chromium.launch({ headless:true, ...(process.env.QA_BROWSER_PATH ? { executablePath:process.env.QA_BROWSER_PATH } : {}) })
try {
  const page = await browser.newPage(), errors=[]
  page.on('pageerror', error=>errors.push(error.message))
  await page.goto(base+'/login')
  await page.locator('#password:enabled').waitFor()
  const checkBounds = async () => {
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1), 'No page overflow')
    for (const selector of ['.atlas-login__brand','.atlas-login__submit']) {
      const r=await page.locator(selector).boundingBox()
      assert.ok(r&&r.x>=0&&r.x+r.width<=await page.evaluate(()=>innerWidth)+1,selector+' stays inside viewport')
    }
    assert.equal(await page.locator('.atlas-login__scene :is(button,a)').count(),0)
    assert.equal(await page.getByText('系统正常',{exact:true}).count(),0)
  }
  const widths = [360,390,768,801,900,1024,1440]
  for (const width of widths) {
    await page.setViewportSize({width,height:width<700?844:900})
    await checkBounds()
    await page.screenshot({path:resolve(output,`login-${width}.png`),fullPage:true})
  }
  await page.getByRole('button',{name:/参演处置/}).click()
  await page.locator('#join-code:enabled').waitFor()
  for (const width of widths) {
    await page.setViewportSize({width,height:width<700?844:900})
    await checkBounds()
  }
  await page.route('**/participant/resolve?*',route=>route.abort('connectionrefused'))
  await page.locator('#join-code').fill('a'.repeat(32))
  await page.getByRole('button',{name:'加入演练',exact:true}).click()
  await page.getByRole('alert').filter({hasText:'暂时无法连接服务'}).waitFor()
  assert.ok(await page.getByRole('button',{name:'加入演练',exact:true}).isEnabled())
  await checkBounds()
  await page.getByRole('button',{name:/总控导演/}).click()
  await page.setViewportSize({width:1024,height:650})
  await page.evaluate(()=>document.documentElement.style.fontSize='20px')
  await checkBounds()
  await page.evaluate(()=>document.documentElement.style.fontSize='')
  await page.route('**/auth/login',route=>route.abort('connectionrefused'),{times:1})
  await page.locator('#password').fill('placeholder')
  await page.getByRole('button',{name:'进入工作台',exact:true}).click()
  await page.getByRole('alert').filter({hasText:'暂时无法连接服务'}).waitFor()
  assert.ok(await page.getByRole('button',{name:'进入工作台',exact:true}).isEnabled())
  const fail=route=>route.fulfill({status:401,json:{detail:'验收：账号或密码错误'}})
  await page.route('**/auth/login',fail)
  await page.locator('#username').fill(process.env.QA_USERNAME||'admin')
  await page.locator('#password').fill(process.env.QA_PASSWORD)
  await page.getByRole('button',{name:'进入工作台',exact:true}).click()
  await page.getByRole('alert').filter({hasText:'验收：账号或密码错误'}).waitFor()
  await page.unroute('**/auth/login',fail)
  await page.getByRole('button',{name:'进入工作台',exact:true}).click()
  await page.waitForURL('**/projects')
  await page.reload()
  await page.locator('.atlas-case__details').waitFor()
  assert.equal(await page.evaluate(()=>localStorage.getItem('zhiyan_access_token')),null)
  for(const width of widths) {
    await page.setViewportSize({width,height:width<700?844:900})
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    await page.screenshot({path:resolve(output,`home-${width}.png`),fullPage:true})
  }
  assert.deepEqual(errors,[])
  console.log(JSON.stringify({widths,checks:['Both entry modes, no login scene controls','Injected failure recovery and real login','HttpOnly refresh after reload without localStorage token','Home responsive bounds'],errors,output},null,2))
} finally { await browser.close() }
