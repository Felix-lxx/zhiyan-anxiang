<script setup lang="ts">
import type {Vehicle} from '../domain/drill'
defineProps<{vehicles?:Vehicle[];patrolIds?:string[];gates:Array<'gatenorth'|'gatesouth'>}>()
const emit=defineEmits<{pick:[value:string]}>()
function pick(event:Event){
  const element=event.currentTarget as HTMLSelectElement
  emit('pick',element.value)
  element.selectedIndex=0
}
</script>

<template>
  <select class="response-view-select" aria-label="现场近景" title="选择观察对象，拖动旋转，Home 返回全景" @change="pick">
    <option disabled selected value="">现场近景</option>
    <option value="overview">小区全景</option>
    <option v-for="id in patrolIds" :key="id" :value="'scan:'+id">巡检扫描 · {{id}}</option>
    <template v-for="vehicle in vehicles" :key="vehicle.id">
      <option :value="'vehicle:'+vehicle.id">{{vehicle.name}}</option>
      <option v-if="vehicle.kind==='ambulance'" :value="'rear:'+vehicle.id">救护车后舱</option>
    </template>
    <template v-if="gates.includes('gatenorth')">
      <option value="gate:gatenorth">北门全貌</option>
      <option value="booth:gatenorth">北门岗亭</option>
    </template>
    <template v-if="gates.includes('gatesouth')">
      <option value="gate:gatesouth">南门全貌</option>
      <option value="folded:gatesouth">南门伸缩门</option>
    </template>
  </select>
</template>

<style scoped>
.response-view-select{max-width:122px;min-height:35px;background:#132e29;color:#e0f3eb;border:1px solid #689286;border-radius:6px;padding:4px 9px;font:inherit;font-size:14px;cursor:pointer;color-scheme:dark}
.response-view-select:focus-visible{outline:2px solid #9beac6;outline-offset:2px}
</style>
