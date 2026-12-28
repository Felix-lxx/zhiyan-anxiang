import type { DrillEvent } from './drill'

// Keep the receipt sequence for replay branches. Only link evidence explicitly
// identified by a command, never infer a duplicate from the clock or actor.
export function eventJournal(events:DrillEvent[]) {
  const byId=new Map(events.map(event=>[event.id,event]))
  return events.map(event=>{
    if(event.event_type!=='command.accepted') return {...event,source:'现场记录'}
    const effect=event.payload?.event_ids?.map(id=>byId.get(id)).find(item=>
      item?.event_type!=='command.accepted' && item?.message===event.message)
    return {...event,source:'指令回执',message:effect
      ? '已受理，对应现场记录 #'+effect.sequence+'（同一次操作）'
      : '指令已受理 · '+event.message}
  })
}
