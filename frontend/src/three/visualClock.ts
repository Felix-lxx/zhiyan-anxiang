/** Cosmetic interpolation only; replay and paused frames use the exact drill time. */
export class VisualClock {
  private elapsed=Number.NaN
  private received=0
  private running=false
  at(elapsed:number,running:boolean,now:number){
    if(elapsed!==this.elapsed||running!==this.running){this.elapsed=elapsed;this.received=now;this.running=running}
    return elapsed+(running?Math.max(0,Math.min(.5,(now-this.received)/1000)):0)
  }
}

/** Feed continuous motion between whole-second incident snapshots. Only small
 * timing errors are slewed. A seek, pause or reconnect is authoritative. */
export class IncidentClock {
  private tick=Number.NaN
  private received=0
  private offset=0
  at(elapsed:number,running:boolean,now:number){
    if(!running){
      this.tick=Number.NaN
      return elapsed
    }
    if(elapsed!==this.tick){
      const difference=this.tick+(now-this.received)/1000-elapsed
      this.offset=elapsed===this.tick+1 && Math.abs(difference)<.45 ? difference : 0
      this.tick=elapsed
      this.received=now
    }
    const age=Math.max(0,(now-this.received)/1000)
    return elapsed+Math.min(1.25,age+this.offset*Math.max(0,1-age/.65))
  }
}
