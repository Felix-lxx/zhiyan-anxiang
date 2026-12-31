import { roadSegments } from './mapDirector'
import type { SurveySite } from './patrol'

type Point=[number,number]
/** Orthographic cutaway of the actual community footprint. Only building height
 * and very small symbols are exaggerated for legibility at thumbnail sizes. */
export function drawCommunity(canvas:HTMLCanvasElement,site:SurveySite,angle:number,rise:number) {
  const ctx=canvas.getContext('2d')
  if(!ctx||!canvas.width||!canvas.height)return
  const w=canvas.width,h=canvas.height
  const scale=Math.min(w/154,h/105),s=Math.sin(angle),c=Math.cos(angle)
  const project=(x:number,z:number,y=0):Point=>[w/2+((x-50)*c-(z-50)*s)*scale,h*.53+((x-50)*s+(z-50)*c)*scale*.5-scale*y]
  const poly=(points:Point[],color:string)=>{
    ctx.fillStyle=color
    ctx.beginPath();ctx.moveTo(...points[0])
    for(const p of points.slice(1))ctx.lineTo(...p)
    ctx.closePath();ctx.fill()
  }
  const line=(a:Point,b:Point,color:string,width:number)=>{
    ctx.strokeStyle=color;ctx.lineWidth=Math.max(.7,width*scale)
    ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke()
  }
  const dot=(x:number,z:number,y:number,r:number,color:string)=>{
    ctx.fillStyle=color;ctx.beginPath();ctx.arc(...project(x,z,y),r*scale,0,Math.PI*2);ctx.fill()
  }
  const ground=(x:number,z:number,b:number,d:number,y=0)=>[project(x,z,y),project(x+b,z,y),project(x+b,z+d,y),project(x,z+d,y)]
  ctx.clearRect(0,0,w,h)
  ctx.save()
  ctx.shadowColor='#051c1a85';ctx.shadowBlur=scale*10;ctx.shadowOffsetY=scale*6
  poly(ground(0,0,100,100,-4),'#18382c')
  ctx.restore()
  poly([project(0,100),project(100,100),project(100,100,-4),project(0,100,-4)],'#70947d')
  poly([project(100,100),project(100,0),project(100,0,-4),project(100,100,-4)],'#486c60')
  poly(ground(0,0,100,100),'#acc697')
  poly(ground(1,1,98,98),'#cbd7a9')
  for(let i=10;i<100;i+=10) {
    line(project(i,0),project(i,100),'#6e96613d',.18)
    line(project(0,i),project(100,i),'#6e96613d',.18)
  }
  ctx.lineCap='round'
  const roads=roadSegments(site)
  for(const pass of ['curb','lane','dash'] as const){
    if(pass==='dash')ctx.setLineDash([2*scale,2*scale])
    for(const r of roads) {
      const roadWidth=Math.max(2.8,r.width_meters)
      line(project(r.a.x,r.a.y),project(r.b.x,r.b.y),pass==='curb'?'#f7efdb':pass==='dash'?'#edf1e2':r.status==='blocked'?'#db714d':'#698378',
        pass==='curb'?roadWidth+1.5:pass==='dash'?.45:roadWidth)
    }
    ctx.setLineDash([])
  }
  for(const n of site.nodes){
    if(n.is_exit){dot(n.x,n.y,0,3.55,'#fffbda');dot(n.x,n.y,0,2.45,'#14815e')}
  }
  const lots=site.objects.slice().sort((a,b)=>(a.x-b.x)*s+(a.y-b.y)*c)
  for(const o of lots) {
    if(o.type==='fire_hydrant'){
      line(project(o.x,o.y),project(o.x,o.y,3*rise),'#ca4125',1.7)
      dot(o.x,o.y,3*rise,1.4,'#e85d3a');continue
    }
    if(!['building','charging_shed','micro_fire_station'].includes(o.type))continue
    const b=Math.max(6,o.width),d=Math.max(4,o.depth),x=o.x-b/2,z=o.y-d/2
    const rows=o.type==='building'?Math.min(9,o.floors??5):1
    const height=Math.max(.5,(rows*3.3+1.1)*rise)
    const [a1,b1,c1,d1]=ground(x,z,b,d)
    const [a2,b2,c2,d2]=ground(x,z,b,d,height)
    poly([a1,b1,c1,d1].map(([u,v])=>[u+height*scale*.36,v+height*scale*.15]),'#203d3030')
    poly([d1,c1,c2,d2],o.type==='micro_fire_station'?'#c55336':'#ead8ac')
    poly([b1,c1,c2,b2],'#aa9276')
    poly([a2,b2,c2,d2],o.type==='charging_shed'?'#d58043':'#fff3cc')
    poly(ground(x+.68,z+.68,b-1.36,d-1.36,height),o.type==='building'?'#789087':'#b55a32')
    if(o.type==='building') {
      poly(ground(x+b*.25,z+d*.25,b*.36,d*.34,height+.72),'#fff4da')
      const cols=Math.max(2,Math.min(7,Math.floor(b/3)))
      for(let i=0;i<rows;i++)for(let k=0;k<cols;k++){
        const u=x+(k+.5)*b/cols,v=(i+.5)*height/rows
        line(project(u-.55,z+d,v),project(u+.55,z+d,v),(i+k)%4===1?'#ffac42':'#40544d',Math.min(1.45,height/rows*.52))
      }
    }
  }
}
