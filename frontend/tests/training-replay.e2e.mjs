// Read-only checks against the existing local acceptance archives. No test fixtures are created.
// Set QA_BASE_URL, QA_API_URL, QA_USERNAME and QA_PASSWORD, then run this file with Node.
// QA_TRAINING_ARCHIVE and QA_REPLAY_OUTPUT may override the input path and screenshots folder.
import { strict as assert } from 'node:assert'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const { QA_BASE_URL, QA_API_URL, QA_USERNAME, QA_PASSWORD, QA_BROWSER_PATH } = process.env
assert.ok(QA_BASE_URL && QA_API_URL && QA_USERNAME && QA_PASSWORD, 'Set the QA server URLs and login variables.')
const root = fileURLToPath(new URL('../../output/training-polish/', import.meta.url))
const report = JSON.parse(await readFile(process.env.QA_TRAINING_ARCHIVE || resolve(root, 'acceptance.json'), 'utf8'))
const output = process.env.QA_REPLAY_OUTPUT || resolve(root, 'replay-checks')
await mkdir(output, { recursive: true })
const browser = await chromium.launch({ headless: true, ...(QA_BROWSER_PATH && { executablePath: QA_BROWSER_PATH }) })
const context = await browser.newContext({ locale: 'zh-CN' })
const page = await context.newPage()
page.setDefaultTimeout(35000)
const summary = [], errors = []
const evidenceOnly = process.argv.includes('--evidence-only')
const replay = page.locator('.atlas-replay')
const panel = replay.locator('.atlas-replay__evidence')
const button = (scope, name) => scope.getByRole('button', { name, exact: true })
page.on('pageerror', error => errors.push(error.message))
await page.route('**/api/v1/**', route => {
  if (['GET', 'HEAD', 'OPTIONS'].includes(route.request().method())) return route.continue()
  // During each full-page load App.vue revalidates the login cookie.
  if (route.request().method() === 'POST' && new URL(route.request().url()).pathname.endsWith('/auth/refresh')) return route.continue()
  errors.push('Unexpected API write ' + route.request().method() + ' ' + new URL(route.request().url()).pathname)
  return route.abort()
})

async function screenshot(name) {
  await page.screenshot({ path: resolve(output, name + '.png') })
}
async function checkEvidence(data, name, events, record) {
  const row = panel.locator('.replay-loss button').filter({ hasText: name })
  await row.click()
  const heading = panel.locator(':scope > h3')
  const rule = panel.locator('.atlas-replay__rule').filter({ hasText: '计分依据' }).first()
  assert.ok((await heading.textContent()).includes(name), 'The selected criterion should become visible.')
  const detail = data.score.details.find(item => item.name === name)
  assert.equal((await rule.locator('p').first().textContent()).trim(), detail.evidence.trim())
  const visible = await panel.evaluate(p => {
    const rect = p.getBoundingClientRect()
    const title = p.querySelector(':scope > h3').getBoundingClientRect()
    const rule = p.querySelector('.atlas-replay__rule p').getBoundingClientRect()
    return title.top >= rect.top - 1 && rule.top < rect.bottom - 16
  })
  assert.ok(visible, 'A loss click must reveal the evidence text without a second manual scroll.')
  for (const event of events) {
    const link = rule.locator('.replay-references button').filter({ hasText: new RegExp('#' + event.sequence + '\\s') })
    assert.equal(await link.count(), 1, 'Missing evidence link #' + event.sequence)
    await link.click()
    await page.waitForFunction(expected => {
      const selected = document.querySelector('.atlas-replay__events [aria-current="time"]')
      return selected?.getAttribute('aria-pressed') === 'true'
        && selected.querySelector('strong')?.textContent === expected.message
        && selected.querySelector('small')?.textContent.includes('#' + expected.sequence + ' ')
        && document.querySelector('[aria-label="复盘时刻"]')?.value === String(expected.at)
    }, { message: event.message, at: event.elapsed_seconds, sequence: event.sequence })
    record.links.push({ sequence: event.sequence, at: event.elapsed_seconds, type: event.event_type })
  }
}
async function checkRoadRecovery(data, get, record) {
  record.vehicle = []
  for (const [kind, state] of [
    ['vehicle.dispatched','moving'], ['inject.channel_blocked','blocked'],
    ['road.reopened','moving'], ['vehicle.arrived','arrived']
  ]) {
    const event = data.events.find(e => e.event_type === kind)
    assert.ok(event, 'Missing archived event ' + kind)
    const { simulation } = await get('/drills/' + encodeURIComponent(data.id) + '/replay?at_seconds=' + event.elapsed_seconds)
    const truck = simulation.vehicles.find(v => v.kind === 'firetruck')
    assert.equal(truck.state, state)
    if (state === 'blocked') assert.equal(truck.remaining_seconds, null, 'A blocked route cannot have an ETA.')
    if (state === 'moving') assert.ok(truck.remaining_seconds > 0)
    if (state === 'arrived') assert.equal(truck.remaining_seconds, 0)
    const road = event.payload.road_edge_id ?? event.payload.blocked_edge_id
    if (kind === 'inject.channel_blocked' || kind === 'road.reopened') {
      assert.equal(simulation.road_network.edges.find(e => e.id === road)?.status, state === 'blocked' ? 'blocked' : 'open')
    }
    record.vehicle.push({ event: kind, at: event.elapsed_seconds, state })
  }
}
async function checkComparison(scene, mode, record) {
  const baseline = scene.runs[mode === 'early' ? 'normal' : 'late']
  const candidate = scene.runs[mode]
  await button(panel, '对比两轮结果').click()
  const sheet = panel.locator('.comparison-sheet')
  const picker = sheet.locator('select')
  await sheet.locator('.comparison-result').waitFor()
  assert.equal(await picker.nth(1).inputValue(), candidate.id, 'History must compare the drill actually opened.')
  // Test from explicit archives, even when newer drills exist in the same scene.
  if (await picker.first().inputValue() !== baseline.id) await picker.first().selectOption(baseline.id)
  async function compare(first, second) {
    const result = page.waitForResponse(response => {
      const url = new URL(response.url())
      return url.pathname.endsWith('/scenes/' + scene.id + '/outcome-comparison')
        && url.searchParams.get('baseline_id') === first.id && url.searchParams.get('candidate_id') === second.id
    })
    await button(sheet, '生成对比').click()
    const response = await result
    assert.ok(response.ok(), 'Comparison failed.')
    const { comparison } = await response.json()
    assert.equal(comparison.baseline.id, first.id)
    assert.equal(comparison.candidate.id, second.id)
    assert.equal(comparison.delta.counted, second.counted - first.counted)
    assert.equal(comparison.delta.tasks_completed, second.verified - first.verified)
    assert.equal(comparison.delta.score, second.score - first.score)
    const table = sheet.locator('.comparison-table-wrap')
    await table.waitFor()
    const score = table.getByRole('row').filter({ hasText: '综合评分' })
    const expected = comparison.delta.score
    const label = (expected > 0 ? '+' : '') + expected + '分'
    await score.locator('.delta').filter({hasText: label}).waitFor()
    if (mode === 'early') {
      assert.equal(comparison.comparability.can_rank, false, 'Ending a drill prematurely is not a speed improvement.')
      assert.ok(comparison.comparability.end_differences.length)
      assert.deepEqual(comparison.improvements, [])
      assert.deepEqual(comparison.regressions, [])
      assert.equal(await table.locator('.delta:not([data-tone="neutral"])').count(), 0)
      assert.equal(await sheet.locator('.comparison-findings').count(), 0)
    } else if (comparison.comparability.status === 'matched') {
      assert.equal(comparison.comparability.can_rank, true, 'Completed drills should be comparable.')
      assert.equal(await score.locator('.delta').getAttribute('data-tone'), expected > 0 ? 'better' : expected < 0 ? 'worse' : 'neutral')
    }
    return { scoreDelta: expected, canRank: comparison.comparability.can_rank, conditions: comparison.comparability.status }
  }
  record.comparison = await compare(baseline, candidate)
  await sheet.locator('.comparison-basis').evaluate(el => el.scrollIntoView({block:'start'}))
  await screenshot(record.name + '-comparison')
  await button(sheet, '交换基线与复演训练').click()
  assert.equal(await sheet.locator('.comparison-result').count(), 0, 'Swapping rounds must clear a stale comparison.')
  const swapped = await compare(candidate, baseline)
  assert.equal(swapped.scoreDelta + record.comparison.scoreDelta, 0)
  assert.equal(swapped.canRank, record.comparison.canRank)
  await button(sheet, '关闭训练对比').click()
  await sheet.waitFor({state:'hidden'})
}
async function checkReplay(caseName, scene, mode, width, get) {
  const run = scene.runs[mode]
  assert.ok(run?.id && run.status === 'ended', 'Use already ended acceptance drills.')
  const data = await get('/drills/' + encodeURIComponent(run.id))
  assert.equal(data.status, 'ended')
  assert.equal(data.scene_id, scene.id)
  assert.equal(data.elapsed_seconds, run.elapsed)
  assert.equal(data.score.total_score, run.score)
  const name = [caseName, mode, width].join('-')
  await page.setViewportSize({ width, height: width === 1366 ? 768 : 1080 })
  const query = new URLSearchParams({ scene: scene.id, drill: run.id, mode: 'replay' })
  await page.goto(QA_BASE_URL + '/communities/' + encodeURIComponent(report.community) + '/operations?' + query)
  await panel.waitFor()
  assert.equal(await replay.locator('.atlas-replay__heading h1').innerText(), data.name)
  assert.equal(Number(await replay.locator('.atlas-replay__score b').innerText()), run.score)
  assert.ok(await button(panel, '再练一轮').isEnabled())
  const outcome = panel.locator('.training-outcome')
  const labels = (await outcome.locator('dt').allTextContents()).map(x => x.trim())
  assert.deepEqual(labels, ['人员撤离', '集合清点', '任务核验', '火情控制'])
  const values = await outcome.locator('dd').allTextContents()
  for (const [index, actual, total] of [[0,run.arrived,run.total],[1,run.counted,run.total],[2,run.verified,run.tasks]]) {
    assert.ok(values[index].replaceAll(/\s/g, '').includes(actual + '/' + total))
  }
  assert.equal(values[3].includes('仍有火情'), run.fire > 0)
  const record = { name, values, score: run.score, links: [] }
  if (mode === 'early') {
    await checkEvidence(data, '疏散与清点', [], record)
    await screenshot(name + '-evidence')
    const events = data.events.filter(e => ['robot.alarm_confirmed','participant.acknowledge'].includes(e.event_type))
      .sort((a,b) => a.sequence - b.sequence)
    assert.ok(events.some(e => e.event_type === 'robot.alarm_confirmed'))
    assert.ok(events.some(e => e.event_type === 'participant.acknowledge'))
    await checkEvidence(data, '感知与响应', events, record)
    await screenshot(name + '-response')
  } else if (mode === 'late') {
    const events = data.events.filter(e => e.event_type === 'task.overdue')
    assert.ok(events.length > 0 && events.length === run.late)
    await checkEvidence(data, '按时核验处置', events, record)
    await screenshot(name + '-deadline')
    await checkRoadRecovery(data, get, record)
  }
  if (!evidenceOnly && mode !== 'late') await checkComparison(scene, mode, record)
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1))
  summary.push(record)
  console.log(name, 'verified', record.links.map(e => '#' + e.sequence + '@' + e.at))
}

try {
  const login = await context.request.post(QA_API_URL + '/auth/login', {
    data: { username: QA_USERNAME, password: QA_PASSWORD }
  })
  assert.ok(login.ok(), 'Unable to sign in')
  const headers = { Authorization: 'Bearer ' + (await login.json()).access_token }
  const get = async path => {
    const response = await context.request.get(QA_API_URL + path, { headers })
    assert.ok(response.ok(), path + ' status ' + response.status())
    return response.json()
  }
  for (const [key, scene] of Object.entries(report.scenes)) {
    const widths = key === 'kitchen' ? [1920, 1366] : [1366, 1920]
    await checkReplay(key, scene, 'early', widths[0], get)
    await checkReplay(key, scene, 'late', widths[1], get)
    if (!evidenceOnly) await checkReplay(key, scene, 'normal', widths[0], get)
  }
  assert.deepEqual(errors, [])
} catch (error) {
  await screenshot('failure').catch(() => {})
  throw error
} finally {
  await writeFile(resolve(output, 'results.json'), JSON.stringify({summary,errors}, null, 2))
  await browser.close()
}
