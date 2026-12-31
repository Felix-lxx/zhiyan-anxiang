// Read-only test of an existing QA drill. Block all branch writes before inspecting the payload.
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const { QA_BASE_URL: base, QA_API_URL: api, QA_DRILL_ID: id, QA_COMMUNITY_ID: community,
  QA_SCENE_ID: scene, QA_USER: user, QA_PASSWORD: password } = process.env
assert.ok(base && api && id && scene && community && user && password, 'Set QA account, workspace and exercise IDs.')
const browser = await chromium.launch({ headless: true, executablePath: process.env.QA_BROWSER_PATH })
try {
  const page = await browser.newPage({ viewport: { width: 1366, height: 768 } })
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  assert.ok((await page.request.post(api + '/auth/login', { data: { username: user, password } })).ok())
  const requests = []
  await page.route('**/branches', route => {
    requests.push(route.request().postDataJSON())
    return route.fulfill({ status: 409, json: { detail: '测试只读，不写入分支' } })
  })
  await page.goto(base + '/communities/' + community + '/operations?scene=' + scene + '&drill=' + id + '&mode=replay')
  const list = page.locator('.atlas-replay__events')
  const timeline = page.getByLabel('复盘时刻', { exact: true })
  const ready = async () => page.locator('.atlas-replay__timeline[aria-busy="false"]').waitFor()
  await timeline.waitFor()
  await ready()
  // The desktop inspector and event list are equal, with double width for
  // the scene. Check both sides of every shared workspace breakpoint.
  for (const width of [1101,1180,1181,1280,1390,1440,1520,1920,2560]) {
    await page.setViewportSize({width,height:Math.max(700,Math.round(width*.56))})
    const panels=await page.locator('.atlas-replay__grid > *').evaluateAll(elements=>elements.map(el=>{
      const {width,top}=el.getBoundingClientRect()
      return {width,top,overflow:el.scrollWidth-el.clientWidth}
    }))
    const [left,world,right]=panels
    assert.equal(panels.length,3)
    assert.ok(panels.every(p=>Math.abs(p.top-left.top)<1&&p.overflow<=1),JSON.stringify({width,panels}))
    assert.ok(Math.abs(left.width-right.width)<1&&Math.abs(world.width-2*left.width)<1,JSON.stringify({width,panels}))
  }
  await page.setViewportSize({width:1366,height:768})
  const last = Number(await timeline.getAttribute('max'))
  assert.ok(last > 2)
  const rows = list.locator('li button')
  assert.ok(await rows.count() > 5)
  const fork = async () => {
    const n = requests.length
    const response = page.waitForResponse(r => r.url().endsWith('/branches'))
    await list.locator('header button').click()
    await response
    await page.locator('.atlas-replay-error').waitFor()
    assert.equal(requests.length, n + 1)
    return requests[n]
  }
  await rows.first().click()
  await ready()
  assert.ok(await list.locator('header button').isDisabled(), 'There is no valid pre-creation branch.')
  await rows.nth(1).click()
  await ready()
  const first = await fork()
  assert.ok(first.before_sequence >= 1, 'An explicit selection forks before that event.')
  await timeline.fill(String(last))
  await ready()
  const end = await fork()
  assert.equal(end.at_seconds, last, 'Seeking must clear the previously selected decision.')
  assert.equal(end.before_sequence, undefined)
  const active = list.locator('[aria-current="time"]')
  assert.equal(await active.count(), 1)
  assert.equal(await active.innerText(), await rows.last().innerText())
  const row = await active.boundingBox(), pane = await list.boundingBox()
  assert.ok(row.y >= pane.y && row.y + row.height <= pane.y + pane.height + 1)
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
}
