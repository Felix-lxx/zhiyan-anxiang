<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import type { ExerciseDesign } from './useMapExercise'
import type { SurveySite } from '../domain/patrol'
import { fireNames, placementName, steps, tools } from '../domain/map-workshop'
import { address, clock, type InspectionTask, type Placement } from '../domain/mapDirector'
const props=defineProps<{ design:ExerciseDesign; site:SurveySite; blocked:boolean }>()
const emit=defineEmits<{jump:[index:number]; taskDirty:[value:boolean]; run:[]; pickRoute:[]; gate:[id:string]}>()
const d=props.design
const item=computed(()=>d.current)
const object=computed(()=>props.site.objects.find(o=>o.id===item.value?.object_id))
const blankTask=():InspectionTask=>({title:'',object_id:null,deadline_seconds:180})
const form=ref(blankTask())
const editing=ref(-1)
const taskDirty=computed(()=>{
  if(editing.value===-1)return !!form.value.title.trim()
  const original=d.tasks[editing.value]
  return !!original && (form.value.title!==original.title || form.value.object_id!==original.object_id ||
    form.value.deadline_seconds!==original.deadline_seconds)
})
watch(taskDirty,value=>emit('taskDirty',value),{flush:'sync'})
function cancelTask(){
  editing.value=-1;form.value=blankTask()
  d.error=''
}
watch(()=>d.step,cancelTask)
watch(()=>d.layout,cancelTask)
function submitTask(){
  if(form.value.title.trim().length<2){d.error='请填写至少两个字的检查内容。';return false}
  const deadline=form.value.deadline_seconds
  if(!Number.isInteger(deadline)||deadline<5||deadline>3600){d.error='任务限时应为 5 至 3600 秒。';return false}
  if(editing.value<0){
    if(d.tasks.length>=20){d.error='巡检任务最多 20 项。';return false}
    d.addTask(form.value)
  }else d.tasks[editing.value]={...form.value,title:form.value.title.trim()}
  cancelTask()
  return true
}
defineExpose({submitTask})
function taskTarget(id:string|null){return id?props.site.objects.find(o=>o.id===id)?.name??'目标已删除':'全区'}
function removeTask(i:number){
  d.tasks.splice(i,1)
  if(editing.value===i){editing.value=-1;form.value=blankTask()}
  else if(editing.value>i)editing.value--
}
function location(p:Placement){
  if(p.edge_ids.some(id=>!props.site.edges.some(e=>e.id===id)))return '路段已删除'
  const home=props.site.objects.find(o=>o.id===p.object_id)
  if(home?.type==='building'&&!p.room_key&&p.fire_type==='kitchen')return home.name+' '+p.floor+' 层 · 厨房'
  return address(p,props.site)
}
const exitName=(id:string)=>props.site.nodes.find(n=>n.id===id)?.name??'出口已变更'
const checks=computed(()=>[
  d.buildings.length+' 栋住宅 · '+props.site.edges.length+' 段道路',
  d.layout.resident_count+' 位居民 · '+d.elders+' 位老人 · '+d.exits.length+' 个出口',
  d.placements.filter(p=>!p.at_s&&p.kind==='fire').length+' 处火点 · '+d.blocked.size+' 段封路',
  d.tasks.length+' 项巡检 · '+d.placements.filter(p=>p.at_s).length+' 个定时事件',
])
</script>

<template>
  <aside class="map-inspector workshop-inspector" aria-label="演练设置">
    <div class="map-inspector__heading">
      <h2>{{steps[d.step]}}</h2>
    </div>
    <p v-if="d.error" role="alert" class="message message--error">{{d.error}}</p>
    <p v-else-if="d.notice" role="status" class="message message--success">{{d.notice}}</p>
    <fieldset :disabled="d.pending" class="workshop-fields">
      <template v-if="d.step===1">
        <div class="workshop-pair">
          <label>普通居民<input type="number" min="0" :max="1000-d.elders" v-model.number="d.layout.resident_count"/></label>
          <label>值守人员<input type="number" min="1" max="8" v-model.number="d.layout.duty_staff_count"/></label>
        </div>
        <label class="workshop-check"><input type="checkbox" v-model="d.layout.auto_evacuate"/>报警后自动疏散</label>
        <div class="workshop-section">
          <h3>疏散出口</h3>
          <div class="workshop-chips">
            <button v-for="n in site.nodes.filter(n=>n.is_exit)" :key="n.id" @click="emit('gate',n.id)" :title="'取消出口 '+n.name">{{n.name}} <AppIcon name="close" :size="13"/></button>
          </div>
          <p v-if="!d.exits.length" class="form-hint">选择「疏散出口」，点一条路或一个路口。</p>
          <p v-else-if="site.nodes.filter(n=>n.is_exit).length>2" class="form-hint">当前用最北和最南的出口对应两个集合区。</p>
          <label>路线范围<select v-model="d.routeHome"><option :value="null">全区默认</option><option v-for="b in d.buildings" :key="b.id" :value="b.id">{{b.name}}</option></select></label>
          <div v-if="d.tool==='escape'" class="workshop-routing">
            <span>{{d.via.length?'已选 '+d.via.length+' 个路口，点出口完成':'依次点途经路口，最后点出口。'}}</span>
            <button v-if="d.via.length" type="button" @click="d.via.pop()">退一步</button>
            <button type="button" @click="d.reset()">取消</button>
          </div>
          <template v-else>
            <div v-if="d.preferred" class="workshop-routing">
              <span>{{d.preferred.via_node_ids.length}} 个途经点 → {{exitName(d.preferred.exit_node_id)}}</span>
              <button @click="d.layout.escape_routes=d.routes.filter(r=>r.building_id!==d.routeHome)">恢复自动</button>
            </div>
            <button type="button" class="secondary-button" :disabled="!d.exits.length" @click="emit('pickRoute')">{{d.preferred?'重画路线':'指定疏散路线'}}</button>
          </template>
          <p v-if="blocked||(d.activePath.length>1&&!d.path.length)" class="form-hint">原路受阻，演练时将尝试绕行。</p>
        </div>
      </template>
      <template v-if="d.step===2">
        <div class="workshop-pair">
          <label>开始时间<input type="time" v-model="d.layout.start_time" /></label>
          <label>风向<select v-model="d.layout.wind_direction"><option v-for="wind in [...new Set([d.layout.wind_direction,'微风','东风','西风','南风','北风','东南风','西北风'])]" :key="wind">{{wind}}</option></select></label>
        </div>
        <label>消火栓状态<select v-model="d.layout.hydrant_status"><option value="available">可用</option><option value="faulty">故障</option></select></label>
      </template>
      <template v-if="d.step===3">
        <h3>巡检任务 · {{d.tasks.length}}</h3>
        <div class="workshop-rows">
          <div v-for="(task,i) in d.tasks" :key="i">
            <button type="button" :aria-pressed="i===editing" @click="editing=i;form={...task}">
              <strong>{{task.title}}</strong><small>{{taskTarget(task.object_id)}} · {{task.deadline_seconds}} 秒</small>
            </button>
            <button type="button" :aria-label="'删除任务 '+task.title" @click="removeTask(i)"><AppIcon name="bin" :size="16"/></button>
          </div>
        </div>
        <form class="workshop-form" @submit.prevent="submitTask">
          <label>检查内容<input v-model.trim="form.title" required minlength="2" maxlength="80" placeholder="例如，检查楼道堆物"/></label>
          <div class="workshop-pair">
            <label>检查位置<select v-model="form.object_id"><option :value="null">全区</option><option v-for="o in site.objects" :key="o.id" :value="o.id">{{o.name}}</option></select></label>
            <label>限时（秒）<input type="number" min="5" max="3600" required v-model.number="form.deadline_seconds"/></label>
          </div>
          <div class="workshop-actions">
            <button type="submit" class="secondary-button" :disabled="editing<0&&d.tasks.length>=20">{{editing<0?'添加巡检任务':'保存任务修改'}}</button>
            <button v-if="editing>=0||taskDirty" type="button" class="text-action" @click="cancelTask">取消</button>
          </div>
        </form>
      </template>
      <template v-if="d.step!==4">
        <section class="workshop-section">
          <h3>{{d.step===1?'老人位置':d.step===2?'初始险情':'定时突发事件'}} · {{d.available.length}}</h3>
          <p v-if="!d.available.length" class="form-hint">{{d.step===1?'将老人拖到楼栋或室外。':d.step===2?'拖到楼内可选电路或厨房起火。':'将事件拖到地图，再设置触发时间。'}}</p>
          <div v-if="item" class="workshop-form workshop-selected">
            <div class="workshop-row-title"><strong>{{placementName(item)}}</strong><button type="button" aria-label="关闭标记设置" @click="d.reset()"><AppIcon name="close" :size="17"/></button></div>
            <span>{{location(item)}}</span>
            <label v-if="item.kind==='fire'">起火类型
              <select v-model="item.fire_type" @change="item.room_key=null">
                <option v-if="!object" value="debris">{{fireNames.debris}}</option>
                <option v-if="object?.type==='building'" value="kitchen">{{fireNames.kitchen}}</option>
                <option v-if="object?.type==='charging_shed'" value="charging">{{fireNames.charging}}</option>
                <option value="electrical">{{fireNames.electrical}}</option><option value="other">{{fireNames.other}}</option>
              </select>
            </label>
            <div class="workshop-pair">
              <label v-if="object?.type==='building'&&['elder','fire'].includes(item.kind)">所在楼层<input type="number" min="1" :max="object.floors??1" v-model.number="item.floor"/></label>
              <label v-if="item.kind==='fire'">初始强度<input type="number" min="5" max="100" v-model.number="item.intensity"/></label>
              <label v-if="item.kind==='elder'">老人数量<input type="number" min="1" max="20" v-model.number="item.count"/></label>
              <label v-if="item.kind==='elder'">年龄<input type="number" min="60" max="120" v-model.number="item.age"/></label>
              <label v-if="d.step===3">触发时间（秒）<input type="number" min="1" max="3600" :value="item.at_s" @change="item.at_s=Math.max(1,Math.min(3600,Math.round(Number(($event.target as HTMLInputElement).value)||1)))"/></label>
              <label v-if="['explosion','collapse','stampede'].includes(item.kind)">影响半径（米）<input type="number" min="1" max="35" step=".5" v-model.number="item.radius_m"/></label>
            </div>
            <label v-if="item.kind==='elder'" class="workshop-check"><input type="checkbox" v-model="item.needs_escort"/>需要专人接应</label>
            <button type="button" class="text-action workshop-danger" @click="d.erase(d.selected)">{{item.kind==='block'?'取消封路':'移除此标记'}}</button>
          </div>
          <div class="workshop-rows">
            <div v-for="{item:p,index} in d.available" :key="index">
              <button type="button" :aria-pressed="index===d.selected" @click="d.choose(index)">
                <strong><AppIcon :name="p.kind==='reopen'?'route':tools[p.kind][1]" :size="16"/> {{p.at_s?clock(p.at_s)+' · ':''}}{{placementName(p)}}</strong><small>{{location(p)}}</small>
              </button>
              <button type="button" :aria-label="'移除 '+placementName(p)" @click="d.erase(index)"><AppIcon name="bin" :size="16"/></button>
            </div>
          </div>
        </section>
      </template>
      <template v-else>
        <label>场景名称<input v-model.trim="d.name" minlength="2" maxlength="120" :disabled="!!d.scene"/></label>
        <div class="workshop-rows workshop-review">
          <div v-for="(detail,i) in checks" :key="i">
            <button @click="emit('jump',i)"><strong>{{i+1}} · {{steps[i]}}</strong><small>{{detail}}</small></button>
            <button :aria-label="'修改'+steps[i]" @click="emit('jump',i)"><AppIcon :name="d.invalid.some(r=>r.step===i)?'alert':'chevron'"/></button>
          </div>
        </div>
        <button v-for="(item,i) in d.invalid" :key="i" type="button" class="workshop-fix" @click="emit('jump',item.step)">{{item.message}} <AppIcon name="arrowRight" :size="16"/></button>
        <button type="button" class="secondary-button" :disabled="!!d.invalid.length" @click="d.persist('check')">保存并校验</button>
        <button type="button" class="primary-button" :disabled="!!d.invalid.length" @click="d.published?emit('run'):d.persist('publish')">{{d.published?'开始演练':'校验并发布'}}</button>
      </template>
    </fieldset>
  </aside>
</template>
