import { computed, reactive, ref, type Ref } from 'vue'
import { ApiError, type ApiClient } from '../api/client'
import type { RoadEdge, RoadNode, ReachabilityResult } from '../domain/map'
import { copyGraph, distance, moveJunction, placeJunction, projectPoint, sketchRoad, type RoadGraph, type RoadVersion, type Point } from '../domain/road-sketch'

export function useRoadTools(api:ApiClient, url:(path?:string)=>string, nodes:Ref<RoadNode[]>,
  edges:Ref<RoadEdge[]>, busy:Ref<boolean>, reachability:Ref<ReachabilityResult|null>,
  error:Ref<string>, notice:Ref<string>, remember:(before:RoadGraph,after:RoadGraph)=>void, clear:()=>void) {
  const revision=ref(''),width=ref(4),tail=ref<string|null>(null), conflict=ref(false)
  const graph=computed(()=>({nodes:nodes.value,edges:edges.value}))
  function apply(value:RoadVersion){
    nodes.value=value.nodes;edges.value=value.edges;revision.value=value.revision
    if(!nodes.value.some(n=>n.id===tail.value))tail.value=null
    conflict.value=false
  }
  function sync(value:RoadVersion,refresh=true){
    if(refresh&&revision.value&&value.revision!==revision.value)clear()
    if(refresh)tail.value=null
    apply(value)
  }
  async function commit(next:RoadGraph,message:string,track=true){
    if(busy.value)return false
    if(conflict.value||!revision.value){error.value='路网已变化，请重新检查后再编辑。';return false}
    const before=copyGraph(graph.value)
    busy.value=true;error.value='';notice.value=''
    try{
      const saved=await api.post<RoadVersion>(url('/edit'),{revision:revision.value,...copyGraph(next)})
      apply(saved)
      if(track)remember(before,saved)
      notice.value=message
      try{reachability.value=await api.get<ReachabilityResult>(url('/reachability'))}
      catch{reachability.value=null;notice.value+=' 请重新检查出口连通性。'}
      return true
    }catch(cause){
      if(cause instanceof ApiError&&cause.status===409)conflict.value=true
      error.value=cause instanceof Error?cause.message:'道路保存失败。'
      return false
    }finally{busy.value=false}
  }
  function style() {
    if(!Number.isFinite(width.value)||width.value<.5||width.value>30)throw new Error('道路宽度应在 0.5 至 30 米之间。')
    return {name:'社区道路 '+(edges.value.length+1),width_meters:width.value,status:'open' as const}
  }
  async function draw(points:Point[],custom?:Pick<RoadEdge,'name'|'width_meters'|'status'>){
    try{
      const {graph:next,last,added}=sketchRoad(graph.value,points,custom??style())
      if(await commit(next,'已连接 '+added+' 段道路。'))return last.id
    }catch(cause){error.value=(cause as Error).message}
  }
  async function junction(point:Point,gate=false){
    const start=nodes.value.find(n=>n.id===tail.value)
    if(start&&!gate&&distance(start,point)>1.8){
      const last=await draw([start,point])
      if(last)tail.value=last
      return last
    }
    const next=copyGraph(graph.value),n=placeJunction(next,point)
    if(gate){
      if(!next.edges.some(e=>[e.start_node_id,e.end_node_id].includes(n.id))){
        error.value='出口需要接通道路，请点已有路口或路段。';return
      }
      if(n.is_exit){error.value='这里已经是出口。';return}
      n.is_exit=true
      if(n.name.startsWith('路口 '))n.name='疏散出口 '+(nodes.value.filter(node=>node.is_exit).length+1)
    }
    if(!gate&&next.nodes.length===nodes.value.length&&next.edges.length===edges.value.length){
      tail.value=n.id;notice.value='已选好起点。';return n.id
    }
    if(await commit(next,gate?'已设置疏散出口。':'已放置路口，继续放置会自动连路。')){
      if(!gate)tail.value=n.id
      return n.id
    }
  }
  async function insert(e:RoadEdge,p?:Point){
    const a=nodes.value.find(n=>n.id===e.start_node_id)!, b=nodes.value.find(n=>n.id===e.end_node_id)!
    const next=copyGraph(graph.value), foot=p?projectPoint(p,a,b):{x:(a.x+b.x)/2,y:(a.y+b.y)/2}
    if(Math.min(distance(foot,a),distance(foot,b))<.5){error.value='请在距两端稍远的位置插入路口。';return}
    const n=placeJunction(next,foot,.001)
    if(await commit(next,'已插入路口，可以拖动调整弯道。'))return n.id
  }
  async function move(id:string,origin:Point){
    const n=nodes.value.find(item=>item.id===id)
    if(!n)return
    const target={x:n.x,y:n.y}
    Object.assign(n,origin)
    if(distance(origin,target)<.00001)return
    try{
      const adjusted=moveJunction(graph.value,id,target)
      return await commit(adjusted,'路口已移动，相邻道路已同步。')
    }catch(cause){error.value=(cause as Error).message;return false}
  }
  return reactive({width,tail,conflict,sync,commit,draw,junction,insert,move})
}
