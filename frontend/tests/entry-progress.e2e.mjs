import assert from 'node:assert/strict'
const { default: playwright } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const base = process.env.QA_BASE_URL || 'http://127.0.0.1:5173'
const browser = await playwright.chromium.launch({
  headless: true, ...(process.env.QA_BROWSER_PATH ? { executablePath: process.env.QA_BROWSER_PATH } : {}),
})
try {
  const context = await browser.newContext({ viewport: { width: 1366, height: 768 } })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  page.setDefaultTimeout(14500)
  // A different tab owns the cookie rotation lock. The timeout covers the lock as well as fetch.
  const holder = await context.newPage()
  await holder.goto(base + '/favicon.svg')
  await holder.evaluate(() => new Promise(resolve => {
    void navigator.locks.request('zhiyan-refresh-session', () => new Promise(() => resolve(true)))
  }))
  await page.route('**/api/v1/health', route => route.fulfill({ json: { status: 'healthy', database: { status: 'healthy' } } }))
  await page.route('**/api/v1/auth/refresh*', route => route.fulfill({ status: 204 }))
  await page.goto(base + '/projects')
  const progress = page.getByRole('progressbar')
  await progress.waitFor()
  const startValue = Number(await progress.getAttribute('aria-valuenow'))
  await page.getByText(/预计还需/).waitFor()
  if (process.env.QA_SHOTS) await page.screenshot({ path: process.env.QA_SHOTS + '/progress.png' })
  await page.getByText(/秒后超时/).waitFor()
  const nextValue = Number(await progress.getAttribute('aria-valuenow'))
  assert(nextValue > startValue && nextValue < 100)
  await page.getByText(/恢复登录超时/).waitFor()
  await holder.close()
  await page.getByRole('button', { name: '重新加载' }).click()
  await page.waitForURL('**/login')
  await page.locator('.atlas-health [data-healthy=true]').waitFor()
  for (const [width, height] of [[1366, 768], [1920, 1080], [390, 844]]) {
    await page.setViewportSize({ width, height })
    const chip = await page.locator('.atlas-health').boundingBox()
    const brand = await page.locator('.atlas-login__brand').boundingBox()
    const panel = await page.locator('.atlas-login__scene').boundingBox()
    assert(chip.width < 150 && chip.y >= brand.y + brand.height)
    assert(Math.abs(panel.x + panel.width - chip.x - chip.width) <= 26)
    assert(Math.abs(panel.y + panel.height - chip.y - chip.height) <= 26)
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1))
  }
  await page.setViewportSize({ width: 1366, height: 768 })
  // Never send mock credentials to the real login service.
  await page.route('**/api/v1/auth/login', () => {})
  await page.locator('#password').fill('placeholder')
  await page.getByRole('button', { name: '进入工作台' }).click()
  await page.getByRole('progressbar', { name: '验证账号' }).waitFor()
  if (process.env.QA_SHOTS) await page.screenshot({ path: process.env.QA_SHOTS + '/login-progress.png' })
  await page.getByText(/登录超时/).waitFor()
  assert(await page.getByRole('button', { name: '进入工作台' }).isEnabled())
  assert(await page.locator('#password').isEnabled())
  assert.deepEqual(errors, [])
  console.log('Entry progress, blocked session, retry, login timeout and status placement passed')
} finally {
  await browser.close()
}
