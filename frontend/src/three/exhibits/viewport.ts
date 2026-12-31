import * as T from 'three'
import { gsap } from 'gsap'
import { usesSoftwareRendering } from '../renderProfile'
import type { Miniature } from './parts'

export type AnchorMap = Record<string, {x:number;y:number}>
export interface StageCamera {
  height:number
  width:number
  center:number
  tilt:number
  turn:number
}

export function mountExhibit(
  canvas:HTMLCanvasElement,
  model:Miniature,
  view:StageCamera,
  onProject:(anchors:AnchorMap)=>void,
  onPick:(id:string)=>void,
  interactive:ReadonlySet<string>,
) {
  const scene=new T.Scene()
  const camera=new T.OrthographicCamera(-5,5,3,-3,.1,100)
  const renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:true,powerPreference:'low-power'})
  const software=usesSoftwareRendering(renderer)
  renderer.shadowMap.enabled=true
  renderer.shadowMap.type=T.PCFShadowMap
  renderer.setPixelRatio(Math.min(devicePixelRatio,software?1:2))
  renderer.setClearColor(0,0)
  const root=model.root
  scene.add(root)
  const hemi=new T.HemisphereLight(0xfff8eb,0x648c86,1.48)
  const key=new T.DirectionalLight(0xffedd0,2.34)
  key.position.set(-4,8,5)
  key.castShadow=true
  key.shadow.mapSize.setScalar(software?768:1536)
  Object.assign(key.shadow.camera,{left:-5.8,right:5.8,top:5.8,bottom:-5.8,near:.5,far:25})
  key.shadow.camera.updateProjectionMatrix()
  key.shadow.bias=-.00032
  key.shadow.normalBias=.012
  key.shadow.radius=3
  const rim=new T.DirectionalLight(0xc4f8ec,2.03)
  rim.position.set(4,3,-5)
  const fill=new T.DirectionalLight(0xffca8f,.62)
  fill.position.set(5,2,4)
  const selection=new T.PointLight(0xffcb77,0,3.2,2)
  scene.add(key,rim,hemi,fill,selection)
  const plane = new T.Mesh(new T.PlaneGeometry(24,18),new T.ShadowMaterial({opacity:.26}))
  plane.rotation.x=-Math.PI/2
  plane.position.y=-.11
  plane.receiveShadow=true
  scene.add(plane)

  const reduce=matchMedia('(prefers-reduced-motion: reduce)')
  const noMotion=()=>document.documentElement.dataset.reduceMotion==='true'||reduce.matches
  const ray=new T.Raycaster(), cursor=new T.Vector2(), projected=new T.Vector3()
  const pos=new T.Vector2(), target=new T.Vector2()
  let frame=0,visible=true,dead=false,previous=0,first=true
  const intro={progress:noMotion()||software?1:0}
  const focus={turn:0,lift:0}
  let active=''
  let introTween:gsap.core.Tween|undefined,focusTween:gsap.core.Tween|undefined
  function request(){
    if(!frame&&!dead&&visible&&!document.hidden)frame=requestAnimationFrame(draw)
  }
  function draw(now:number) {
    frame=0
    if(dead||!visible||document.hidden)return
    const dt=Math.min(.08,(now-previous)/1000)
    previous=now
    if(noMotion()){intro.progress=1;pos.set(0,0);target.set(0,0)}
    else {
      pos.lerp(target,1-Math.exp(-dt*9))
    }
    const progress=intro.progress
    const ease=1-(1-progress)**3
    root.rotation.y=view.turn-.38*(1-ease)+pos.x*.18+focus.turn
    root.position.y=-.45*(1-ease)
    model.animated.forEach(animate=>animate(progress))
    const pitch=view.tilt+pos.y*.07+focus.lift
    camera.position.set(0,view.center+18*Math.sin(pitch),18*Math.cos(pitch))
    camera.lookAt(0,view.center,0)
    const point=model.anchors.get(active)
    if(point){
      point.getWorldPosition(selection.position)
      selection.position.y+=.65
      selection.position.z+=.4
    }
    selection.intensity=point?.parent?.visible ? 1.25 : 0
    renderer.render(scene,camera)
    const points:AnchorMap={}
    for(const [id,anchor] of model.anchors) {
      anchor.getWorldPosition(projected).project(camera)
      points[id]={x:(projected.x+1)*50,y:(1-projected.y)*50}
    }
    onProject(points)
    if(first){canvas.dataset.rendered='true';first=false}
    if(pos.distanceToSquared(target)>.00003)request()
  }
  function resize() {
    const w=canvas.clientWidth,h=canvas.clientHeight
    if(!w||!h)return
    const ratio=w/h,span=Math.max(view.height,view.width/ratio)
    camera.left=-span*ratio/2
    camera.right=span*ratio/2
    camera.top=span/2
    camera.bottom=-span/2
    camera.updateProjectionMatrix()
    renderer.setSize(w,h,false)
    request()
  }
  function hit(e:MouseEvent) {
    const box=canvas.getBoundingClientRect()
    cursor.set(2*(e.clientX-box.left)/box.width-1,1-2*(e.clientY-box.top)/box.height)
    if(!interactive.size)return ''
    ray.setFromCamera(cursor,camera)
    const mesh=ray.intersectObject(root,true)[0]
    const id=mesh?.object.parent?.userData.id
    return typeof id==='string'&&interactive.has(id)?id:''
  }
  function move(e:PointerEvent) {
    if(e.pointerType==='touch')return
    canvas.style.cursor=hit(e)?'pointer':'default'
    if(!noMotion()&&!software) { target.copy(cursor); request() }
  }
  function leave(){target.set(0,0);request()}
  function highlight(id='') {
    if(active===id)return
    active=id
    const a=model.anchors.get(id)
    const turn=a?T.MathUtils.clamp(-a.getWorldPosition(projected).x*.06,-.14,.14):0
    const lift=id==='official' ? .14 : 0
    focusTween?.kill()
    if(noMotion()||software){focus.turn=turn;focus.lift=lift;request();return}
    focusTween=gsap.to(focus,{turn,lift,duration:.53,ease:'power3.out',onUpdate:request})
  }
  function pick(e:MouseEvent){const id=hit(e);if(id)onPick(id)}
  const sizeObserver=new ResizeObserver(resize)
  const intersection=new IntersectionObserver(entries=>{visible=entries[0]?.isIntersecting??true;if(visible)request()})
  sizeObserver.observe(canvas)
  intersection.observe(canvas)
  canvas.addEventListener('pointermove',move)
  canvas.addEventListener('pointerleave',leave)
  canvas.addEventListener('click',pick)
  document.addEventListener('visibilitychange',request)
  reduce.addEventListener('change',leave)
  resize()
  if(!intro.progress)introTween=gsap.to(intro,{progress:1,duration:.93,ease:'none',onUpdate:request})
  function dispose() {
    dead=true
    introTween?.kill()
    focusTween?.kill()
    cancelAnimationFrame(frame)
    intersection.disconnect()
    sizeObserver.disconnect()
    document.removeEventListener('visibilitychange',request)
    reduce.removeEventListener('change',leave)
    canvas.removeEventListener('pointermove',move)
    canvas.removeEventListener('pointerleave',leave)
    canvas.removeEventListener('click',pick)
    key.shadow.dispose()
    model.dispose()
    plane.geometry.dispose()
    plane.material.dispose()
    renderer.dispose()
    // This stage owns the canvas. Do not keep a GL context per visit.
    renderer.forceContextLoss()
  }
  return {dispose,highlight}
}
