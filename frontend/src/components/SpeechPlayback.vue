<script setup lang="ts">
import { computed, onBeforeUnmount, watch } from 'vue'
import { createApiClient } from '../api/client'
import { playback } from '../audio/playback'
import AppIcon from './AppIcon.vue'

const props = defineProps<{text:string;active:boolean;drillId?:string;label?:string;apiBaseUrl:string;accessToken:string}>()
const owner = Symbol('speech-playback')
const api = createApiClient(props.apiBaseUrl, () => props.accessToken)
const playing = computed(() => playback.state.value.owner === owner)
const status = computed(() => {
  if (!playing.value) return playback.state.value.failedOwner === owner ? '朗读未完成，可继续查看文字。' : ''
  if (playback.state.value.source === 'qwen') return playback.state.value.buffering ? '千问正在生成后续语音…' : '千问本地语音'
  if (playback.state.value.source === 'device') return '千问语音暂不可用，已切换到设备朗读。'
  return '正在准备语音…'
})
function stop() { playback.stop(owner) }
function play() {
  if (playing.value) stop()
  else if (props.active) {
    playback.enable()
    playback.enqueue({ owner, text: props.text, api, priority: false, drillId: props.drillId })
  }
}
watch(() => [props.text, props.drillId], stop)
watch(() => props.active, active => { if (!active) stop() })
onBeforeUnmount(stop)
</script>

<template>
  <div class="speech-playback">
    <button type="button" :aria-pressed="playing" :disabled="!active||!text" @click="play"><AppIcon :name="playing?'stop':'volume'" :size="18"/>{{playing?'停止朗读':label||'朗读这条回答'}}</button>
    <small v-if="status" role="status">{{status}}</small>
    <span v-if="playing && playback.state.value.caption" class="speech-caption">{{playback.state.value.caption}}</span>
  </div>
</template>

<style scoped>
.speech-playback{display:flex;align-items:center;gap:8px 16px;flex-wrap:wrap;margin:12px 0}
.speech-playback button{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:8px 12px;border:1px solid #79a69d;border-radius:8px;background:#163f37;color:#e9f6f0;font:inherit;cursor:pointer}
.speech-caption{flex:1 1 100%;color:inherit;line-height:1.6;padding-left:10px;border-left:3px solid #69b4a0;overflow-wrap:anywhere}
.speech-playback small{font-size:14px;line-height:1.6;color:#bcd3ca}
.speech-playback button:focus-visible{outline:2px solid #a5e2cd;outline-offset:3px}
</style>
