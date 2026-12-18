// Chromium feeds a recorded WAV through the real microphone pipeline and Qwen services.
import assert from 'node:assert/strict'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'

const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const evidence = '../output/work-ai-acceptance'
const source = resolve(process.env.QA_AUDIO_PATH || evidence + '/qwen-closure.wav')
const { decision } = JSON.parse(readFileSync(evidence + '/qwen-app-acceptance.json', 'utf8'))
const base = process.env.QA_BASE_URL || 'http://127.0.0.1:15173'
const api = process.env.QA_API_URL || 'http://127.0.0.1:18081/api/v1'
const output = '../output/playwright/qwen-local'
mkdirSync(output, { recursive: true })
const browser = await chromium.launch({
  headless: true, executablePath: process.env.QA_BROWSER_PATH,
  args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${source}`],
})
try {
  const context = await browser.newContext({ permissions: ['microphone'], viewport: { width: 1440, height: 900 } })
  const auth = await context.request.post(api + '/auth/login', {
    data: { username: process.env.QA_USERNAME || 'admin', password: process.env.QA_PASSWORD },
  })
  assert.ok(auth.ok())
  const headers = { Authorization: 'Bearer ' + (await auth.json()).access_token }
  const created = await context.request.post(api + '/scenes/' + decision.scene_id + '/drills', {
    headers, data: { name: '千问浏览器录播验收', training_mode: 'teaching' },
  })
  assert.ok(created.ok())
  const drill = await created.json()
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.addInitScript(() => {
    const start = AudioBufferSourceNode.prototype.start
    window.qwenBuffersPlayed = 0
    AudioBufferSourceNode.prototype.start = function (...args) {
      window.qwenBuffersPlayed++
      return start.apply(this, args)
    }
  })
  await page.goto(`${base}/communities/${decision.community_id}/operations?scene=${decision.scene_id}&drill=${drill.id}`)
  const assistant = page.getByLabel('场景 AI 助手', { exact: true })
  if (!(await assistant.isVisible())) await page.locator('[data-director-action="assistant"]').click()
  await assistant.getByRole('button', { name: '场景对话', exact: true }).click()
  const composer = assistant.getByLabel('向场景助手提问', { exact: true })
  const input = assistant.getByLabel('语音输入', { exact: true })
  const recognition = page.waitForResponse(response => response.url() === api + '/speech/transcribe')
  await input.getByRole('button', { name: '语音输入', exact: true }).click()
  await input.getByRole('button', { name: /结束并识别 · [45]s/ }).first().click()
  assert.equal((await recognition).status(), 200)
  await input.locator('mark').filter({ hasText: '北门' }).waitFor()
  const draft = await composer.inputValue()
  assert.match(draft, /封闭南门.*不封北门/)
  assert.equal(await assistant.locator('.scene-assistant__message[data-role="user"]').count(), 0)
  await page.screenshot({ path: output + '/transcript-review.png' })

  await composer.fill('现场情况')
  await assistant.getByRole('button', { name: '离线解读', exact: true }).click()
  const speak = assistant.getByRole('button', { name: '朗读这条回答', exact: true })
  const synthesized = page.waitForResponse(response => response.url() === api + '/speech/synthesize' && response.ok())
  await speak.click()
  const wave = await synthesized
  assert.equal(wave.headers()['x-audio-sample-rate'], '24000')
  assert.equal((await wave.body()).subarray(0, 4).toString(), 'RIFF')
  await page.waitForFunction(() => window.qwenBuffersPlayed > 0)
  await assistant.getByText('千问本地语音', { exact: true }).waitFor()
  await assistant.getByRole('button', { name: '停止朗读', exact: true }).click()
  await speak.waitFor()
  await input.getByRole('button', { name: '语音输入', exact: true }).click()
  await input.getByRole('button', { name: '取消', exact: true }).click()
  assert.equal(await composer.inputValue(), '')
  assert.deepEqual(errors, [])
  writeFileSync(output + '/result.json', JSON.stringify({ draft, realAsr: true, realTts: true, stopped: true,
    canceledWithoutDraft: true, pageErrors: errors }, null, 2))
  console.log('Actual Qwen microphone transcription, editable draft, local WAV playback and cancel passed.')
} finally {
  await browser.close()
}
