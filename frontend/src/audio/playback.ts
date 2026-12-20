import { shallowRef } from 'vue'
import type { ApiClient } from '../api/client'
import { receivePcm } from './speechStream'

type Job = {
  owner: symbol; text: string; api: ApiClient; priority: boolean
  drillId?: string; sequence?: number; valid?: () => boolean; deadline?: number
}
const state = shallowRef<{
  owner?: symbol; source?: 'qwen' | 'device'; failedOwner?: symbol; caption?: string; buffering?: boolean
}>({})
const recorders = new Set<symbol>()
let active: Job | undefined, pending: Job[] = []
let request: AbortController | undefined
let release: (() => void) | undefined
let audioContext: AudioContext | undefined

function enable() {
  try {
    if (!audioContext || audioContext.state === 'closed') audioContext = new AudioContext()
    if (audioContext.state === 'suspended') void audioContext.resume().catch(() => {})
  } catch { /* Devices without Web Audio may still have system speech. */ }
}

function interrupt() {
  request?.abort()
  request = undefined
  release?.()
  release = undefined
  active = undefined
  state.value = {}
}

function stale(job: Job) {
  return (job.deadline != null && performance.now() > job.deadline) || job.valid?.() === false
}

function deviceVoice(text: string, signal: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    if (!('speechSynthesis' in window)) { reject(new Error('当前设备无法朗读。')); return }
    if (signal.aborted) { resolve(); return }
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.lang = 'zh-CN'
    release = () => { window.speechSynthesis.cancel(); resolve() }
    utterance.onend = () => resolve()
    utterance.onerror = () => reject(new Error('设备朗读未完成。'))
    window.speechSynthesis.speak(utterance)
  })
}

async function sentence(job: Job, text: string, signal: AbortSignal) {
  const context = audioContext
  const nodes = new Set<AudioBufferSourceNode>()
  let started = false, finished = false, cursor = 0
  let drained!: () => void
  const tail = new Promise<void>(resolve => { drained = resolve })
  const stop = () => {
    for (const node of nodes) {
      node.onended = null
      node.stop()
      node.disconnect()
    }
    nodes.clear()
    drained()
  }
  release = stop
  try {
    if (!context) throw new Error('本机音频尚未启用。')
    if (context.state === 'suspended') await context.resume()
    if (context.state !== 'running') throw new Error('本机音频尚未启用。')
    const timeout = job.priority ? 3500 : 115000
    const response = await job.api.speechStream(text, AbortSignal.any([signal, AbortSignal.timeout(timeout)]), job.drillId, job.sequence)
    await receivePcm(response, (samples, rate) => {
      if (signal.aborted || (!started && stale(job))) throw new Error('播报已取消。')
      const buffer = context.createBuffer(1, samples.length, rate)
      buffer.getChannelData(0).set(samples)
      const node = context.createBufferSource()
      node.buffer = buffer
      node.connect(context.destination)
      nodes.add(node)
      node.onended = () => {
        node.disconnect()
        nodes.delete(node)
        if (!nodes.size) {
          if (finished) drained()
          else if (!signal.aborted) state.value = {owner: job.owner, source: 'qwen', buffering: true, caption: text}
        }
      }
      cursor = Math.max(cursor, context.currentTime + .025)
      node.start(cursor)
      cursor += buffer.duration
      started = true
      state.value = {owner: job.owner, source: 'qwen', caption: text}
    })
    finished = true
    if (nodes.size) await tail
  } catch (error) {
    stop()
    if (signal.aborted || stale(job)) return
    // Never start a second copy of a sentence which has already made sound.
    if (started) throw error
    state.value = {owner: job.owner, source:'device', caption: text}
    await deviceVoice(text, signal)
  } finally {
    if (release === stop) release = undefined
  }
}

async function next() {
  if (active || recorders.size) return
  while (pending.length && stale(pending[0]!)) pending.shift()
  const job = pending.shift()
  if (!job) return
  const controller = new AbortController()
  active = job
  request = controller
  state.value = { owner: job.owner }
  try {
    for (const text of job.text.match(/[^。！？；\n]{1,90}[。！？；\n]?/g) ?? []) {
      if (controller.signal.aborted || stale(job)) break
      state.value = { owner: job.owner, buffering: true }
      await sentence(job, text.trim(), controller.signal)
    }
    if (!controller.signal.aborted) state.value = {}
  } catch {
    if (!controller.signal.aborted) state.value = {failedOwner: job.owner}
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
    if (!text || stale(job)) return
    if (job.priority && active && !active.priority) interrupt()
    const item = { ...job, text, deadline: job.deadline ?? (job.priority ? performance.now() + 9000 : undefined) }
    if (job.priority) {
      const index = pending.findIndex(entry => !entry.priority)
      pending.splice(index < 0 ? pending.length : index, 0, item)
    } else {
      pending = pending.filter(entry => entry.owner !== job.owner)
      pending.push(item)
    }
    void next()
  },
  prune() {
    pending = pending.filter(job => !stale(job))
    if (active?.valid?.() === false) interrupt()
    void next()
  },
  stop(owner: symbol) {
    pending = pending.filter(job => job.owner !== owner)
    if (active?.owner === owner) interrupt()
    void next()
  },
  clear() { pending = []; interrupt() },
  close() {
    pending = []
    interrupt()
    if (audioContext && audioContext.state !== 'closed') void audioContext.close().catch(() => {})
    audioContext = undefined
  },
  record(owner: symbol, running: boolean) {
    if (running) {
      recorders.add(owner)
      if (active) interrupt()
    } else {
      recorders.delete(owner)
      void next()
    }
  },
}
