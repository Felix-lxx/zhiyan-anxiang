// Requires disposable QA services. Creates a kitchen, a draft run and a completed run.
import assert from 'node:assert/strict'
import { mkdirSync, readFileSync } from 'node:fs'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
assert.ok(process.env.QA_PASSWORD)
const base = process.env.QA_BASE_URL || 'http://127.0.0.1:5181'
const api = process.env.QA_API_URL || 'http://127.0.0.1:8011/api/v1'
const out = '../output/playwright/preparation-report'
mkdirSync(out, {recursive:true})
const browser = await chromium.launch({headless:true, executablePath:process.env.QA_BROWSER_PATH})
const context = await browser.newContext({viewport:{width:1440,height:900}})
const page = await context.newPage(), errors = []
page.on('pageerror', e=>errors.push(e.message))
let headers = {}
async function call(path, data, method = data ? 'POST' : 'GET') {
  const res = await context.request.fetch(api+path, {headers,method,data})
  assert.ok(res.ok(), path+' '+res.status()+' '+(res.ok()?'':await res.text()))
  return res.json()
}
try {
  const login = await call('/auth/login',{username:'admin',password:process.env.QA_PASSWORD})
  headers = {Authorization:'Bearer '+login.access_token}
  const community = await call('/communities/demo',{})
  const template = (await call('/scene-templates')).find(t=>t.code==='kitchen_fire')
  const scene = await call('/communities/'+community.id+'/scenes',{template_id:template.id,name:'居民厨房火灾'})
  const sceneRoot = '/scenes/'+scene.id
  const source = (await call(sceneRoot+'/fire-sources'))[0]
  await call(sceneRoot+'/parameters',{...scene.versions.at(-1).parameters,fire_source_object_id:source.id,
    fire_floor:2,fire_room:'east',resident_count:8,community_profile:'night_shift',duty_staff_count:2},'PATCH')
  await call(sceneRoot+'/publish',{})
  await page.goto(base+'/communities/'+community.id+'/scenes?scene='+scene.id)
  await page.locator('#resident-count').waitFor()
  const canvas = await page.locator('.scene-live-preview canvas').last().elementHandle()
  const steps = page.locator('.atlas-preparation__step')
  for (const [width,height] of [[1920,1080],[1440,900],[1366,768],[1181,650],[1024,780],[390,844]]) {
    await page.setViewportSize({width,height})
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    if (width>1180) {
      const layout = await steps.evaluateAll(all=>{
        const nav = all[0].parentElement
        const bottom = el=>el.getBoundingClientRect().bottom
        const font = selector=>parseFloat(getComputedStyle(all[0].querySelector(selector)).fontSize)
        return {
          textFits:all.every(b=>{
            const s=b.querySelector('small')
            return s.offsetHeight>0 && s.offsetHeight<=parseFloat(getComputedStyle(s).lineHeight)+1 && b.scrollWidth<=b.clientWidth
          }),
          title:font('strong'), description:font('small'), number:font('b'),
          overflow:nav.scrollHeight-nav.clientHeight,
          alignment:bottom(nav.querySelector('.atlas-preparation__new-scene'))-bottom(document.querySelector('.atlas-preparation__canvas')),
        }
      })
      assert.ok(layout.textFits && layout.title>=20 && layout.description>=16 && layout.number>=24 &&
        layout.overflow<=1 && Math.abs(layout.alignment)<=1,JSON.stringify({width,height,layout}))
    }
    await page.screenshot({path:out+'/scene-'+width+'.png'})
  }
  await page.setViewportSize({width:1440,height:900})
  const transition = index=>steps.nth(index).evaluate(async button=>{
    button.click()
    await new Promise(resolve=>requestAnimationFrame(resolve))
    return document.querySelector('.atlas-preparation__marker').style.transform
  })
  assert.ok(await transition(2))
  await transition(0)
  await transition(3)
  await transition(1)
  await page.waitForFunction(()=>!document.querySelector('.atlas-preparation__marker').style.transform)
  assert.equal(await steps.nth(1).getAttribute('aria-current'),'step')
  assert.ok(await canvas.evaluate(node=>node.isConnected))
  await page.emulateMedia({reducedMotion:'reduce'})
  assert.equal(await transition(4),'')
  await call(sceneRoot+'/drills',{name:'待开始的厨房演练',time_scale:1})
  const run = await call(sceneRoot+'/drills',{name:'厨房火灾夜班协同演练',time_scale:4,training_mode:'teaching'})
  const root = '/drills/'+run.id
  const state = action=>call(root+'/state',{action},'PATCH')
  async function until(predicate) {
    const deadline = Date.now()+30000
    while (Date.now()<deadline) {
      const snapshot = await call(root)
      if (predicate(snapshot)) return snapshot
      await page.waitForTimeout(400)
    }
    throw new Error('Timed out waiting for a recorded simulation event')
  }
  await state('start')
  const alarm = await until(s=>s.events.some(event=>event.event_type==='robot.alarm_confirmed'))
  await call(root+'/participant-actions',{role:'物业/网格员',action:'acknowledge',message:'已收到厨房火情警报'})
  await call(root+'/participant-actions',{role:'应急指挥人员',action:'arrived',message:'社区指挥人员到岗'})
  const gas = alarm.tasks.find(task=>task.kind==='gas_off')
  const actions = root+'/tasks/'+gas.id+'/actions'
  await call(actions,{action:'accept'})
  await call(actions,{action:'arrive'})
  await until(s=>s.tasks.find(task=>task.id===gas.id).can_report)
  await call(actions,{action:'report',evidence:'已完成厨房燃气处置并报告结果'})
  await call(actions,{action:'submit',evidence:'值班组已核对厨房处置记录'})
  await state('pause')
  await state('resume')
  await call(root+'/participant-actions',{role:'物业/网格员',action:'resource_ready',message:'值班组已核对现场物资'})
  await state('end')
  await page.goto(base+'/projects?section=history')
  const download = page.getByRole('button',{name:'导出本页报表'})
  async function exportPdf(name) {
    const [file] = await Promise.all([page.waitForEvent('download'),download.click()])
    assert.ok(file.suggestedFilename().endsWith('.pdf'))
    await file.saveAs(out+'/'+name+'.pdf')
    assert.equal(readFileSync(out+'/'+name+'.pdf').subarray(0,5).toString(),'%PDF-')
  }
  await exportPdf('history')
  // Repeat runs can share drill names. Filter by this test's actual scene before checking the exported IDs.
  const filtered = page.waitForResponse(response => {
    const url = new URL(response.url())
    return url.pathname.endsWith('/drill-history') && url.searchParams.get('status') === 'ended'
      && url.searchParams.get('scene_id') === scene.id
  })
  await page.getByLabel('演练状态',{exact:true}).selectOption('ended')
  await page.getByLabel('所属场景',{exact:true}).selectOption(scene.id)
  assert.deepEqual((await (await filtered).json()).items.map(item => item.id), [run.id])
  await page.locator('.atlas-history tbody tr').filter({hasText:run.name}).waitFor()
  await page.route('**/drill-history/report.pdf',route=>route.fulfill({
    status:503,contentType:'application/json',body:JSON.stringify({detail:'报表暂不可用'})}),{times:1})
  await download.click()
  await page.getByText('报表暂不可用',{exact:true}).waitFor()
  const sent = page.waitForRequest(req=>req.method()==='POST' && req.url().endsWith('/report.pdf'))
  await exportPdf('analysis')
  assert.deepEqual((await sent).postDataJSON().drill_ids,[run.id])
  assert.deepEqual(errors,[])
  console.log('Passed layout, rapid switches, reduced motion, PDF download, filter and retry')
} finally {
  await browser.close()
}
