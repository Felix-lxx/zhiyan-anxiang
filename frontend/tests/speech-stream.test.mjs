import { test } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import ts from 'typescript'

async function loadModule(name, replacements = {}) {
  const path = new URL('../src/audio/' + name + '.ts', import.meta.url)
  let source = fs.readFileSync(path, 'utf8')
  for (const [start, end] of Object.entries(replacements)) source = source.replaceAll(start,end)
  const code = ts.transpileModule(source, { compilerOptions: { target:ts.ScriptTarget.ES2022, module:ts.ModuleKind.ESNext } }).outputText
  return import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'))
}

function response(data) {
  const bytes = new TextEncoder().encode(data.map(f => JSON.stringify(f)+'\n').join(''))
  return new Response(new ReadableStream({start(c){
    for (let i=0;i<bytes.length;i+=7) c.enqueue(bytes.slice(i,i+7))
    c.close()
  }}),{headers:{'content-type':'application/x-ndjson'}})
}
const packet = {pcm:Buffer.from([0,128,0,0,255,127]).toString('base64'),rate:24000}

test('split PCM packets preserve sample sign, frame order and completion count', async () => {
  const {receivePcm} = await loadModule('speechStream')
  const got = []
  await receivePcm(response([packet,packet,{done:true,samples:6}]), (samples,rate)=>got.push([rate,...samples]))
  assert.deepEqual(got, [[24000,-1,0,32767/32768],[24000,-1,0,32767/32768]])
  for(const cases of [[packet],[packet,{done:true,samples:7}],[{...packet,rate:-1}], [{...packet,pcm:'eA=='}],
                       [packet,{...packet,rate:32000}], [{error:'offline'}], [{done:true,samples:0}]]) {
    await assert.rejects(receivePcm(response(cases),()=>{}))
  }
})

test('replayed, expired, ended and resolved incident cues never enter the speech queue', async ()=>{
  const {eligibleAlert} = await loadModule('speechStream')
  const event={event_type:'hazard.detected',elapsed_seconds:13,sequence:4,payload:{hazard_id:'hazard-2'}}
  const state={status:'running',elapsed_seconds:14,events:[event]}
  assert.equal(eligibleAlert(event,state,false), true)
  assert.equal(eligibleAlert(event,state,true),false)
  assert.equal(eligibleAlert(event,{...state,elapsed_seconds:100},false),false)
  assert.equal(eligibleAlert(event,{...state,status:'ended'},false),false)
  const verified={...event,event_type:'hazard.resolved',sequence:6}
  assert.equal(eligibleAlert(event,{...state,events:[verified,event]},false),false)
  assert.equal(eligibleAlert(event,{...state,events:[{...verified,payload:{hazard_id:'hazard-1'}},event]},false),true)
})
