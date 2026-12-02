/** Incremental UTF-8 SSE reader. An EOF without a final receipt is a failure. */
export interface AssistantStreamEvent {event:string;data:Record<string,unknown>}
export async function readAssistantStream(response:Response,onEvent:(value:AssistantStreamEvent)=>void,signal:AbortSignal){
  if(!response.headers.get('content-type')?.includes('text/event-stream')||!response.body)throw new Error('助手没有返回有效的流式响应，请重试。')
  const reader=response.body.getReader(),decoder=new TextDecoder()
  const abort=()=>{void reader.cancel(signal.reason).catch(()=>{})}
  signal.addEventListener('abort',abort,{once:true})
  let buffer='',received=0,complete=false
  const dispatch=(frame:string)=>{
    const lines=frame.split('\n'),event=lines.find(line=>line.startsWith('event:'))?.slice(6).trim()||'message'
    const data=lines.filter(line=>line.startsWith('data:')).map(line=>line.slice(5).trimStart()).join('\n')
    if(!data)return
    const value=JSON.parse(data) as Record<string,unknown>
    if(event==='error')throw new Error(typeof value.message==='string'?value.message:'助手处理失败，请重试。')
    onEvent({event,data:value})
    if(event==='done')complete=true
  }
  try{
    while(!complete){
      signal.throwIfAborted()
      const {value,done}=await reader.read()
      signal.throwIfAborted()
      if(done){buffer=(buffer+decoder.decode()).replace(/\r\n/g,'\n');break}
      received+=value.byteLength
      if(received>1_000_000)throw new Error('助手响应超过容量，请缩短问题。')
      buffer=(buffer+decoder.decode(value,{stream:true})).replace(/\r\n/g,'\n')
      let boundary=buffer.indexOf('\n\n')
      while(boundary>=0&&!complete){dispatch(buffer.slice(0,boundary));buffer=buffer.slice(boundary+2);boundary=buffer.indexOf('\n\n')}
    }
    if(!complete&&buffer.trim())dispatch(buffer)
    if(!complete)throw new Error('连接在最终回答确认前中断，未完成内容没有保存。请重试或读取对话记录。')
  }finally{signal.removeEventListener('abort',abort);await reader.cancel().catch(()=>{});reader.releaseLock()}
}
