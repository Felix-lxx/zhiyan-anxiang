import { computed, reactive, ref, watch, type ComputedRef } from 'vue'
import type { ApiClient } from '../api/client'
import type { Community, Scene, SceneTemplate } from '../domain/models'
import type { SurveySite } from '../domain/patrol'
import type { RoadGraph, Point } from '../domain/road-sketch'
import { distance, projectPoint } from '../domain/road-sketch'
import { atObject, canStand, makePlacement, newLayout, type EscapeRoute, type InspectionTask, type Layout, type Placement } from '../domain/mapDirector'
import { placementName, roadExits, routeLine, type Tool } from '../domain/map-workshop'
import type { ConfigurationValidation } from '../domain/validation'

type DesignLayout = Layout & { escape_routes:EscapeRoute[]; inspection_tasks:InspectionTask[] }
const clone=<T>(value:T):T=>JSON.parse(JSON.stringify(value))
function layoutFrom(scene?:Scene|null):DesignLayout {
  const params=scene?.versions[scene.versions.length-1]?.parameters
  return {...newLayout(), ...clone(params??{}), escape_routes:clone(params?.escape_routes??[]),
    inspection_tasks:clone(params?.inspection_tasks??[])} as DesignLayout
}
export function useMapExercise(
  api:ApiClient, community:Community, initial:Scene|null|undefined,
  site:ComputedRef<SurveySite>, graph:ComputedRef<RoadGraph>,
  saved:(scene:Scene)=>void,privateSlot=false,
) {
  const scene=ref<Scene|null>(initial??null)
  const step=ref(0), selected=ref(-1), tool=ref<Tool|null>(null)
  const layout=ref<DesignLayout>(layoutFrom(initial))
  const name=ref(initial?.name??'自定义演练 · '+new Date().toLocaleDateString('zh-CN'))
  const baseline=ref(JSON.stringify([name.value,layout.value]))
  const dirty=computed(()=>baseline.value!==JSON.stringify([name.value,layout.value]))
  const placements=computed(()=>layout.value.placements)
  const current=computed(()=>placements.value[selected.value])
  const buildings=computed(()=>site.value.objects.filter(o=>o.type==='building'))
  const exits=computed(()=>roadExits(graph.value))
  const elders=computed(()=>placements.value.reduce((n,p)=>n+(p.kind==='elder'?p.count:0),0))
  const blocked=computed(()=>new Set(placements.value.filter(p=>p.kind==='block').flatMap(p=>p.edge_ids)))
  const pending=ref(false),error=ref(''),notice=ref('')
  const checked=ref<ConfigurationValidation|null>(null)
  const routeHome=ref<string|null>(layout.value.escape_routes[0]?.building_id??null), via=ref<string[]>([])
  const routes=computed(()=>layout.value.escape_routes)
  const preferred=computed(()=>routes.value.find(r=>r.building_id===routeHome.value))
  const activePath=computed(()=>tool.value==='escape'?via.value:preferred.value?[...preferred.value.via_node_ids,preferred.value.exit_node_id]:[])
  const path=computed(()=>routeLine(graph.value,activePath.value,blocked.value))
  const available=computed(()=>placements.value.map((item,index)=>({item,index})).filter(({item:p})=>
    step.value===1?p.kind==='elder':step.value===2?p.kind!=='elder'&&!p.at_s:step.value===3?p.at_s>0:true))
  const tasks=computed(()=>layout.value.inspection_tasks)
  const published=computed(()=>scene.value?.status==='published'&&!dirty.value)
  const invalid=computed(()=>{
    const out:{step:number;message:string}[]=[]
    const add=(step:number,message:string)=>out.push({step,message})
    if(!buildings.value.length)add(0,'请先放置住宅楼')
    if(!graph.value.edges.length)add(0,'请至少连接一条道路')
    if(!exits.value.length)add(1,'请在道路上设置疏散出口')
    const population=layout.value.resident_count
    if(!Number.isInteger(population)||population<0||population+elders.value>1000)add(1,'普通居民和老人合计最多 1000 人')
    if(!Number.isInteger(layout.value.duty_staff_count)||layout.value.duty_staff_count<1||layout.value.duty_staff_count>8)add(1,'值守人员应为 1 至 8 人')
    for(const r of routes.value) {
      const ids=[...r.via_node_ids,r.exit_node_id]
      const label=r.building_id?buildings.value.find(b=>b.id===r.building_id)?.name:'全区'
      if(!label||!exits.value.some(e=>e.id===r.exit_node_id)||ids.some(id=>!graph.value.nodes.some(n=>n.id===id)))add(1,(label??'原楼栋')+'的路线需要重选')
      else if(ids.length>1&&!routeLine(graph.value,ids,new Set()).length)add(1,label+'的途经点没有连通')
    }
    for(const p of placements.value){
      const s=p.kind==='elder'?1:p.at_s?3:2
      const object=p.object_id&&site.value.objects.find(o=>o.id===p.object_id)
      if(p.object_id&&!object)add(s,placementName(p)+'的落点已删除，请重新放置')
      if(object&&object.type==='building'&&p.floor>(object.floors??1))add(s,object.name+'没有该楼层')
      if(p.edge_ids.some(id=>!graph.value.edges.some(e=>e.id===id)))add(s,'封路位置已变化，请重新选择')
    }
    for(const task of tasks.value)if(task.object_id&&!site.value.objects.some(o=>o.id===task.object_id))add(3,'任务目标已移除，请重新选择')
    return out
  })
  function reset(){
    selected.value=-1; via.value=[]; tool.value=null; error.value='';notice.value=''
  }
  function choose(index:number){
    selected.value=index; tool.value=null;error.value='';notice.value=''
  }
  function erase(index:number) {
    placements.value.splice(index,1)
    reset()
  }
  function position(p:Placement, point:Point, moving=false):Placement {
    const obj=atObject(point,site.value.objects.filter(o=>['building','charging_shed','micro_fire_station'].includes(o.type)))
    if(p.kind==='collapse'&&obj?.type!=='building')throw new Error('请把坍塌事件放在住宅楼上。')
    if((p.kind==='stampede'||p.kind==='tree_fire')&&obj?.type==='building')throw new Error('请放在楼外空地。')
    const target=p.kind==='elder'&&obj?.type!=='building'||p.kind==='stampede'||p.kind==='tree_fire'?undefined:obj
    if(p.kind==='elder'&&!target&&!canStand(point.x,point.y,site.value.objects))throw new Error('请把老人放在楼内或稍远的空地。')
    const result={...p,x:target?.x??point.x,y:target?.y??point.y,object_id:target?.id??null}
    if(!moving||p.object_id!==result.object_id){
      result.floor=1;result.room_key=null
      if(p.kind==='fire')result.fire_type=target?.type==='building'?'electrical':target?.type==='charging_shed'?'charging':'debris'
    }
    return result
  }
  function place(kind:Tool,point:Point,edgeId?:string){
    error.value='';notice.value=''
    if(kind==='escape'||kind==='gate'||kind==='junction'||kind==='brush'||kind==='connect')return
    if(!['fire','elder','block','explosion','tree_fire','stampede','collapse','burnout'].includes(kind))return
    if(kind==='block'){
      const nodes=new Map(graph.value.nodes.map(n=>[n.id,n]))
      const nearest=graph.value.edges.map(e=>({e,d:distance(point,projectPoint(point,nodes.get(e.start_node_id)!,nodes.get(e.end_node_id)!))}))
        .filter(({e,d})=>edgeId?edgeId===e.id:d<=Math.max(2,e.width_meters/2+.8)).sort((a,b)=>a.d-b.d)[0]?.e
      if(!nearest){error.value='请点选要封闭的道路。';return}
      const i=placements.value.findIndex(p=>p.kind==='block'&&p.edge_ids.includes(nearest.id))
      if(i>=0){
        const item=placements.value[i]
        item.edge_ids=item.edge_ids.filter(id=>id!==nearest.id)
        if(!item.edge_ids.length)placements.value.splice(i,1)
        selected.value=-1;notice.value=nearest.name+'已恢复';return
      }
      if(nearest.status==='blocked'){error.value='该路段在底图中已封闭。';return}
      if(placements.value.length>=100){error.value='最多布置 100 个标记。';return}
      const a=nodes.get(nearest.start_node_id)!,b=nodes.get(nearest.end_node_id)!
      placements.value.push({...makePlacement('block'),edge_ids:[nearest.id],x:(a.x+b.x)/2,y:(a.y+b.y)/2})
    }else{
      if(placements.value.length>=100){error.value='最多布置 100 个标记。';return}
      const item=makePlacement(kind as Placement['kind'])
      if(step.value===3)item.at_s=60
      if(item.kind==='burnout')item.break_type='power'
      try{placements.value.push(position(item,point))}
      catch(cause){error.value=(cause as Error).message;return}
    }
    choose(placements.value.length-1)
  }
  function move(index:number,point:Point){
    const item=placements.value[index]
    if(!item||item.edge_ids.length)return
    try{placements.value[index]=position(item,point,true);choose(index)}
    catch(cause){error.value=(cause as Error).message}
  }
  function routePoint(id:string){
    error.value='';notice.value=''
    if(exits.value.some(e=>e.id===id)){
      const ids=[...via.value,id]
      if(ids.length>1&&!routeLine(graph.value,ids,blocked.value).length){error.value='这些路口之间不通，请换一条路线。';return}
      const r:EscapeRoute={building_id:routeHome.value,exit_node_id:id,via_node_ids:[...via.value]}
      layout.value.escape_routes=[...routes.value.filter(item=>item.building_id!==routeHome.value),r]
      via.value=[];tool.value=null;notice.value='已设定疏散路线。'
    }else if(via.value[via.value.length - 1]===id)via.value.pop()
    else if(via.value.includes(id))error.value='这个路口已经选过。'
    else if(via.value.length>=32)error.value='最多设置 32 个途经路口。'
    else if(via.value.length&&!routeLine(graph.value,[via.value[via.value.length - 1]!,id],blocked.value).length)error.value='与上个路口不通，请重选。'
    else via.value.push(id)
  }
  function addTask(task:InspectionTask){
    if(!task.title.trim()||tasks.value.length>=20)return
    tasks.value.push({...task,title:task.title.trim()});notice.value='';error.value=''
  }
  function mapChanged(){
    checked.value=null
    if(privateSlot&&scene.value){
      scene.value={...scene.value,status:'draft',updated_at:new Date().toISOString()}
      saved(scene.value)
    }
  }
  function restore(value:Scene){
    scene.value=value;layout.value=layoutFrom(value);name.value=value.name
    if(!preferred.value&&routes.value.length)routeHome.value=routes.value[0].building_id
    baseline.value=JSON.stringify([name.value,layout.value])
  }
  async function persist(action:'draft'|'check'|'publish'='draft'){
    if(pending.value)return
    error.value='';notice.value=''
    if(invalid.value.length&&(!privateSlot||action!=='draft')){error.value=invalid.value[0].message;return}
    if(!scene.value&&name.value.trim().length<2){error.value='请填写至少两个字的场景名称。';return}
    pending.value=true
    try{
      let value=scene.value
      if(!value){
        const templates=await api.get<SceneTemplate[]>('/scene-templates')
        const template=templates.find(t=>t.code==='outdoor_patrol'&&t.capabilities.can_create)
        if(!template)throw new Error('当前未启用自定义巡检模板。')
        value=await api.post<Scene>('/communities/'+community.id+'/scenes',{
          template_id:template.id,community_version_id:community.versions[community.versions.length - 1]?.id,name:name.value.trim(),layout:layout.value,
        })
      }else if(dirty.value){
        value=await api.patch<Scene>('/scenes/'+value.id+'/parameters',layout.value)
      }
      restore(value);saved(value)
      if(action==='draft'){notice.value='场景已保存。';return value}
      checked.value=await api.post<ConfigurationValidation>('/scenes/'+value.id+'/validate')
      if(!checked.value.passed){error.value=checked.value.issues.join(' ');return}
      if(action==='publish'&&value.status!=='published'){
        await api.post('/scenes/'+value.id+'/publish',{})
        value={...value,status:'published'}
        scene.value=value;saved(value)
      }
      notice.value=action==='publish'?'发布成功，可以开始演练。':'校验通过。'
      return value
    }catch(cause){error.value=cause instanceof Error?cause.message:'保存失败，当前布置已保留。'}
    finally{pending.value=false}
  }
  watch([layout,name],()=>{checked.value=null;error.value='';notice.value=''}, {deep:true,flush:'sync'})
  watch(routeHome,()=>{via.value=[]})
  return reactive({step,scene,name,dirty,layout,placements,available,buildings,elders,exits,selected,current,tool,blocked,
    routes,via,path,activePath,preferred,routeHome,tasks,pending,notice,error,invalid,published,checked,
    reset,place,choose,erase,move,routePoint,addTask,persist,restore,mapChanged})
}
export type ExerciseDesign = ReturnType<typeof useMapExercise>
