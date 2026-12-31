<script setup lang="ts">
import type { ExerciseTask, TaskActionKind } from '../domain/task'
import { computed, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import { elapsedClock } from '../domain/displayTime'
import type { TrainingAction } from '../domain/training'
import { navigation } from '../domain/trainingStatus'
import TaskGuidance from './TaskGuidance.vue'
import '../exercise.css'

interface TaskAssignee { id: string; name: string; online: boolean }
const props = defineProps<{ task: ExerciseTask; running: boolean; busy: boolean; readonly?: boolean; director?: boolean; assignees?: TaskAssignee[]; apiBaseUrl?:string;accessToken?:string;drillId?:string;elapsedSeconds?:number;guidanceOpen?:boolean;draftScope?:string; draft?:string; indoor?:boolean; canBroadcast?:boolean }>()
const emit = defineEmits<{ action: [action: TaskActionKind, evidence: string]; assign: [participantId: string]; locate: []; dispatch: []; resolve:[action:TrainingAction]; draft:[text:string]; broadcast:[] }>()
const evidence = ref('')
watch([()=>props.task.id,()=>props.draftScope],()=>{
  try{evidence.value=props.draftScope?localStorage.getItem(`zhiyan_task_draft:${props.draftScope}:${props.task.id}`)??'':props.draft??''}catch{evidence.value=''}
},{immediate:true})
watch([() => props.task.action_reported_at, () => props.task.status], ([report,status],[previous,oldStatus]) => {
  if ((report!=null && previous==null) || (oldStatus!==status && ['completed','pending'].includes(status))) evidence.value=''
})
watch(evidence,value=>{if(props.director)emit('draft',value);try{if(props.draftScope)localStorage.setItem(`zhiyan_task_draft:${props.draftScope}:${props.task.id}`,value)}catch{/* Submission retains the visible text if local storage is unavailable. */}})
const label = computed(() => props.task.status==='verifying'&&props.task.action_report_required?(props.task.action_reported_at!=null?'待提交核验':'现场操作与报告'):({ waiting: props.task.trigger==='hazard_check'?'等待巡检发现隐患':'等待火情确认', pending: '待接收', executing: '前往目标', verifying: '处置与核验', completed: '已完成' }[props.task.status] ?? '历史任务'))
const urgency = computed(() => props.task.status === 'completed' ? 'done' : props.task.overdue ? 'overdue' : (props.task.remaining_seconds ?? Number.POSITIVE_INFINITY) <= 10 ? 'critical' : (props.task.remaining_seconds ?? Number.POSITIVE_INFINITY) <= 30 ? 'warning' : 'normal')
const visibleBlockers=computed(()=>(props.task.blockers??[]).filter(reason=>!(props.task.operation?.phase==='working'&&/^处置还需 \d+ 秒$/.test(reason))))
</script>

<template>
  <article class="task-workflow" :data-completed="task.status === 'completed'" :data-urgency="urgency">
    <p v-if="task.verification_ready && running && !readonly" class="task-workflow__verification" role="status"><AppIcon name="shieldCheck" :size="18"/>可提交核验证据</p>
    <header><span>{{ task.responsible_role ?? '历史处置任务' }}</span><strong :class="{ 'task-workflow__deadline': running && ['critical','warning'].includes(urgency) }" :data-overdue="task.overdue || task.completed_on_time===false">{{ task.status === 'completed' ? (task.completed_on_time===false?'超时核验':'已核验') : task.overdue ? '已超时 · 可补救' : `${task.status==='waiting'?'限时':'剩余'} ${task.remaining_seconds ?? task.deadline_seconds} 秒` }}</strong></header>
    <h3>{{ task.title }}</h3><p>{{ task.target }}</p>
    <div class="task-workflow__state"><AppIcon :name="task.status === 'completed' ? 'tasks' : 'target'" /><span>{{ label }}<template v-if="task.assignee"> · {{ task.assignee }}</template></span></div>
    <p v-if="task.trigger==='hazard_check' && task.status==='pending' && director && running && !readonly" class="patrol-task-tip">单人练习可由总控代办</p>
    <ol v-if="task.kind" class="task-workflow__steps" aria-label="任务处置步骤"><li :data-done="!['waiting','pending'].includes(task.status)">接收</li><li :data-done="['verifying','completed'].includes(task.status)">到位</li><li v-if="task.action_report_required" :data-done="task.action_reported_at!=null">动作报告</li><li :data-done="task.status === 'completed'">核验</li></ol>
    <p v-if="task.staff_id">{{task.staff_name??'夜班值守岗位'}} · {{task.action_reported_at!=null||task.status==='completed'?'岗位已释放':task.action_report_required?'报告动作后释放岗位':'核验或撤回后释放岗位'}}</p>
    <p v-if="task.evidence" class="task-workflow__evidence">结果证据：{{ task.evidence }}</p>
    <div v-if="task.operation?.phase==='working' && task.status==='verifying'" class="task-workflow__operation" role="timer">
      <strong>处置还需 {{task.operation.remaining_seconds}} 秒</strong>
      <progress :value="task.operation.elapsed_seconds" :max="Math.max(1,task.operation.duration_seconds)" aria-label="到位后的处置计时" />
    </div>
    <div v-if="task.action_reported_at!=null" class="task-workflow__receipt">
      <AppIcon name="clock" :size="17"/>
      <time :datetime="'PT'+Math.floor(task.action_reported_at)+'S'">报告时刻 {{elapsedClock(task.action_reported_at)}}</time>
      <span>{{task.action_report_evidence}}</span>
    </div>
    <p v-if="task.completed_on_time===false" class="task-workflow__hint">已留证，按时分不补计</p>
    <p v-if="!running && task.status !== 'completed'">{{ readonly ? '只读' : '演练运行中可提交' }}</p>
    <template v-if="!readonly && running && task.kind && task.status !== 'completed'">
      <div v-if="director && ['waiting','pending'].includes(task.status) && !task.assignment_locked" class="task-workflow__assignment">
        <label :for="`assignee-${task.id}`">指定在线执行人
          <select :id="`assignee-${task.id}`" :value="task.assignee_id ?? ''" :disabled="busy || !(assignees?.length || task.assignee_id)" @change="($event.target as HTMLSelectElement).value && emit('assign', ($event.target as HTMLSelectElement).value)">
            <option value="">{{ assignees?.length ? '请选择在线成员' : '该角色暂无在线成员' }}</option>
            <option v-if="task.assignee_id && !assignees?.some(item => item.id === task.assignee_id)" :value="task.assignee_id">{{ task.assignee }} · 当前离线</option>
            <option v-for="member in assignees" :key="member.id" :value="member.id">{{ member.name }} · 在线</option>
          </select>
        </label>
        <p v-if="task.assignee_id">已指派给 {{task.assignee}}，接收前可改派</p>
      </div>
      <label v-if="task.status === 'verifying'" :for="`evidence-${task.id}`">{{task.action_report_required?(task.action_reported_at==null?'动作报告（至少6字）':'核验证据（至少6字）'):'处置结果（至少 6 字）'}}<textarea :id="`evidence-${task.id}`" v-model="evidence" maxlength="500" placeholder="说明已完成的操作及核验结果" /></label>
      <ul v-if="task.status === 'verifying' && visibleBlockers.length" class="task-workflow__blockers"><li v-for="reason in visibleBlockers" :key="reason">{{ reason }}</li></ul>
      <ul v-if="task.status === 'pending' && task.acceptance_blockers?.length" class="task-workflow__blockers" role="status"><li v-for="reason in task.acceptance_blockers" :key="reason">{{reason}}</li></ul>
      <small v-if="task.status==='verifying' && evidence.trim().length>0 && evidence.trim().length<6" class="task-workflow__minimum">还差 {{6-evidence.trim().length}} 字</small>
      <div class="task-workflow__actions">
        <button v-if="task.status === 'pending' && (!director || !task.assignee_id)" type="button" :disabled="busy || task.can_accept === false" @click="emit('action', 'accept', '')">{{ director ? '总控代办此任务' : '接收任务' }}</button>
        <button v-if="['executing','verifying'].includes(task.status) && task.action_reported_at==null" type="button" :disabled="busy" @click="emit('action','release','撤回当前接收并释放值守岗位')">撤回接收</button>
        <button v-if="task.status === 'executing'" type="button" :disabled="busy" @click="emit('action', 'arrive', '')">回执已到达目标</button>
        <button v-if="task.status==='verifying' && task.action_report_required && task.action_reported_at==null" type="button" :disabled="busy || !task.can_report || evidence.trim().length<6" @click="emit('action','report',evidence)">报告动作完成</button>
        <button v-if="task.status === 'verifying' && (!task.action_report_required || task.action_reported_at!=null)" type="button" :disabled="busy || !task.can_submit || evidence.trim().length < 6" @click="emit('action', 'submit', evidence)">提交核验证据</button>
        <button v-if="director && task.target_position" type="button" @click="emit('locate')">定位目标</button>
        <button v-if="director && task.kind==='broadcast' && task.action_completed_at==null && !canBroadcast" type="button" :disabled="busy" @click="emit('dispatch')">派机器人到入口</button>
        <button v-if="director && task.kind==='broadcast' && task.action_completed_at==null && canBroadcast" type="button" :disabled="busy" @click="emit('broadcast')">在当前位置广播</button>
        <button v-if="director && task.kind==='escort'" type="button" @click="emit('resolve',navigation('rollcall','接应与清点'))">接应与清点</button>
        <button v-if="director && task.kind==='escort'" type="button" @click="emit('resolve',navigation('plan','分流与护送'))">分流与护送</button>
        <button v-if="director && indoor && task.kind==='containment'" type="button" @click="emit('resolve',navigation('indoor','房门与占用'))">房门与占用</button>
        <button v-if="director && task.kind==='broadcast' && task.action_completed_at==null" type="button" @click="emit('resolve',navigation('robot','机器人行程'))">机器人行程</button>
      </div>
    </template>
    <TaskGuidance v-if="director&&apiBaseUrl&&accessToken&&drillId" :api-base-url="apiBaseUrl" :access-token="accessToken" :drill-id="drillId" :task="task" :elapsed-seconds="elapsedSeconds??0" :historical="readonly" :auto-open="guidanceOpen" @locate="emit('locate')"/>
  </article>
</template>
<style scoped>
.task-workflow__minimum{display:block;color:var(--text-secondary);font-size:14px;line-height:1.55;margin-block:8px}
.task-workflow h3 { font-size:18px; line-height:1.5; }
.task-workflow__receipt {
  display:grid; grid-template-columns:17px minmax(0,1fr); gap:4px 8px; align-items:center;
  padding:10px 12px; margin-block:12px; background:color-mix(in srgb,currentColor 6%,transparent);
  border-radius:8px; font-size:14px; line-height:1.65; overflow-wrap:anywhere;
}
.task-workflow__receipt time { font-weight:600; font-variant-numeric:tabular-nums; color:var(--field-accent,#185749); }
.task-workflow .task-workflow__receipt span { grid-column:2; color:var(--field-text,var(--text-primary)); }
.task-workflow>header>span { font-size:14px; }
.task-workflow__operation { display:grid; gap:8px; margin-block:16px; min-width:0; }
.task-workflow__operation strong { font-size:16px; overflow-wrap:anywhere; }
.task-workflow__operation progress { width:100%; height:8px; accent-color:var(--action-primary); }
.task-workflow .task-workflow__verification{display:flex;align-items:center;gap:8px}
.task-workflow header .task-workflow__deadline{display:inline;color:#ffca91;border:0;padding:0;background:transparent;margin:0}
</style>
