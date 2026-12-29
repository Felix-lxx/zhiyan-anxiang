// Run from frontend/. Build in memory and intercept every request, including saves and publishing.
import assert from 'node:assert/strict'
import { build } from 'vite'
import vue from '@vitejs/plugin-vue'
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const { output } = await build({
  configFile: false, logLevel: 'error',
  plugins: [vue(), {
    name: 'inspect-arena-selection',
    enforce: 'pre',
    resolveId(id) { if (id.endsWith('/DigitalTwinArena.vue')) return '\0test-arena' },
    load(id) {
      // Exercise the actual scene preview, replacing only the WebGL runtime.
      if (id === '\0test-arena') return `import { h } from 'vue'
        export default { props: ['groundSelection','roomSelection','facilityIds'],
          render() { return h('div',{id:'arena', 'data-picking':Boolean(this.groundSelection||this.roomSelection||this.facilityIds)}) } }`
    },
  }],
  build: { write:false, target:'esnext', minify:false, rollupOptions:{input:'tests/scenario-preparation.html'} },
})
const assets = new Map(output.map(part => ['/'+part.fileName, part.code ?? part.source]))
const browser = await chromium.launch({headless:true, executablePath:process.env.QA_BROWSER_PATH})
const site = {
  bounds_m:[100,100], objects:[],
  nodes:[{id:'a',name:'北侧路口',x:10,y:15,is_exit:true},{id:'b',name:'路口',x:40,y:15,is_exit:false}],
  edges:[{id:'ab',start_node_id:'a',end_node_id:'b',name:'北路',width_meters:5,status:'open'}],
}
const cases = [
  ['night_charging_shed_fire','charging_shed','巡检车确认充电棚火情后',1366,768],
  ['kitchen_fire','kitchen','楼内烟感报警后',1920,1080],
  ['outdoor_patrol','outdoor_point','巡检车发现隐患后',1440,900],
]
try {
  for (const [code,source,trigger,width,height] of cases) {
    const page = await browser.newPage({viewport:{width,height},reducedMotion:'reduce'})
    page.setDefaultTimeout(6000)
    const errors = [], calls = []
    page.on('pageerror', e => errors.push(e.message))
    await page.addInitScript(() => localStorage.setItem('patrol-guide-v1','read'))
    const patrol = code==='outdoor_patrol'
    const scene = {id:'case', name:code, status:'draft',capabilities:{code,can_run:true,can_preview:true},
      versions:[{version_number:1,parameters:{fire_source_type:source,fire_source_object_id:patrol?null:'target'}}]}
    const objects = [{id:'target',object_type:source==='kitchen'?'building':'charging_shed',name:'起火位置',floors:4,rooms:[{id:'east',label:'东户'}]}]
    let fail = true
    await page.route('**/*', route => {
      const request = route.request(), path = new URL(request.url()).pathname
      if (assets.has(path)) return route.fulfill({body:assets.get(path),
        contentType:path.endsWith('.html')?'text/html':path.endsWith('.css')?'text/css':'application/javascript'})
      if (!path.startsWith('/__scenario_layout__/')) return route.abort()
      const action = path.split('/').at(-1)
      calls.push(action)
      if (action === 'parameters') {
        if (fail) {
          fail = false
          return route.fulfill({status:503,json:{detail:'测试保存中断'}})
        }
        scene.versions[0].parameters = request.postDataJSON()
        return route.fulfill({json:scene})
      }
      const json = {
        'scene-templates':[], scenes:[scene], 'map-objects':objects, 'fire-sources':objects, 'patrol-map':site,
        preview:{simulation:{road_network:site, vehicles:[], environment:{}, patrol:{vehicles:[],detected_s:6}}},
        'decision-points':[],validate:{passed:true,version_number:1,issues:[],issue_details:[]},publish:{},
      }[action]
      if (json===undefined) errors.push('Unexpected endpoint '+path)
      return route.fulfill({json:json??{}})
    })
    await page.goto('http://scene.test/tests/scenario-preparation.html?scene=case&preparation=0')
    const steps = page.locator('.atlas-preparation__step')
    const next = page.locator('.preparation-next')
    const back = page.locator('.preparation-navigation').getByText('上一步')
    const at = async n => {
      await steps.nth(n-1).and(page.locator('[aria-current="step"]')).waitFor()
      assert.ok(await page.locator('main').evaluate(el => el.scrollWidth <= el.clientWidth+1), code+' step '+n)
    }
    await at(1)
    await steps.first().getByText(/1 段路/).waitFor()
    await next.click()
    await at(2)
    if (patrol) {
      assert.equal(await page.locator('.patrol-map--pick').count(),0)
      assert.equal(await page.getByText('试用入门示例',{exact:true}).count(),0)
      await page.locator('.patrol-map').click()
      await page.getByText('三维图',{exact:true}).click()
      await page.locator('#arena[data-picking=false]').waitFor({state:'attached'})
    }
    await page.locator('#resident-count').fill('0')
    assert.ok(await next.isDisabled())
    await page.locator('.preparation-feedback').getByText(/参演居民数须为/).waitFor()
    await page.locator('#resident-count').fill('12')
    await steps.nth(1).getByText(/12 人/).waitFor()
    await next.click()
    await at(3)
    if (patrol) {
      await page.locator('#arena[data-picking=true]').waitFor({state:'attached'})
      await page.getByText('二维图',{exact:true}).click()
      await page.getByText('试用入门示例',{exact:true}).click()
      await page.getByText('查看采样结果',{exact:true}).click()
      await page.locator('.patrol-coach').getByText(/第 6 秒/).waitFor()
    }
    await next.click()
    await page.getByRole('alert').filter({hasText:'测试保存中断'}).waitFor()
    await at(3)
    assert.ok(!calls.includes('decision-points'))
    await next.click()
    await at(4)
    assert.equal(await page.locator('#decision-trigger').inputValue(),trigger)
    assert.equal(scene.versions[0].parameters.resident_count,12)
    assert.equal(calls.filter(c=>c==='parameters').length,2)
    if (patrol) {
      assert.deepEqual(scene.versions[0].parameters.ground_point,{x:16,y:15})
      await page.locator('.patrol-map').click()
      assert.equal(await page.locator('.patrol-map--pick').count(),0)
    }
    await back.click()
    await at(3)
    await next.click()
    await at(4)
    await next.click()
    await at(5)
    await page.getByRole('button',{name:'发布当前版本',exact:true}).click()
    await page.getByRole('button',{name:/进入演练/}).waitFor()
    assert.equal(calls.filter(c=>c==='parameters').length,2)
    assert.deepEqual(calls.filter(c=>['validate','publish'].includes(c)),['validate','publish'])
    await steps.nth(1).click()
    await page.locator('#resident-count').fill('13')
    await page.locator('.atlas-preparation__heading').getByText('保存并检查').click()
    await at(5)
    await page.getByRole('button',{name:'发布当前版本',exact:true}).waitFor()
    assert.equal(scene.versions[0].parameters.resident_count,13)
    assert.deepEqual(calls.filter(c=>['parameters','validate'].includes(c)).slice(-2),['parameters','validate'])
    assert.deepEqual(errors,[])
    console.log(code, width+'x'+height, 'OK')
    await page.close()
  }
} finally {await browser.close()}
