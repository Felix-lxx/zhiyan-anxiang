import { test } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import ts from 'typescript'

const source = fs.readFileSync(new URL('../src/api/client.ts', import.meta.url), 'utf8')
const compiled = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } }).outputText
const { createApiClient, ApiError, setTokenRefreshHandler, setUnauthorizedHandler } = await import('data:text/javascript;base64,' + Buffer.from(compiled).toString('base64'))
const streamSource=fs.readFileSync(new URL('../src/api/assistant-stream.ts',import.meta.url),'utf8')
const streamCode=ts.transpileModule(streamSource,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.ESNext}}).outputText
const {readAssistantStream}=await import('data:text/javascript;base64,'+Buffer.from(streamCode).toString('base64'))
const outboxSource=fs.readFileSync(new URL('../src/domain/participant-outbox.ts',import.meta.url),'utf8')
const outboxCode=ts.transpileModule(outboxSource,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.ESNext}}).outputText
const {createParticipantOutbox}=await import('data:text/javascript;base64,'+Buffer.from(outboxCode).toString('base64'))

test('mobile receipts persist without credentials and remain scoped to drill and member',()=>{
  const values=new Map(),store={getItem:key=>values.get(key)??null,setItem:(key,value)=>values.set(key,value),removeItem:key=>values.delete(key)}
  const queue=createParticipantOutbox(store,'drill:member')
  queue.put({id:'request-001',kind:'feedback',createdAt:Date.now(),body:{action:'report',message:'楼梯受阻需支援',participant_token:'private-token',code:'invite-secret'}})
  assert.equal(queue.list().length,1)
  assert.ok(!JSON.stringify([...values]).includes('private-token'))
  assert.ok(!JSON.stringify([...values]).includes('invite-secret'))
  assert.equal(createParticipantOutbox(store,'other:member').list().length,0)
  assert.equal(createParticipantOutbox(store,'drill:member').list()[0].id,'request-001')
  queue.remove('request-001');assert.equal(queue.list().length,0)
})

test('mobile retry storage rejects corruption and expires old records',()=>{
  let value='invalid-json'
  const store={getItem:()=>value,setItem:(_key,next)=>value=next,removeItem:()=>value='[]'}
  const queue=createParticipantOutbox(store,'drill:member')
  assert.deepEqual(queue.list(),[])
  queue.put({id:'expired',kind:'feedback',createdAt:Date.now()-86400001,body:{action:'report'}})
  assert.deepEqual(queue.list(),[])
  value=JSON.stringify([{id:'unsafe',kind:'feedback',createdAt:Date.now(),body:{participant_token:'unsafe'}}])
  assert.deepEqual(queue.list(),[])
})

test('authenticated stream shares the protected transport and keeps tokens out of URLs',async t=>{
  t.mock.method(globalThis,'fetch',async(url,options)=>{
    assert.equal(url,'https://example.test/api/v1/assistant/stream')
    assert.equal(options.headers.get('Authorization'),'Bearer operator')
    assert.equal(options.headers.get('Accept'),'text/event-stream')
    assert.equal(options.credentials,'include')
    return new Response('event: done\ndata: {}\n\n',{headers:{'Content-Type':'text/event-stream'}})
  })
  const response=await createApiClient('https://example.test/api/v1',()=> 'operator').postStream('/assistant/stream',{message:'现场'})
  assert.equal(response.status,200)
})

test('stream reader handles fragmented UTF-8 and CRLF and requires a final receipt',async()=>{
  const raw=new TextEncoder().encode('event: delta\r\ndata: {"text":"现场"}\r\n\r\nevent: done\r\ndata: {"answer":"完成"}\r\n\r\n')
  const body=new ReadableStream({start(controller){for(const byte of raw)controller.enqueue(new Uint8Array([byte]));controller.close()}})
  const events=[]
  await readAssistantStream(new Response(body,{headers:{'Content-Type':'text/event-stream'}}),value=>events.push(value),new AbortController().signal)
  assert.deepEqual(events.map(value=>value.event),['delta','done'])
  assert.equal(events[0].data.text,'现场')
  await assert.rejects(readAssistantStream(new Response('event: delta\ndata: {"text":"未完成"}\n\n',{headers:{'Content-Type':'text/event-stream'}}),()=>{},new AbortController().signal),/最终回答确认前中断/)
})

test('partial answer reaches the UI before the stream has a final receipt',async()=>{
  let source,notify
  const first=new Promise(resolve=>{notify=resolve})
  const body=new ReadableStream({start(controller){source=controller}})
  const events=[]
  let finished=false
  const read=readAssistantStream(new Response(body,{headers:{'Content-Type':'text/event-stream'}}),value=>{events.push(value);notify()},new AbortController().signal).then(()=>{finished=true})
  source.enqueue(new TextEncoder().encode('event: delta\ndata: {"text":"第一段"}\n\n'))
  await first
  assert.equal(events[0].data.text,'第一段');assert.equal(finished,false)
  source.enqueue(new TextEncoder().encode('event: delta\ndata: {"text":"第二段"}\n\nevent: done\ndata: {"answer":"第一段第二段"}\n\n'))
  await read
  assert.equal(finished,true);assert.deepEqual(events.map(v=>v.event),['delta','delta','done'])
})

test('cancelling an idle stream releases its reader without accepting partial text',async()=>{
  let cancelled=false
  const body=new ReadableStream({start(controller){controller.enqueue(new TextEncoder().encode('event: delta\ndata: {"text":"草稿"}\n\n'))},cancel(){cancelled=true}})
  const controller=new AbortController()
  const pending=readAssistantStream(new Response(body,{headers:{'Content-Type':'text/event-stream'}}),()=>controller.abort(),controller.signal)
  await assert.rejects(pending,{name:'AbortError'})
  assert.equal(cancelled,true)
})

test('JSON mutation uses current token and preserves payload', async t => {
  let token='first'
  t.mock.method(globalThis,'fetch',async(url,options)=>{
    assert.equal(url,'https://example.test/api/v1/scenes')
    assert.equal(options.headers.get('Authorization'),'Bearer second')
    assert.equal(options.headers.get('Content-Type'),'application/json')
    assert.deepEqual(JSON.parse(options.body),{resident_count:27})
    return new Response('{"id":"saved"}',{status:201})
  })
  const api=createApiClient('https://example.test/api/v1/',()=>token)
  token='second'
  assert.deepEqual(await api.post('/scenes',{resident_count:27}),{id:'saved'})
})

test('expired operator session notifies once; public invite 401 does not log out operator',async t=>{
  let count=0;setUnauthorizedHandler(()=>count++)
  t.mock.method(globalThis,'fetch',async(_url,options)=>new Response('{"detail":"凭证无效"}',{status:401}))
  const api=createApiClient('https://example.test/api/v1',()=> 'operator')
  await assert.rejects(api.get('/auth/me'), error=>error instanceof ApiError && error.status===401)
  assert.equal(count,1)
  await assert.rejects(api.get('/participant/drills/1?code=invalid'))
  assert.equal(count,1)
})

test('public request never sends operator credentials',async t=>{
  t.mock.method(globalThis,'fetch',async(_url,options)=>{
    assert.equal(options.headers.has('Authorization'),false)
    return new Response('{}')
  })
  await createApiClient('https://example.test/api/v1',()=> 'private').post('/participant/drills/1/join?code=invite',{role:'居民代表'})
})

test('validation detail, 204 and cancelled request have distinct outcomes',async t=>{
  const api=createApiClient('https://example.test/api/v1')
  t.mock.method(globalThis,'fetch',async()=>new Response('{"detail":[{"msg":"人数超出范围"}]}',{status:422}))
  await assert.rejects(api.post('/preview',{}),{message:'人数超出范围'})
  globalThis.fetch=async()=>new Response(JSON.stringify({detail:{code:'DRAFT_INVALID',message:'任务草案未通过批准前复核',errors:[]}}),{status:409})
  await assert.rejects(api.post('/plans',{}),error=>error.message==='任务草案未通过批准前复核'&&error.payload.detail.code==='DRAFT_INVALID')
  globalThis.fetch=async()=>new Response(null,{status:204})
  assert.equal(await api.delete('/objects/1'),null)
  const controller=new AbortController();controller.abort()
  globalThis.fetch=async(_url,options)=>{options.signal.throwIfAborted()}
  await assert.rejects(api.get('/preview',{signal:controller.signal}),{name:'AbortError'})
})

test('expired access token refreshes once and retries with the new token',async t=>{
  let calls=0, token='expired'
  setTokenRefreshHandler(async()=>{token='renewed';return token})
  t.mock.method(globalThis,'fetch',async(_url,options)=>{
    calls++
    assert.equal(options.credentials,'include')
    if(calls===1){assert.equal(options.headers.get('Authorization'),'Bearer expired');return new Response('{"detail":"expired"}',{status:401})}
    assert.equal(options.headers.get('Authorization'),'Bearer renewed')
    return new Response('{"ok":true}')
  })
  const api=createApiClient('https://example.test/api/v1',()=>token)
  assert.deepEqual(await api.get('/auth/me'),{ok:true})
  assert.equal(calls,2)
  setTokenRefreshHandler(async()=>null)
})
