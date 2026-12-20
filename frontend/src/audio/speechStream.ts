import type { DrillEvent } from '../domain/drill'

type CueState = { status: string; elapsed_seconds: number; events: DrillEvent[] }

export function eligibleAlert(event: DrillEvent, drill: CueState, replaying: boolean): boolean {
  const age = drill.elapsed_seconds - event.elapsed_seconds
  if (replaying || drill.status !== 'running' || age < 0 || age > 12) return false
  const id = event.payload?.hazard_id ?? 'hazard-1'
  return !drill.events.some(later => {
    if (later.sequence <= event.sequence) return false
    if (event.event_type === 'hazard.detected') {
      return ['fire.ignited', 'hazard.resolved'].includes(later.event_type)
        && (later.payload?.hazard_id ?? 'hazard-1') === id
    }
    return event.event_type === 'inject.channel_blocked' && later.event_type === 'road.reopened'
      && later.payload?.blocked_edge_id === event.payload?.blocked_edge_id
  })
}

export async function receivePcm(response: Response, consume: (samples: Float32Array, rate: number) => void) {
  const invalid = () => new Error('语音流不完整，请核对文字。')
  if (!response.ok || !response.body || !response.headers.get('content-type')?.startsWith('application/x-ndjson')) throw invalid()
  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8', { fatal: true })
  let pending = '', count = 0, rate = 0, done = false
  try {
    for (;;) {
      const result = await reader.read()
      if (result.done) break
      pending += decoder.decode(result.value, { stream: true })
      let index: number
      while ((index = pending.indexOf('\n')) >= 0) {
        if (done || index > 50000) throw invalid()
        const frame = JSON.parse(pending.slice(0, index))
        pending = pending.slice(index + 1)
        if (frame.done === true) {
          if (!count || frame.samples !== count) throw invalid()
          done = true
          continue
        }
        if (typeof frame.pcm !== 'string' || !Number.isInteger(frame.rate) || frame.rate < 16000 || frame.rate > 48000
          || (rate && rate !== frame.rate)) throw invalid()
        const bytes = atob(frame.pcm)
        if (!bytes.length || bytes.length % 2 || count * 2 + bytes.length > 4000000) throw invalid()
        rate = frame.rate
        const pcm = new Float32Array(bytes.length / 2)
        for (let i = 0; i < pcm.length; i++) {
          const value = bytes.charCodeAt(i*2) | (bytes.charCodeAt(i*2+1) << 8)
          pcm[i] = (value >= 32768 ? value-65536 : value) / 32768
        }
        consume(pcm, rate)
        count += pcm.length
      }
      if (pending.length > 50000) throw invalid()
    }
    if (pending || decoder.decode() || !done) throw invalid()
  } finally {
    await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}
