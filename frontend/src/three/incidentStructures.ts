import * as T from 'three'
import {loadBlenderAsset,releaseAsset,type IncidentAsset} from './blenderAssets'
import {residue} from './incidentDamage'
import {ResidenceFailures} from './residenceFailure'
import type {Residence} from './residentialLayout'
import type {Incident,XY} from '../domain/mapDirector'

export type Road = {id:string;start:XY;end:XY;status:string;width_meters:number}
type Instance={group:T.Group;step?:(time:number)=>void;dispose?:()=>void}
const clamp=(n:number)=>T.MathUtils.clamp(n,0,1)
const point=(p:XY)=>new T.Vector3(p.x-50,.057,p.y-50)
const mid=(edge:Road)=>point(edge.start).lerp(point(edge.end),.5)

/** The GLBs are shared across all instances in the current arena. Removing a
 * closure detaches only its clone. The source buffers live until unmount. */
export class IncidentStructures {
  readonly layer=new T.Group()
  readonly collapsed=new Set<string>()
  private records=new Map<string,Instance>()
  private originals=new Map<IncidentAsset,T.Group>()
  private pending=new Map<IncidentAsset,Promise<T.Group|undefined>>()
  private controller=new AbortController()
  private visible=new Set<string>()
  private hidden=false
  private failures:ResidenceFailures

  constructor(private homes:Map<string,Residence>,private buildings:Map<string,T.Object3D>,
    private dirty:()=>void,private onError:(name:string)=>void){
    this.layer.name='incident-structures'
    this.failures=new ResidenceFailures(dirty)
  }

  private load(name:IncidentAsset){
    let p=this.pending.get(name)
    if(!p){
      p=loadBlenderAsset(name,this.controller.signal).then(asset=>{
        this.originals.set(name,asset.scene)
        return asset.scene
      }).catch(()=>{
        if(!this.controller.signal.aborted)this.onError(name)
        return undefined
      })
      this.pending.set(name,p)
    }
    return p
  }

  private use(key:string,create:(instance:Instance)=>void){
    this.visible.add(key)
    if(this.records.has(key))return
    const item:Instance={group:new T.Group()}
    item.group.name=key
    this.records.set(key,item)
    this.layer.add(item.group)
    create(item)
  }

  private attach(name:IncidentAsset,instance:Instance,onReady?:(asset:T.Group)=>void){
    const mount=(source?:T.Group)=>{
      if(!source||!instance.group.parent||this.controller.signal.aborted)return
      const asset=source.clone(true)
      instance.group.add(asset)
      onReady?.(asset)
      this.dirty()
    }
    const source=this.originals.get(name)
    if(source)mount(source)
    else void this.load(name).then(mount)
  }

  private collapse(e:Incident,home:Residence,building:T.Object3D){
    const id=e.object_id!
    this.collapsed.add(id)
    this.use('collapsed-'+id,instance=>{
      const group=instance.group
      group.position.copy(building.position)
      const contact=residue(group)
      const span=Math.max(home.width,home.depth)*.75
      let ready:Awaited<ReturnType<ResidenceFailures['prepare']>>|undefined
      let animation:ReturnType<ResidenceFailures['mount']>
      let fallback:T.Group|undefined
      void this.failures.prepare(home.variant).then(asset=>{
        if(!group.parent)return
        ready=asset
        this.dirty()
      }).catch(()=>{
        if(!group.parent||this.controller.signal.aborted)return
        this.onError('坍塌动画，已改用静态残骸')
        this.attach('collapse',instance,asset=>{
          fallback=asset
          asset.scale.set(home.width/16.3,Math.min(1.38,home.height/14),home.depth/9.7)
        })
      })
      instance.step=time=>{
        const age=Math.max(0,time-e.at_s)
        if(ready&&!animation)animation=this.failures.mount(ready,building,group)
        const rubble=!!fallback&&age>=1.65
        if(fallback)fallback.visible=rubble
        building.visible=!animation&&!rubble
        animation?.step(age)
        contact.set(span,.82*clamp((age-.84)/1.65))
        contact.mesh.scale.y=home.depth*.89
      }
      instance.dispose=()=>{
        animation?.dispose()
        contact.dispose()
        building.visible=!this.hidden
        this.dirty()
      }
    })
  }

  private road(edge:Road,damage?:Incident){
    const angle=Math.atan2(edge.end.x-edge.start.x,edge.end.y-edge.start.y)
    const width=Math.max(1.4,edge.width_meters)
    const centre=mid(edge)
    if(damage){
      const a=point(edge.start),b=point(edge.end)
      if(damage.edge_ids[0]===edge.id)new T.Line3(a,b).closestPointToPoint(point(damage),true,centre)
      this.use('fissure-'+edge.id+'-'+damage.id,instance=>{
        const group=instance.group
        group.position.copy(centre)
        group.rotation.y=angle
        group.scale.set(width/4.45,1,Math.min(1.4,width/3.9))
        const scar=residue(group)
        scar.mesh.scale.z=.72
        scar.mesh.position.y=.018
        this.attach('burnout',instance)
        instance.step=time=>{
          const phase=clamp((time-damage.at_s+.035)/1.58)
          group.scale.y=.04+.96*phase
          group.scale.x=width/4.45*(.16+.84*Math.sqrt(phase))
          scar.set(2.87,.86*phase)
        }
        instance.dispose=()=>scar.dispose()
      })
    }
    // Do not float an intact barrier on top of the ruptured pavement.
    const offset=damage?Math.min(2.67,centre.distanceTo(point(edge.end))*.77):0
    this.use('closure-'+edge.id+'-'+(damage?.id??''),instance=>{
      const group=instance.group
      group.rotation.y=angle
      group.position.copy(centre)
      group.translateZ(offset)
      const n=Math.max(1,Math.round(width/2.9))
      this.attach('barricade',instance,model=>{
        for(let i=0;i<n;i++){
          const barrier=i===0?model:model.clone(true)
          barrier.scale.x=Math.min(1.27,width*.92/(2.65*n))
          barrier.position.x=width*((i+.5)/n-.5)
          if(i)group.add(barrier)
        }
      })
    })
  }

  sync(events:Incident[],roads:Road[],hidden:boolean){
    this.hidden=hidden
    this.layer.visible=!hidden
    this.visible.clear()
    this.collapsed.clear()
    const breaks=new Map<string,Incident>()
    for(const e of events){
      if(e.kind==='collapse'&&e.object_id){
        const home=this.homes.get(e.object_id),building=this.buildings.get(e.object_id)
        if(home&&building)this.collapse(e,home,building)
      }
      if(e.kind!=='burnout'||e.resolved)continue
      if(e.break_type==='power'){
        this.use('power-'+e.id,instance=>{
          instance.group.position.copy(point(e))
          this.attach('power',instance)
        })
      }else for(const id of e.edge_ids)breaks.set(id,e)
    }
    for(const edge of roads)if(edge.status==='blocked')this.road(edge,breaks.get(edge.id))
    for(const [key,instance] of this.records)if(!this.visible.has(key)){
      instance.dispose?.();instance.group.removeFromParent()
      this.records.delete(key)
      this.dirty()
    }
  }
  step(time:number){
    if(!this.hidden)for(const item of this.records.values())item.step?.(time)
  }
  dispose(){
    this.controller.abort()
    this.layer.removeFromParent()
    this.records.forEach(item=>item.dispose?.())
    this.records.clear()
    this.failures.dispose()
    this.originals.forEach(asset=>releaseAsset(asset))
    this.originals.clear();this.pending.clear()
  }
}
