import { shallowRef } from 'vue'
import type { ApiClient } from '../api/client'

type Job = { owner: symbol; text: string; api: ApiClient; priority: boolean }
const state = shallowRef<{owner?:symbol; source?:'qwen'|'device'; failedOwner?:symbol}>({})
const recorders = new Set<symbol>()
let active: Job | undefined, pending: Job[] = []
let request: AbortController | undefined
let release: (() => void) | undefined
let audioContext: AudioContext | undefined

function enable() {
  try {
    audioContext ??= new AudioContext()
    if (audioContext.state === 'suspended') void audioContext.resume().catch(() => {})
  } catch { /* Keep device speech available on browsers without Web Audio. */ }
}

function interrupt() {
  request?.abort()
  request = undefined
  release?.()
  release = undefined
  active = undefined
  state.value = {}
}

async function audio(blob: Blob, signal: AbortSignal) {
  const context = audioContext
  if (!context || context.state !== 'running') throw new Error('本机音频尚未启用。')
  const buffer = await context.decodeAudioData(await blob.arrayBuffer())
  if (signal.aborted) return
  await new Promise<void>(resolve => {
    const player = context.createBufferSource()
    player.buffer = buffer
    player.connect(context.destination)
    release = () => { player.stop(); resolve() }
    player.onended = () => { player.disconnect(); resolve() }
    player.start()
  })
}

function deviceVoice(text: string) {
  return new Promise<void>((resolve, reject) => {
    if (!('speechSynthesis' in window)) { reject(new Error('当前设备无法朗读。')); return }
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.lang = 'zh-CN'
    release = () => { window.speechSynthesis.cancel(); resolve() }
    utterance.onend = () => resolve()
    utterance.onerror = () => reject(new Error('设备朗读未完成。'))
    window.speechSynthesis.speak(utterance)
  })
}

async function next() {
  if (active || recorders.size || !pending.length) return
  const job = pending.shift()!
  const controller = new AbortController()
  const signal = controller.signal
  active = job
  request = controller
  state.value = { owner: job.owner }
  try {
    for (const sentence of job.text.match(/[^。！？；\n]{1,90}[。！？；\n]?/g) ?? []) {
      if (signal.aborted) return
      try {
        const blob = await job.api.speechAudio(sentence, AbortSignal.any([signal, AbortSignal.timeout(115000)]))
        if (signal.aborted) return
        state.value = { owner: job.owner, source: 'qwen' }
        await audio(blob, signal)
      } catch {
        if (signal.aborted) return
        state.value = { owner: job.owner, source: 'device' }
        await deviceVoice(sentence)
      }
    }
    if (!signal.aborted) state.value = { source: state.value.source }
  } catch {
    if (!signal.aborted) state.value = { failedOwner: job.owner }
  } finally {
    if (request === controller) {
      active = undefined
      release = undefined
      request = undefined
      void next()
    }
  }
}

export const playback = {
  state, enable,
  enqueue(job: Job) {
    const text = job.text.replace(/\[[SK]\d+\]/g, '').trim().slice(0, 2500)
    if (!text) return
    if (job.priority && active && !active.priority) interrupt()
    const item = { ...job, text }
    if (job.priority) {
      const index = pending.findIndex(entry => !entry.priority)
      pending.splice(index < 0 ? pending.length : index, 0, item)
    } else pending.push(item)
    void next()
  },
  stop(owner: symbol) {
    pending = pending.filter(job => job.owner !== owner)
    if (active?.owner === owner) interrupt()
    void next()
  },
  clear() { pending = []; interrupt() },
  record(owner: symbol, running: boolean) {
    if (running) {
      recorders.add(owner)
      if (active) { pending.unshift(active); interrupt() }
    } else {
      recorders.delete(owner)
      void next()
    }
  },
}
