/** SQLite may omit the zone from UTC timestamps. Respect explicit offsets. */
export function displayTime(value?: string | null, compact=false) {
  if (!value) return ''
  const time=new Date(/(?:Z|[+-]\d{2}:?\d{2})$/i.test(value)?value:value+'Z')
  if (Number.isNaN(time.getTime())) return ''
  return time.toLocaleString('zh-CN',compact
    ? {month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false}
    : {hour12:false})
}

/** Time from the beginning of an exercise. A paused simulation keeps its time. */
export function elapsedClock(seconds:number) {
  const whole=Math.max(0,Math.floor(seconds))
  return [Math.floor(whole/60),whole%60].map(part=>String(part).padStart(2,'0')).join(':')
}
