import { nextTick, onBeforeUnmount, onMounted, watch, type Ref, type WatchSource } from 'vue'
import { gsap } from 'gsap'

export const reducedMotion = () => document.documentElement.dataset.reduceMotion==='true'
  || matchMedia('(prefers-reduced-motion: reduce)').matches

// Kill and revert a transition before reusing DOM nodes. Never wait for animation
// to enable a button or remount an editor/canvas to achieve a page transition.
type Direction = 'left' | 'right' | 'up'
export function useReveal<T>(
  source:WatchSource<T>, sections:string[],
  from:Direction | ((value:T,previous:T)=>Direction)='up',
) {
  watch(source, async (value,previous,cleanup)=>{
    const direction=typeof from==='function'?from(value,previous):from
    let stop=false
    let animation:gsap.core.Timeline|undefined
    cleanup(()=>{stop=true;animation?.revert()})
    if(reducedMotion())return
    await nextTick()
    if(stop)return
    animation=gsap.timeline()
    for(const [i,selector] of sections.entries()){
      const elements=Array.from(document.querySelectorAll<HTMLElement>(selector)).filter(e=>e.getClientRects().length).slice(0,8)
      if(!elements.length)continue
      animation.fromTo(elements,{
        x:direction==='up'?0:direction==='left'?-14:14,y:direction==='up'?10:0,opacity:.38,
      },{x:0,y:0,opacity:1,duration:.32,stagger:.034,ease:'power3.out',clearProps:'transform,opacity'},i*.06)
    }
  },{flush:'post'})
}

const pageParts=[
  '.atlas-home__title,.home-view-heading,.guide-heading,.account-heading,.knowledge-center__heading',
  '.training-home,.knowledge-center__filters,.atlas-history__filters,.account-tabs,.home-library__tools,.guide-index,.guide-picker',
  '.atlas-case,.knowledge-center__detail,.guide-article,.account-primary,.home-project-list,.atlas-history__scroll',
  '.knowledge-center__catalog,.account-activity,.home-readiness-details',
]

// Follow the gutter, then the heading rule. Nothing crosses a field or obscures
// the pointer. Draw for the lifetime of the switch, with no idle render loop.
function trace(canvas:HTMLCanvasElement,origin:DOMRect,heading:DOMRect) {
  const ctx=canvas.getContext('2d')
  if(!ctx)return
  const pixelRatio=Math.min(devicePixelRatio,1.5)
  const endX=heading.right, endY=heading.bottom-1
  const bent=innerWidth>900 && origin.right<heading.left
  const x=bent?origin.right+6:heading.left
  const y=bent?origin.top+origin.height/2:endY
  const gutter=heading.left-7
  const radius=Math.min(9,Math.abs(y-endY)/2)
  const path=new Path2D()
  path.moveTo(x,y)
  if(bent) {
    const sign=Math.sign(y-endY)
    path.lineTo(gutter-radius,y)
    path.quadraticCurveTo(gutter,y,gutter,y-radius*sign)
    path.lineTo(gutter,endY+radius*sign)
    path.quadraticCurveTo(gutter,endY,gutter+radius,endY)
  }
  path.lineTo(endX,endY)
  const length=endX-x+Math.abs(y-endY)+12
  const left=x-12,top=Math.min(y,endY)-12
  canvas.style.left=left+'px'
  canvas.style.top=top+'px'
  const w=endX-left+14,h=Math.abs(y-endY)+24
  canvas.style.width=w+'px';canvas.style.height=h+'px'
  canvas.width=Math.ceil(w*pixelRatio);canvas.height=Math.ceil(h*pixelRatio)
  ctx.scale(pixelRatio,pixelRatio)
  ctx.translate(-left,-top)
  ctx.lineCap='round'
  return (progress:number)=>{
    ctx.clearRect(left,top,w,h)
    if(progress>=1)return
    const head=progress*(length+120)
    for(const [trail,size,color] of [[154,2,'#28796150'],[72,2,'#27745d'],[12,3,'#cf8844']] as const){
      ctx.strokeStyle=color
      ctx.lineWidth=size
      ctx.setLineDash([trail,length+300])
      ctx.lineDashOffset=trail-head
      ctx.stroke(path)
    }
  }
}

export function useProjectMotion(section:Ref<string>,root:Ref<HTMLElement|undefined>){
  let run:gsap.core.Timeline|undefined
  let generation=0
  function stop() {
    run?.revert()
    run=undefined
    const slider=root.value?.querySelector<HTMLElement>('.atlas-glider')
    if(slider)slider.style.visibility='hidden'
    root.value?.classList.remove('is-switching')
    const line=root.value?.querySelector<HTMLCanvasElement>('.atlas-trail')
    if(line)line.width=line.height=0
  }
  async function switchPage() {
    const id=++generation
    const el=root.value
    if(!el)return
    const origin=el.querySelector<HTMLElement>('.atlas-sidebar [aria-current=page]')?.getBoundingClientRect()
    const glider=el.querySelector<HTMLElement>('.atlas-glider')
    const from=el.classList.contains('is-switching')?glider?.getBoundingClientRect():origin
    stop()
    if(reducedMotion())return
    await nextTick()
    if(id!==generation||!el.isConnected)return
    const target=el.querySelector<HTMLElement>('.atlas-sidebar [aria-current=page]')
    const destination=target?.getBoundingClientRect()
    const nav=el.querySelector<HTMLElement>('.atlas-sidebar')?.getBoundingClientRect()
    const heading=el.querySelector<HTMLElement>(pageParts[0])?.getBoundingClientRect()
    const canvas=el.querySelector<HTMLCanvasElement>('.atlas-trail')
    const timeline=gsap.timeline({onComplete:()=>{
      if(id!==generation)return
      run=undefined
      el.classList.remove('is-switching')
      if(glider)glider.style.visibility='hidden'
      if(canvas)canvas.width=canvas.height=0
    }})
    run=timeline
    if(glider&&nav&&from&&destination&&target&&(from.top!==destination.top||from.left!==destination.left)) {
      el.classList.add('is-switching')
      timeline.fromTo(glider,{
        visibility:'visible',x:from.left-nav.left,y:from.top-nav.top,width:from.width,height:from.height,
      },{x:destination.left-nav.left,y:destination.top-nav.top,width:destination.width,height:destination.height,duration:.39,ease:'power3.inOut'},0)
      timeline.fromTo(target,{color:'#cbe1d7'},{color:'#173b30',duration:.14,clearProps:'color'},.17)
      if(canvas&&heading&&heading.bottom<innerHeight) {
        const paint=trace(canvas,destination,heading)
        if(paint){
          const travel={at:0}
          timeline.to(travel,{at:1,duration:.59,ease:'power2.inOut',onUpdate:()=>paint(travel.at)},.12)
        }
      }
    }
    const direction=from&&destination&&from.top>destination.top?-1:1
    for(const [step,selector] of pageParts.entries()) {
      const parts=Array.from(el.querySelectorAll<HTMLElement>(selector)).filter(e=>e.getClientRects().length)
      if(parts.length)timeline.fromTo(parts,{opacity:.28,y:direction*(9+step*2)},{
        opacity:1,y:0,duration:.39,stagger:.045,ease:'power3.out',clearProps:'transform,opacity',
      },.035+step*.062)
    }
    const art=el.querySelector('.atlas-sidebar__alley')
    if(art)timeline.from(art,{opacity:.1,x:-12,duration:.5,ease:'power2.out',clearProps:'transform,opacity'},.085)
  }
  watch(section,switchPage,{flush:'pre'})
  onMounted(switchPage)
  onBeforeUnmount(()=>{generation++;stop()})
}
