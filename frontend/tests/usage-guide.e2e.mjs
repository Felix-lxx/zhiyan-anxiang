// Read-only walkthrough, no new scene or drill.
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const base = process.env.QA_BASE_URL || 'http://127.0.0.1:5173'
const api = process.env.QA_API_URL || 'http://127.0.0.1:8000/api/v1'
const password = process.env.QA_PASSWORD
assert.ok(password, 'QA_PASSWORD is required')
const browser = await chromium.launch({ headless: true, executablePath: process.env.QA_BROWSER_PATH })
try {
  const context = await browser.newContext({ viewport: { width: 1366, height: 768 } })
  const login = await context.request.post(api+'/auth/login', {data: {
    username: process.env.QA_USER || process.env.QA_USERNAME || 'admin', password,
  }})
  assert.ok(login.ok(), 'QA login failed')
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  page.setDefaultTimeout(15000)
  await page.goto(base + '/projects')
  await page.locator('.atlas-sidebar').getByRole('button',{ name:'使用说明',exact:true }).click()
  await page.locator('.home-guide-page').waitFor()
  assert.equal(new URL(page.url()).searchParams.get('section'),'guide')
  const toc = page.locator('.guide-index button')
  const article = page.locator('#guide-article')
  const expected = [
    'start.cmd', '操作说明', '发布当前版本', '指定疏散路线', 'Ctrl+Z',
    '提交核验证据', '重算路线', '重点护送', '对比两轮结果',
  ]
  assert.equal(await toc.count(),expected.length)
  await page.getByRole('button',{name:/下一节/}).click()
  assert.equal(await article.evaluate(el => el.contains(document.activeElement)),true)
  assert.equal(await page.locator('.guide-action').getAttribute('href'),'/tour')
  for (const text of ['右下角「操作说明」','右上角切换','左上角「返回工作台」','Esc']) {
    assert.ok((await article.innerText()).includes(text),text)
  }
  await page.getByRole('button',{name:'上一节'}).click()
  for(const [width,height] of [[1366,768],[1920,1080],[1024,768],[390,844]]){
    await page.setViewportSize({width,height})
    for(const [i,content] of expected.entries()){
      if(width>900)await toc.nth(i).click()
      else await page.locator('.guide-picker select').selectOption(String(i))
      assert.ok((await article.innerText()).includes(content),width+' '+content)
      assert.equal(await toc.nth(i).getAttribute('aria-current'),'step')
      await article.locator('img').evaluate(img=>img.decode())
      const shape=await page.evaluate(()=>{
        const card=document.querySelector('#guide-article')
        return {page: document.documentElement.scrollWidth, card:card.scrollWidth-card.clientWidth}
      })
      assert.ok(shape.page<=width+1 && shape.card<=1,'Layout overflows at '+width+' '+JSON.stringify(shape))
      if(process.env.QA_SHOTS && (i===0 || i===3 || i===4)){
        await page.waitForTimeout(350)
        await page.screenshot({path:process.env.QA_SHOTS+'/guide-'+width+'-'+i+'.png',fullPage:true})
      }
    }
    console.log(width+' × '+height+' passed')
  }
  await page.locator('.guide-action').click()
  await page.locator('.atlas-history__filters').waitFor()
  assert.deepEqual(errors,[])
} finally {
  await browser.close()
}
