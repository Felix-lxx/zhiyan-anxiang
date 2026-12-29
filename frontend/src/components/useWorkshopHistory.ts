import { computed, reactive, ref, shallowRef, watch, type Ref } from 'vue'
import type { ApiClient } from '../api/client'
import type { MapObject } from '../domain/map'
import { copyGraph, type RoadGraph } from '../domain/road-sketch'
import type { ExerciseDesign } from './useMapExercise'

type Draft = ExerciseDesign['layout']
type DraftPair = { before: Draft; after: Draft }
type ObjectChange = {
  type: 'object'; before: MapObject | null; after: MapObject | null; token?: string
}
type Edit = {
  step: number; label: string; draft?: DraftPair
} & (ObjectChange | { type: 'road'; before: RoadGraph; after: RoadGraph } | { type: 'scene'; draft: DraftPair })

const copy = <T>(value: T): T => JSON.parse(JSON.stringify(value))
const limit = 50

// Each user action has one slot, even when removing a road also removes a closure.
// Only advance the cursor after the server has accepted the inverse action.
export function useWorkshopHistory(api: ApiClient, url: (id?: string) => string, objects: Ref<MapObject[]>, design: ExerciseDesign) {
  const past = shallowRef<Edit[]>([]), future = shallowRef<Edit[]>([])
  const previous = computed(() => past.value[past.value.length - 1])
  const next = computed(() => future.value[future.value.length - 1])
  const applying = ref(false)
  function record(entry: Edit) {
    if(entry.type!=='scene')design.mapChanged()
    past.value = [...past.value.slice(1 - limit), entry]
    future.value = []
  }
  function fromPreview(prior:string){
    record({type:'scene', step:design.step, label:'三维布置',
      draft:{before:JSON.parse(prior),after:copy(design.layout)}})
  }
  function reset() { past.value = []; future.value = [] }

  // Vue batches mutations (for example removing an array element). Replacing the
  // whole draft loads a saved version or an undo snapshot, so it is not an edit.
  watch(() => [design.layout, JSON.stringify(design.layout), design.step] as const, ([value,after],[prior,before,step]) => {
    if (value !== prior || applying.value || before === after) return
    record({type:'scene', step, label:['场景','人员与疏散','险情','任务与突发','布置'][step],
      draft:{ before:JSON.parse(before), after:JSON.parse(after) }})
  })
  function changeDraft(mutator: (draft: Draft) => void):DraftPair|undefined {
    const before=copy(design.layout), after=copy(before)
    mutator(after)
    if(JSON.stringify(before)===JSON.stringify(after))return
    design.layout=copy(after)
    design.reset()
    return {before,after}
  }
  function road(before:RoadGraph, after:RoadGraph) {
    const ids=new Set(after.nodes.map(n=>n.id)),gates=new Set(after.nodes.filter(n=>n.is_exit).map(n=>n.id))
    const edges=new Set(after.edges.map(e=>e.id))
    const draft=changeDraft(d=>{
      const lostGates=new Set(before.nodes.filter(n=>n.is_exit&&!gates.has(n.id)).map(n=>n.id))
      const removed=new Set(before.nodes.filter(n=>!ids.has(n.id)).map(n=>n.id))
      const removedEdges=new Set(before.edges.filter(e=>!edges.has(e.id)).map(e=>e.id))
      d.escape_routes=d.escape_routes.filter(r=>!lostGates.has(r.exit_node_id)&&!r.via_node_ids.some(id=>removed.has(id)))
      d.placements=d.placements.filter(p=>{
        if(!p.edge_ids.length)return true
        p.edge_ids=p.edge_ids.filter(id=>!removedEdges.has(id))
        return !!p.edge_ids.length
      })
    })
    record({type:'road',step:design.step,label:design.step===1?'出口':'路网修改',before,after:copyGraph(after),draft})
  }
  function object(before:MapObject|null,after:MapObject|null,token?:string){
    const item=after??before!
    const draft=after?undefined:changeDraft(d=>{
      d.placements=d.placements.filter(p=>p.object_id!==item.id)
      d.inspection_tasks=d.inspection_tasks.filter(t=>t.object_id!==item.id)
      d.escape_routes=d.escape_routes.filter(r=>r.building_id!==item.id)
    })
    record({type:'object',step:design.step,label:(!before?'放置':!after?'删除':'修改')+item.name,
      before:copy(before),after:copy(after),token,draft})
  }
  function path(item:MapObject,undo=false) {
    const params=new URLSearchParams()
    if(item.updated_at)params.set('expected_updated_at',item.updated_at)
    if(undo)params.set('undo','true')
    const base=url(item.id)
    return base+(params.toString()?(base.includes('?')?'&':'?')+params:'')
  }
  async function remove(item:MapObject) {
    const result=await api.delete<{restore_token:string}>(path(item,true))
    objects.value=objects.value.filter(o=>o.id!==item.id)
    return result.restore_token
  }
  async function applyObject(edit:ObjectChange,back:boolean) {
    const target=back?edit.before:edit.after, source=back?edit.after:edit.before
    const current=objects.value.find(o=>o.id===source?.id)
    if(source&&!current)throw new Error('地图对象已变化，请重新加载。')
    if(!target){
      edit.token=await remove(current!)
      return
    }
    const {object_type,name,geometry,properties}=target
    const saved=current
      ?await api.patch<MapObject>(path(current),{object_type,name,geometry,properties})
      :await api.post<MapObject>(url('restore'),{restore_token:edit.token})
    objects.value=current?objects.value.map(o=>o.id===saved.id?saved:o):[...objects.value,saved]
    return saved
  }
  async function apply(back:boolean, saveRoad:(graph:RoadGraph)=>Promise<boolean>){
    const from=back?past:future,to=back?future:past
    const edit=from.value[from.value.length-1]
    if(!edit||applying.value)return
    applying.value=true
    try{
      if(edit.type==='road'&&!await saveRoad(back?edit.before:edit.after))return
      const saved=edit.type==='object'?await applyObject(edit,back):undefined
      if(edit.type!=='scene')design.mapChanged()
      if(edit.draft)design.layout=copy(back?edit.draft.before:edit.draft.after)
      from.value=from.value.slice(0,-1)
      to.value=[...to.value,edit]
      return {edit,saved}
    }finally{applying.value=false}
  }
  return reactive({previous,next,applying,reset,fromPreview,road,object,path,remove,apply})
}
