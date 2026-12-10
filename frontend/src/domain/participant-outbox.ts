export interface ReceiptDraft {
  id:string; kind:'task'|'feedback'; taskId?:string; body:Record<string,unknown>; createdAt:number
}
type LocalStore=Pick<Storage,'getItem'|'setItem'|'removeItem'>
// No invitation codes, URLs or credentials belong in a retry payload.
export function createParticipantOutbox(storage:LocalStore,scope:string) {
  const key='zhiyan_receipts_v1:'+scope
  function list():ReceiptDraft[] {
    try {
      const saved:unknown=JSON.parse(storage.getItem(key)??'[]')
      return Array.isArray(saved)?saved.filter((item):item is ReceiptDraft=>Boolean(
        item&&typeof item.id==='string'&&['task','feedback'].includes(item.kind)&&
        typeof item.createdAt==='number'&&Date.now()-item.createdAt<86400000&&
        item.body&&typeof item.body==='object'&&!Array.isArray(item.body)&&
        !('participant_token' in item.body)&&!('code' in item.body)&&!('access_token' in item.body)
      )).slice(0,20):[]
    }catch{return []}
  }
  function save(items:ReceiptDraft[]) { if(items.length)storage.setItem(key,JSON.stringify(items));else storage.removeItem(key) }
  return {
    list,
    put(item:ReceiptDraft) {
      const {participant_token:_token,code:_code,access_token:_access,...body}=item.body
      const items=list().filter(entry=>entry.id!==item.id)
      if(items.length>=20)throw new Error('待重试回执已达20条，请先核对和处理已有记录。')
      save([...items,{...item,body}])
    },
    remove(id:string){save(list().filter(item=>item.id!==id))},
  }
}
