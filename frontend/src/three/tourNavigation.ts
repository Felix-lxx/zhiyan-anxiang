import { Euler, MathUtils, PerspectiveCamera, Vector2, Vector3 } from 'three'

const moveKeys = new Set(['KeyW','KeyA','KeyS','KeyD','KeyQ','KeyE'])
const up = new Vector3(0,1,0)

/** A camera stays in world space when the patrol car or the ladder moves. */
export class TourNavigation {
  private keys = new Set<string>()
  private pointers = new Map<number,Vector2>()
  private rotation = new Euler(0,0,0,'YXZ')
  private motion = new Vector3()
  private previous = new Vector2()
  private button = 0
  private fast = false
  private abort = new AbortController()
  enabled = false
  indoor = false
  aerial = false

  constructor(private canvas:HTMLCanvasElement, private takeCamera:()=>PerspectiveCamera, private dirty:()=>void) {
    const options = {signal:this.abort.signal}
    window.addEventListener('keydown',this.down,options)
    window.addEventListener('keyup',this.up,options)
    window.addEventListener('blur',this.clear,options)
    document.addEventListener('visibilitychange',this.clear,options)
    canvas.addEventListener('pointerdown',this.start,options)
    canvas.addEventListener('pointermove',this.drag,options)
    for (const type of ['pointerup','pointercancel','lostpointercapture'] as const) canvas.addEventListener(type,this.end,options)
    canvas.addEventListener('wheel',this.wheel,{...options,passive:false})
    canvas.addEventListener('contextmenu',e=>e.preventDefault(),options)
    canvas.addEventListener('auxclick',e=>e.preventDefault(),options)
  }

  private down = (e:KeyboardEvent) => {
    if (!this.enabled || e.altKey || e.metaKey || e.ctrlKey || e.isComposing) return
    if (e.target instanceof HTMLElement && e.target.matches('textarea,select,input:not([type=range]),[contenteditable=true]')) return
    this.fast = e.shiftKey
    if (!moveKeys.has(e.code)) return
    e.preventDefault()
    if (e.repeat && !this.keys.has(e.code)) return
    this.keys.add(e.code)
    this.takeCamera()
  }
  private up = (e:KeyboardEvent) => { this.keys.delete(e.code); this.fast=e.shiftKey }
  private start = (e:PointerEvent) => {
    if (!this.enabled || this.aerial || e.button>2) return
    e.preventDefault()
    this.canvas.setPointerCapture(e.pointerId)
    if (!this.pointers.size) this.button=e.button
    this.pointers.set(e.pointerId,new Vector2(e.clientX,e.clientY))
    this.canvas.style.cursor = this.button===1?'ns-resize':'grabbing'
  }
  private end = (e:PointerEvent) => {
    this.pointers.delete(e.pointerId)
    if (!this.pointers.size) this.canvas.style.cursor=''
  }
  private drag = (e:PointerEvent) => {
    const point = this.pointers.get(e.pointerId)
    if (!point) return
    this.previous.copy(point)
    point.set(e.clientX,e.clientY)
    const dx=point.x-this.previous.x, dy=point.y-this.previous.y
    if (!dx && !dy) return
    const camera=this.takeCamera()
    if (this.pointers.size>1) {
      const other=[...this.pointers.values()].find(p=>p!==point)!
      this.zoom(camera,point.distanceTo(other)/Math.max(1,this.previous.distanceTo(other)))
    } else if (this.button===1) {
      this.zoom(camera,Math.exp(-dy*.008))
    } else if (this.button===2) {
      const step=this.speed(camera)*.002/camera.zoom
      camera.position.add(this.motion.set(-dx,dy,0).applyQuaternion(camera.quaternion).multiplyScalar(step))
      this.constrain(camera)
    } else {
      const scale=MathUtils.degToRad(camera.getEffectiveFOV())/Math.max(1,this.canvas.clientHeight)
      const pitch=Math.PI/2-.015
      this.rotation.setFromQuaternion(camera.quaternion,'YXZ')
      this.rotation.y-=dx*scale
      this.rotation.x=MathUtils.clamp(this.rotation.x-dy*scale,-pitch,pitch)
      this.rotation.z=0
      camera.quaternion.setFromEuler(this.rotation)
    }
    this.dirty()
  }
  private wheel = (e:WheelEvent) => {
    if (!this.enabled || this.aerial || !e.deltaY) return
    e.preventDefault()
    const pixels = e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?this.canvas.clientHeight:1)
    this.zoom(this.takeCamera(),Math.exp(-MathUtils.clamp(pixels,-300,300)*.0016))
    this.dirty()
  }
  private zoom(camera:PerspectiveCamera, factor:number) {
    camera.zoom=MathUtils.clamp(camera.zoom*factor,.55,5)
    camera.updateProjectionMatrix()
  }
  private speed(camera:PerspectiveCamera) {
    return this.indoor ? 1.1 : MathUtils.clamp(camera.position.y*.52,4,38)
  }
  private constrain(camera:PerspectiveCamera) {
    if (this.indoor) camera.position.clampScalar(-5,5)
    const p=camera.position
    p.y=MathUtils.clamp(p.y,.18,this.indoor?2.58:150)
    if (this.indoor) {
      p.x=MathUtils.clamp(p.x,-1.68,1.68)
      p.z=MathUtils.clamp(p.z,.12,4.78)
    }
  }
  step(dt:number) {
    if (!this.enabled || !this.keys.size) return
    const camera=this.takeCamera()
    const axis=(a:string,b:string)=>Number(this.keys.has(a))-Number(this.keys.has(b))
    // Preserve eye level on foot. Fly along the view ray above the rooftops.
    this.rotation.setFromQuaternion(camera.quaternion,'YXZ')
    this.motion.set(axis('KeyD','KeyA'),0,axis('KeyS','KeyW'))
    if (this.indoor || camera.position.y<=3) this.motion.applyAxisAngle(up,this.rotation.y)
    else this.motion.applyQuaternion(camera.quaternion)
    this.motion.y+=axis('KeyE','KeyQ')
    const distance=Math.min(dt,.1)*this.speed(camera)*(this.fast?2.5:1)
    camera.position.addScaledVector(this.motion.normalize(),distance)
    this.constrain(camera)
    this.dirty()
  }
  clear = () => {
    this.keys.clear()
    this.fast=false
    for (const id of this.pointers.keys()) if (this.canvas.hasPointerCapture(id)) this.canvas.releasePointerCapture(id)
    this.pointers.clear()
    this.canvas.style.cursor=''
  }
  dispose() { this.clear();this.abort.abort() }
}
