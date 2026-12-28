// Production components + isolated protocol fixture. Backend execution is verified separately.
import assert from 'node:assert/strict'
import { mkdirSync } from 'node:fs'
import { resolve } from 'node:path'
const { default: playwright } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const browser = await playwright.chromium.launch({headless:true,...(process.env.QA_BROWSER_PATH?{executablePath:process.env.QA_BROWSER_PATH}:{})})
const output=resolve('../output/playwright/agent-plans');mkdirSync(output,{recursive:true})
try {
  const page=await browser.newPage(), errors=[]
  page.on('pageerror',error=>{errors.push(error.message);console.error(error.message)})
  let run=null
  let planReads=0
  const responsibilities={version:1,at_seconds:0,counts:{households:3,unconfirmed:2,direct_contact:1,assistance:1,blocked:0,uncounted:0,pending_tasks:2,staff_total:2,staff_available:1},issues:[
    {id:'h',kind:'household',target_id:'house-long',label:'三号楼二单元三层东侧住户 · 需要直接联系',reason:'需直接联系，广播覆盖不能代替收到回执'}],remaining_issues:0,notice:'依据当前回执。'}
  const candidate=id=>({id,title:id==='one'?'路径优先分流':'风险与容量分流',can_apply:true,reason:'确认后执行，护送按资源分批。',coverage:'30 秒居民与首批护送预演。',forecast_at:0,forecast_seconds:30,
    baseline_metrics:{arrived:0,exposed:1,queue_seconds:20},
    allocation:{rule:id==='one'?'path':'risk_capacity',description:'综合实际行程、烟气风险与共享通道需求；最终结果由30秒仿真核对。',changed_residents:1,same_allocation:false,peak_risk:40,
      bottlenecks:[{edge_id:'stairs',name:'三号楼二层西侧楼梯及门厅连接',assigned:1,waiting:3,flow_capacity:.72,risk_score:40,resident_id:'resident-test'}]},
    geometry_issues:[{edge_id:'invalid-link',name:'三号楼门前连接',reason:'通道与楼体或人员净距范围相交，请调整地图后新建场次。'}],
    robot_support:{target:'示例楼栋东侧楼门广播点',can_apply:true,notice:'居民独立撤离；机器人到位后广播，不替代人工任务签核。',duration_seconds:24,battery_required:5,battery_available:82,route_points:[{x:50,y:70},{x:20,y:45}]},
    assignments:[{id:'resident-test',label:'测试居民',exit:'north',vulnerable:false,route_reachable:true,route_points:[{x:20,y:70},{x:20,y:45}]}],
    metrics:{north:1,south:0,unreachable:0,arrived:0,exposed:0,queue_seconds:8,score:60,score_delta:2}})
  await page.route('**/__layout_api__/**',async route=>{
    const request=route.request(), path=new URL(request.url()).pathname
    if(path.endsWith('/assistant/status'))return route.fulfill({json:{configured:false,model:null}})
    if(path.endsWith('/agent/goal-review'))return route.fulfill({json:{version:1,fingerprint:'a'.repeat(64),at_seconds:0,event_sequence:0,
      scope:{floors:[],forbidden_exits:[],priority_assist:true,robot_broadcast:true,completion:'实际到场与清点'},
      contract:{include_case_tasks:true,task_ids:['t1'],vehicle_suppression:false},
      summary:{total:1,priority:0,building_name:'示例楼栋',objective_label:'风险与效率均衡'},warnings:[],notice:'仅核对目标，尚未派遣。'}})
    if(path.endsWith('/actions')){
      const body=request.postDataJSON()
      if(body.action==='review'){
        run={...run,updated_at_us:Date.now()*1000,revision:run.revision+1,status:'needs_review',reason:'已暂停后续自动下令；原行动继续，可比较未到场部分。'}
        run.execution.coordination.next_action={kind:'replan',label:'重新比较未完成部分',reason:run.reason}
        return route.fulfill({json:run})
      }
      if(body.action==='replan'){
        run={...run,updated_at_us:Date.now()*1000,revision:run.revision+1,status:'awaiting_approval',reason:'未到场部分已重新预演，请确认新版本。',steps:[],
          recovery:{at_seconds:15,retained_arrived:0,remaining:1,active_escorts:1},
          candidates:[candidate('one'),candidate('two')].map(item=>({...item,robot_support:{...item.robot_support,reusing_task:true,duration_seconds:9,battery_required:3,notice:'沿用原移动任务，到位后广播，不重复派遣或扣减移动电量。'}}))}
        run.execution.coordination.next_action={kind:'review',label:'核对方案后确认执行',reason:'原行动继续，新方案尚未授权。'}
        return route.fulfill({json:run})
      }
      const selected=run.candidates[0]
      const decision=body.action==='approve'?{...selected,revision:run.revision,candidate_id:selected.id,approved_at:15}:run.decision
      run={...run,decision,updated_at_us:Date.now()*1000,status:body.action==='stop'?'stopped':'waiting',reason:'居民正在撤离，机器人广播等待到位。',approved_revision:run.revision,selected_candidate:'one',candidates:[],steps:[
        {id:'step',label:'居民分流 · 北门 · 1 人',resident_ids:['resident-test'],command_id:'agent-step',exit:'north',action:'evacuate',status:'executing',reason:'正沿连续通道撤离',progress:.3,
          execution:{total:1,arrived:0,blocked:0,queued:1,remaining_details:0,command_recorded:true,idle_seconds:4,stalled:false,
            attention:[{id:'resident-test',label:'测试居民',location:'三号楼二层东侧走廊 → 二层楼梯入口',behavior:'前方人员通过后继续前进',arrived:false,blocked:false,counted:false,queue_seconds:18,smoke_exposure:3,bottleneck:'二层楼梯',staff_name:'模拟值守员 1',responsible:'物业测试员',escort_state:'approaching'}],
            evidence:[{id:'receipt-1',sequence:12,at_seconds:15,message:'居民分流指令已受理，沿北侧通道撤离。'}]}},
        {id:'move',kind:'robot.command',label:'机器人前往示例楼栋东侧楼门广播点',resident_ids:[],command_id:'agent-move',depends_on:[],status:'executing',reason:'机器人正沿道路逐段前往目标。',progress:.4},
        {id:'broadcast',kind:'robot.command',label:'机器人到位广播',resident_ids:[],command_id:'agent-broadcast',depends_on:['move'],status:'waiting',reason:'等待本计划机器人真实到位，居民疏散同步进行。',progress:0}],
        execution:{at_seconds:15,event_sequence:12,staff:[],coordination:{status:'waiting',at_seconds:15,
          lanes:[{id:'perception',label:'现场感知',state:'observing',detail:'目标 1 人，事件 12'},
            {id:'planning',label:'疏散规划',state:'confirmed',detail:'已确认版本 1 的分流方案'},
            {id:'resources',label:'资源协同',state:'waiting',detail:'居民与机器人并行执行，广播等待真实到位'},
            {id:'supervision',label:'执行监督',state:'observing',detail:'持续核对位置与命令回执'}],issues:[],
          bottlenecks:[{edge_id:'stairs',name:'二层楼梯',waiting:1,resident_id:'resident-test',max_wait_seconds:18}],
          robot:{included:true,state:'moving',battery:77,reason:'前往楼门',steps_completed:0,steps_total:2},
          next_action:{kind:'observe',label:'观察执行回执',reason:'人员和机器人正在按已确认路线执行。'}}}}
      run.resources={version:1,resident_count:1,items:[{key:'staff:escort-1',name:'模拟值守员 1',kind:'staff',state:'owned',revision:run.revision},{key:'robot:R-01',name:'巡检广播机器人 R-01',kind:'robot',state:'owned',revision:run.revision}]}
      run.task_graph={version:1,nodes:run.steps.map(s=>({id:s.id,label:s.label,state:s.status,depends_on:s.depends_on??[],completion_rule:'领域执行回执'})),human_gate:{label:'集合到场核验',state:'waiting',reason:'等待目标居民实际到场'}}
      return route.fulfill({json:run})
    }
    if(request.method()==='POST'){
      run={id:'run',goal:request.postDataJSON().goal,status:'awaiting_approval',reason:'方案已计算，尚未执行。',revision:1,approved_revision:null,selected_candidate:null,planner:'local',planner_notice:'未调用大模型',at_seconds:0,
        planning:{objective_label:'重点保障与通知核查',mode:'deterministic',recommended_candidate_id:'one',simulation_reason:'两案预计到场人数相同，优先选择行程更短的通道。',event_sequence:12,checks:[],trace:[],citations:['K2'],notice:'浏览器协议夹具，不调用外部模型。',
          knowledge_searches:[{query:'听不清广播的三层住户怎样核实通知与接应安排',target:{kind:'household',id:'house-long',label:'三号楼二单元三层东侧住户 · 夜间需要直接联系与接应'},at_seconds:15,event_sequence:12,retrieval_id:'retrieval-house',retrieved_at:'2026-12-03T02:00:00Z',method:'hybrid',notice:'已按本社区和案例检索发布资料。',citation_ids:['K2']},
            {query:'断电岗位能否同时承担护送',target:{kind:'task',id:'task-power',label:'切断充电棚电源并报告实际动作'},at_seconds:15,event_sequence:12,retrieval_id:'retrieval-task',retrieved_at:'2026-12-03T02:00:00Z',method:'keyword',notice:'没有匹配的已发布依据。',citation_ids:[]}]},
        knowledge:{method:'hybrid',notice:'本版计划固定来源',retrieval_id:'retrieval-house',hits:[{id:'K2',document_id:'doc-contact',version_id:'version-contact',chunk_id:'chunk-contact',content_hash:'fixture-hash-0123456789',title:'本社区住户直接联系规程',content:'广播覆盖不等于收到回执。',anchor:'直接联系',version:1}]},
        scope:{resident_ids:['resident-test'],building_id:'home',building_name:'示例楼栋',priority_assist:true,robot_broadcast:true,completion:'到场后由参演者清点'},candidates:[candidate('one'),candidate('two')],steps:[],summary:{total:1,arrived:0,counted:0,assisted:0,exposed:0},history:[]}
      return route.fulfill({json:run})
    }
    planReads++
    return route.fulfill({json:{buildings:[{id:'home',name:'示例楼栋'}],runs:run?[run]:[],drill_status:'running',responsibilities}})
  })
  await page.goto((process.env.QA_BASE_URL||'http://127.0.0.1:5173')+'/tests/arena-recovery.html?rescue=1')
  await page.locator('canvas').first().waitFor({timeout:30000})
  for(const [width,height] of [[1440,900],[1366,650],[1024,800],[390,844]]){
    run=null
    await page.evaluate(()=>window.arenaQA.assistant(false))
    await page.evaluate(()=>window.arenaQA.agentStream(null))
    await page.setViewportSize({width,height})
    await page.evaluate(()=>window.arenaQA.assistant(true))
    const assistant=page.getByLabel('场景 AI 助手',{exact:true})
    await assistant.getByRole('button',{name:'目标计划',exact:true}).click()
    await assistant.getByRole('combobox').selectOption('home')
    await assistant.getByLabel('机器人到楼门广播',{exact:true}).check()
    await assistant.getByLabel('当前责任缺口',{exact:true}).scrollIntoViewIfNeeded()
    await page.screenshot({path:resolve(output,`responsibility-${width}.png`)})
    await assistant.getByRole('button',{name:'核对目标范围',exact:true}).click()
    const review=assistant.getByLabel('目标确认单',{exact:true})
    await review.waitFor()
    assert.ok(await review.evaluate(el=>el.scrollWidth<=el.clientWidth+1))
    await page.screenshot({path:resolve(output,`goal-review-${width}.png`)})
    await assistant.getByRole('button',{name:'确认目标并比较方案',exact:true}).click()
    const approve=assistant.getByRole('button',{name:'确认方案并执行',exact:true})
    await approve.waitFor()
    assert.equal(await assistant.evaluate(el=>el.scrollWidth>el.clientWidth+1),false)
    const evidence=assistant.getByLabel('知识与工具规划记录',{exact:true})
    await evidence.locator('.planning-evidence__searches').scrollIntoViewIfNeeded()
    assert.ok(await evidence.evaluate(el=>el.scrollWidth<=el.clientWidth+1))
    const noMatch=evidence.locator('.planning-evidence__searches li').filter({hasText:'断电岗位能否同时承担护送'})
    assert.ok(await noMatch.getByText('未找到可引用的资料。',{exact:true}).isVisible())
    assert.equal(await noMatch.getByRole('button',{name:/查看原文/}).count(),0)
    const comparison=assistant.getByLabel('候选方案量化比较',{exact:true})
    assert.ok(await comparison.getByText('推荐 · 路径优先分流',{exact:true}).isVisible())
    assert.ok(await comparison.getByText(run.planning.simulation_reason,{exact:true}).isVisible())
    assert.ok(await comparison.evaluate(el=>el.scrollWidth<=el.clientWidth+1))
    await evidence.locator('.planning-evidence__target').first().scrollIntoViewIfNeeded()
    await page.screenshot({path:resolve(output,`task-knowledge-${width}.png`)})
    for(const [name,expected] of [
      ['定位住户 · 三号楼二单元三层东侧住户 · 夜间需要直接联系与接应',{kind:'households',household_id:'house-long'}],
      ['打开任务 · 切断充电棚电源并报告实际动作',{kind:'missions',task_id:'task-power'}],
      ['查看原文 [K2]',{kind:'knowledge',document_id:'doc-contact',version_id:'version-contact',chunk_id:'chunk-contact'}],
    ]){
      const link=evidence.getByRole('button',{name,exact:true})
      assert.ok(await link.evaluate(el=>el.getBoundingClientRect().height>=44))
      await link.click()
      await page.waitForFunction(()=>!window.arenaQA.assistantState())
      const navigation=await page.evaluate(()=>window.arenaQA.lastNavigation())
      for(const [key,value] of Object.entries(expected))assert.equal(navigation[key],value)
      await page.evaluate(()=>window.arenaQA.assistant(true))
      await assistant.getByRole('button',{name:'目标计划',exact:true}).click()
      await approve.waitFor()
    }
    await assistant.getByRole('button',{name:'在三维现场预览路线'}).first().click()
    if(width<=760){
      assert.equal(await assistant.isVisible(),false,'Mobile preview returns to the scene')
      await page.evaluate(()=>window.arenaQA.assistant(true))
      await assistant.getByRole('button',{name:'目标计划',exact:true}).click()
      await approve.waitFor()
    }
    assert.equal(await page.evaluate(()=>window.arenaQA ? document.querySelectorAll('.scene-assistant').length:0),1)
    await approve.scrollIntoViewIfNeeded()
    const target=await approve.boundingBox(),close=await assistant.getByRole('button',{name:'关闭 AI 助手'}).boundingBox()
    assert.ok(target.y>=close.y+close.height,'Approval does not overlap the fixed header')
    await page.screenshot({path:resolve(output,`proposal-${width}.png`)})
    const check=assistant.locator('.agent-workspace__geometry summary').first()
    await check.click()
    const detail=assistant.locator('.agent-workspace__geometry').first()
    assert.ok(await detail.getByText('三号楼门前连接',{exact:true}).isVisible())
    assert.ok(await detail.evaluate(el=>el.scrollWidth<=el.clientWidth+1))
    await page.screenshot({path:resolve(output,`geometry-${width}.png`)})
    const rationale=assistant.getByLabel('出口分配依据',{exact:true})
    await rationale.locator('summary').click()
    await rationale.scrollIntoViewIfNeeded()
    assert.ok(await rationale.evaluate(el=>el.scrollWidth<=el.clientWidth+1))
    await page.screenshot({path:resolve(output,`allocation-${width}.png`)})
    await approve.scrollIntoViewIfNeeded()
    await approve.click()
    await assistant.getByText('正沿连续通道撤离',{exact:true}).waitFor()
    run={...run,updated_at_us:Date.now()*1000,planner_notice:'实时计划回执已同步'}
    await page.evaluate(value=>window.arenaQA.agentStream(value,'live'),{id:'layout-only',state_version:'agent:fixture',source_version:'12:15',drill_status:'running',buildings:[{id:'home',name:'示例楼栋'}],runs:[run]})
    await assistant.getByText('与三维现场实时联动',{exact:true}).waitFor()
    if(width===1440){const before=planReads;await page.waitForTimeout(3200);assert.equal(planReads,before,'Healthy plan stream stops periodic HTTP reads')}
    await assistant.getByLabel('智能体协同状态',{exact:true}).waitFor()
    assert.ok(await assistant.getByLabel('机器人实时执行',{exact:true}).count())
    await assistant.getByLabel('智能体协同状态',{exact:true}).scrollIntoViewIfNeeded()
    assert.ok(await assistant.getByLabel('智能体协同状态',{exact:true}).evaluate(el=>el.scrollWidth<=el.clientWidth+1))
    await page.screenshot({path:resolve(output,`coordination-${width}.png`)})
    await assistant.getByText('等待本计划机器人真实到位，居民疏散同步进行。',{exact:true}).waitFor()
    assert.equal(await assistant.getByRole('button',{name:'定位机器人',exact:true}).count(),2)
    const resident=assistant.getByRole('button',{name:'定位测试居民',exact:true})
    await resident.scrollIntoViewIfNeeded()
    assert.ok(await resident.isVisible())
    assert.ok(await assistant.locator('.agent-workspace__detail').evaluate(el=>el.scrollWidth<=el.clientWidth+1))
    await page.screenshot({path:resolve(output,`monitor-${width}.png`)})
    await resident.click()
    await page.waitForFunction(()=>window.arenaQA.assistantState()===false)
    assert.equal(await page.evaluate(()=>window.arenaQA.assistantState()),false,'Resident action returns to the actual 3D viewport')
    await page.locator('.twin-inspector').waitFor()
    await page.locator('.twin-inspector').getByText('居民测试员',{exact:true}).waitFor()
    assert.equal(await page.locator('.twin-object-nav').count(),0,'Object picker cannot overlap the resident inspector')
    await page.screenshot({path:resolve(output,`staff-route-${width}.png`)})
    await page.evaluate(()=>window.arenaQA.assistant(true))
    await assistant.getByRole('button',{name:'目标计划',exact:true}).click()
    await assistant.getByText('正沿连续通道撤离',{exact:true}).waitFor()
    await assistant.getByRole('button',{name:'调整剩余行动',exact:true}).click()
    await assistant.getByText('现场变化，待调整',{exact:true}).waitFor()
    await assistant.getByRole('button',{name:'按当前现场重新比较',exact:true}).click()
    await assistant.getByLabel('接续执行范围',{exact:true}).waitFor()
    await assistant.getByLabel('接续执行范围',{exact:true}).scrollIntoViewIfNeeded()
    assert.ok(await assistant.getByLabel('接续执行范围',{exact:true}).evaluate(el=>el.scrollWidth<=el.clientWidth+1))
    await page.screenshot({path:resolve(output,`recovery-${width}.png`)})
    await assistant.getByRole('button',{name:'确认方案并执行',exact:true}).click()
    await assistant.getByText('正沿连续通道撤离',{exact:true}).waitFor()
    run={...run,at_seconds:45,updated_at_us:Date.now()*1000,outcomes:[{
      revision:run.revision,status:'observed',due_seconds:45,title:'风险与容量分流',forecast_at:15,approved_at:18,population:1,
      predicted:{arrived:1,exposed:0,queue_seconds:10},
      result:{observed_at:45,matched:1,early_ended:false,approval_delay_seconds:3,comparable:true,
        actual:{arrived:0,exposed:1,queue_seconds:28},delta:{arrived:-1,exposed:1,queue_seconds:18},
        interventions:[{id:'changed-road',sequence:24,at_seconds:22,kind:'inject.channel_blocked',message:'三号楼北侧消防通道因停放车辆封锁，人员从原位置重新规划路线。'}],
        intervention_count:1,last_event_sequence:26,notice:'同一观察时刻、同一批居民的预测与实际差值；结合确认延迟和期间变化解读。'}
    }]}
    await page.evaluate(value=>window.arenaQA.agentStream(value,'live'),{id:'layout-only',state_version:'agent:outcome',source_version:'26:45',drill_status:'running',buildings:[{id:'home',name:'示例楼栋'}],runs:[run]})
    await assistant.getByRole('button',{name:'依据',exact:true}).click()
    const decision=assistant.getByLabel('已批准决策依据',{exact:true})
    await decision.waitFor()
    assert.ok(await decision.evaluate(el=>el.scrollWidth<=el.clientWidth+1))
    await page.screenshot({path:resolve(output,`decision-${width}.png`)})
    const outcome=assistant.getByLabel('预测与实际结果核对',{exact:true})
    await outcome.locator('summary').click()
    await outcome.scrollIntoViewIfNeeded()
    assert.ok(await outcome.evaluate(el=>el.scrollWidth<=el.clientWidth+1))
    assert.ok(await outcome.getByRole('cell',{name:'+18',exact:true}).isVisible())
    await page.screenshot({path:resolve(output,`outcome-${width}.png`)})
    await assistant.getByRole('button',{name:'执行',exact:true}).click()
    await assistant.getByRole('button',{name:'停止后续自动下令'}).scrollIntoViewIfNeeded()
    await page.screenshot({path:resolve(output,`execution-${width}.png`)})
    await assistant.getByRole('button',{name:'停止后续自动下令'}).click()
    await assistant.getByText('已停止自动下令',{exact:true}).waitFor()
    await assistant.getByRole('button',{name:'依据',exact:true}).click()
    await assistant.getByRole('button',{name:'回看 00:45 三维现场',exact:true}).click()
    assert.equal(await page.evaluate(()=>window.arenaQA.assistantState()),false,'Observation replay closes the assistant before navigation')
  }
  assert.deepEqual(errors,[])
  console.log(JSON.stringify({checks:['目标生成→路线预览→确认→人员定位→调整剩余行动→重新比较→确认接续→停止','对象检索记录→住户/任务定位回传→固定文档版本与片段导航→返回原计划','1440/1366短屏/1024/390 面板内部滚动，无横向溢出','确认按钮与固定标题不重叠'],errors,output},null,2))
}finally{await browser.close()}
