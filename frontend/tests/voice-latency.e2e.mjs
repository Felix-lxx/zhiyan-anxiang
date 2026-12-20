// Run only on a Vite QA server with Qwen. Creates synthetic speech receipts.
// Measures the first non-silent mixer block, not sound pressure at a speaker.
import assert from 'node:assert/strict'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const { QA_BASE_URL: base, QA_API_URL: api, QA_DRILL_ID: id, QA_USER: user, QA_PASSWORD: password } = process.env
assert.ok(base && api && id && user && password)
const browser = await chromium.launch({ headless: true, executablePath: process.env.QA_BROWSER_PATH })
try {
  const page = await browser.newPage()
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  const login = await page.request.post(api + '/auth/login', { data: { username: user, password } })
  assert.ok(login.ok())
  await page.goto(base, { waitUntil: 'domcontentloaded' })
  await page.evaluate(async ({ addr, auth, drillId }) => {
    const { ApiClient } = await import('/src/api/client.ts')
    const { playback } = await import('/src/audio/playback.ts')
    const client = new ApiClient(addr, () => auth)
    let record, meter, expected, context, setup
    let calls = 0
    const createBufferSource = AudioContext.prototype.createBufferSource
    AudioContext.prototype.createBufferSource = function () {
      const node = createBufferSource.call(this)
      node.connect(meter)
      const start = node.start.bind(node)
      node.start = function (at) {
        if (record) {
          record.firstScheduledMs ??= Math.round(performance.now() - record.origin)
          record.frames++
          if (expected != null && at - expected > .02) record.underflowsMs.push(Math.round(1000 * (at - expected)))
          expected = at + node.buffer.duration
          record.audioMs += 1000 * node.buffer.duration
        }
        return start(at)
      }
      return node
    }
    const send = client.speechStream.bind(client)
    client.speechStream = (...args) => { calls++; return send(...args) }
    window.AudioContext = class extends AudioContext {
      constructor(...args) { super(...args); context = this }
    }
    const button = document.createElement('button')
    button.id = 'init-audio'
    button.textContent = '启动音频验证'
    button.style.cssText = 'position:fixed;left:4px;top:4px;z-index:999999;'
    button.onclick = () => {
      playback.enable()
      setup = (async () => {
        await context.audioWorklet.addModule('/tests/voice-meter.js')
        meter = new AudioWorkletNode(context, 'meter')
        meter.port.onmessage = () => {
          if (record) record.onsetMs ??= Math.round(performance.now() - record.origin)
        }
        meter.connect(context.destination)
      })()
    }
    document.body.appendChild(button)
    window.verifyAudio = async ({ text, priority, interrupt, invalid }) => {
      await setup
      const owner = Symbol(), recorder = Symbol()
      const wait = t => new Promise(resolve => setTimeout(resolve, t))
      expected = null
      const start = calls
      record = { origin: performance.now(), frames: 0, audioMs: 0, underflowsMs: [], source: '', caption: false }
      let valid = !invalid
      playback.enqueue({ owner, text, priority, api: client, drillId, valid: () => valid })
      while (playback.state.value.owner === owner && performance.now() - record.origin < 42000) {
        if (playback.state.value.source) record.source = playback.state.value.source
        if (playback.state.value.caption === text) record.caption = true
        if (interrupt && record.stopConfirmed == null && performance.now() - record.origin > 450) {
          if (interrupt === 'mic') playback.record(recorder, true)
          else { valid = false; playback.prune() }
          record.stopConfirmed = !playback.state.value.owner
          playback.record(recorder, false)
        }
        await wait(12)
      }
      record.completedMs = Math.round(performance.now() - record.origin)
      record.calls = calls - start
      record.failed = playback.state.value.failedOwner === owner || playback.state.value.owner === owner
      record.audioMs = Math.round(record.audioMs)
      delete record.origin
      const results = record
      record = null
      playback.clear()
      await wait(400)
      return results
    }
    window.endAudio = () => playback.close()
  }, { addr: api, auth: (await login.json()).access_token, drillId: id })
  await page.locator('#init-audio').click()
  const jobs = [
    ['cached', '巡检车发现隐患，请核验。', true],
    ['cached2', '发现火情，请查看现场。', true],
    ['free', '现在检查三号楼的巡检记录。', false],
    ['invalid', '发现火情，请查看现场。', true, null, true],
    ['cutoff', '道路封禁，请检查路线。', true, 'expiry'],
    ['mic', '本场演练中有两名居民，请先核对人员位置。', false, 'mic'],
    ['following', '消防栓故障，请检查水源。', true],
  ]
  for (const [name, text, priority, interrupt, invalid] of jobs) {
    const result = await page.evaluate(job => window.verifyAudio(job), { text, priority, interrupt, invalid })
    console.log(name, JSON.stringify(result))
    if (invalid) {
      assert.equal(result.calls, 0)
      assert.equal(result.frames, 0)
    } else if (interrupt) {
      assert.equal(result.stopConfirmed, true)
    } else {
      assert.ok(!result.failed && result.caption && result.source === 'qwen')
      assert.ok(result.frames > 0 && result.onsetMs > 0 && result.onsetMs < result.completedMs)
      assert.deepEqual(result.underflowsMs, [])
    }
  }
  await page.evaluate(() => window.endAudio())
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
}
