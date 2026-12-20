// Local QA only. Run against a frozen, multi-event drill in Chromium.
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const { QA_BASE_URL: base, QA_API_URL: api, QA_DRILL_ID: id, QA_COMMUNITY_ID: community,
  QA_SCENE_ID: scene, QA_USER: user, QA_PASSWORD: password } = process.env
assert.ok(base && api && id && scene && community && user && password)
const browser = await chromium.launch({ headless: true, executablePath: process.env.QA_BROWSER_PATH })
try {
  const page = await browser.newPage({ viewport: { width: 1366, height: 768 } })
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('response', r => { if (r.status() >= 400) errors.push([r.status(), new URL(r.url()).pathname]) })
  assert.ok((await page.request.post(api + '/auth/login', { data: { username: user, password } })).ok())
  const cd = await page.context().newCDPSession(page)
  await cd.send('Performance.enable')
  await cd.send('HeapProfiler.enable')
  await page.goto(base + '/communities/' + community + '/operations?scene=' + scene + '&drill=' + id + '&mode=replay')
  await page.evaluate(() => { window.retiredViews = [] })
  const ready = async () => page.locator('.atlas-replay__timeline>div span').filter({ hasText: '历史快照' }).waitFor()
  const snapshot = async cycle => {
    await cd.send('HeapProfiler.collectGarbage')
    const stats = Object.fromEntries((await cd.send('Performance.getMetrics')).metrics.map(m => [m.name, m.value]))
    const retained = await page.evaluate(() => window.retiredViews.filter(pair => pair.some(ref => ref.deref())).length)
    const record = { cycle, retained, heapMB: Math.round(stats.JSHeapUsedSize / 104857.6) / 10,
      listeners: stats.JSEventListeners, nodes: stats.Nodes, canvases: await page.locator('canvas').count() }
    console.log(JSON.stringify(record))
    return record
  }
  const start = Date.now()
  for (let i = 1; i <= 10; i++) {
    const slider = page.getByLabel('复盘时刻', { exact: true })
    await page.locator('.atlas-replay canvas').first().waitFor()
    await page.locator('.professional-review').waitFor()
    await ready()
    await page.evaluate(() => {
      const view = document.querySelector('.atlas-replay')
      window.retiredViews.push([new WeakRef(view), new WeakRef(view.querySelector('canvas'))])
    })
    const end = Number(await slider.getAttribute('max'))
    for (const t of [0, 2, 4, 7, 20, 24, 36, 217, 289, 587, 592, end]) await slider.fill(String(Math.min(t, end)))
    await ready()
    for (const t of [Math.min(end, 20), end]) {
      await slider.fill(String(t))
      await ready()
    }
    await page.getByRole('button', { name: '返回现场', exact: true }).click()
    const enter = page.getByRole('button', { name: '打开复盘评分', exact: true })
    await enter.waitFor()
    await page.waitForTimeout(1650)
    await snapshot(i)
    if (i < 10) await enter.click()
  }
  await page.waitForTimeout(5000)
  const result = await snapshot('settled')
  console.log('seconds', (Date.now() - start) / 1000)
  assert.equal(result.retained, 0, 'Detached replay views or WebGL canvases are still referenced.')
  assert.equal(result.canvases, 1)
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
}
