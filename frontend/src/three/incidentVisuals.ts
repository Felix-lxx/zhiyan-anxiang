import * as T from 'three'
import type { FireSample, Incident, XY } from '../domain/mapDirector'
import type { Residence } from './residentialLayout'
import type { CommunitySiteVisuals } from './communitySiteVisuals'
import { carbonize, residue } from './incidentDamage'
import { IncidentPlumes, type Emitter } from './incidentPlumes'
import { IncidentStructures, type Road } from './incidentStructures'
import { fitSiteAsset } from './siteAssetFit'
import { loadBlenderAsset,releaseAsset } from './blenderAssets'

interface IncidentFrame {
  events:Incident[]
  roads:Road[]
  fires:FireSample[]
  time:number
  wind:string
  indoor:boolean
  preview:boolean
  site:CommunitySiteVisuals|null
  position:(fire:FireSample)=>T.Vector3
}
type Tree={tree:T.Object3D;char:ReturnType<typeof carbonize>;extra:boolean}
const clamp=(n:number)=>T.MathUtils.clamp(n,0,1)
const location=(p:XY,height=.12)=>new T.Vector3(p.x-50,height,p.y-50)

/** Projections are keyed by drill events. No timer mutates the simulated
 * world. Pausing, undoing, and seeking reconstruct the same damaged scene. */
export class IncidentVisuals {
  readonly layer=new T.Group()
  private structures:IncidentStructures
  private plumes?:IncidentPlumes
  private trees=new Map<string,Tree>()
  private scars=new Map<string,ReturnType<typeof residue>>()
  private used=new Set<string>()
  private spare?:T.Group
  private fetching=false
  private abort=new AbortController()
  private preview=false
  private frame?:IncidentFrame
  private fireCenters=new Map<string,T.Vector3>()
  fireCenter(hazardId:string){ return this.fireCenters.get(hazardId)?.clone() }

  get collapsed(){return this.structures.collapsed}
  constructor(private homes:Map<string,Residence>,buildings:Map<string,T.Object3D>,
    private dirty:()=>void,private error:(name:string)=>void){
    this.structures=new IncidentStructures(homes,buildings,dirty,error)
    this.layer.name='exercise-incidents'
    this.layer.add(this.structures.layer)
  }

  private scar(key:string,at:T.Vector3,radius:number,amount:number,ash=false){
    this.used.add(key)
    let patch=this.scars.get(key)
    if(!patch){
      patch=residue(this.layer,ash)
      this.scars.set(key,patch)
    }
    patch.mesh.position.set(at.x,.096,at.z)
    patch.set(radius,amount)
  }

  private burnTree(id:string,pos:XY,tree:T.Object3D|undefined,damage:number){
    const key='tree-'+id
    let record=this.trees.get(key)
    if(!record){
      if(!tree&&!this.spare){
        if(!this.fetching){
          this.fetching=true
          void loadBlenderAsset('tree',this.abort.signal).then(asset=>{
            this.spare=asset.scene
            if(this.frame)this.sync(this.frame)
            this.dirty()
          }).catch(()=>{if(!this.abort.signal.aborted)this.error('tree')})
        }
        return
      }
      const model=tree??fitSiteAsset(this.spare!,5.7,5.7,7.3)
      if(!tree){
        model.position.copy(location(pos,.02));this.layer.add(model)
      }
      record={tree:model,char:carbonize(model),extra:!tree}
      this.trees.set(key,record)
    }
    this.used.add(key)
    record.char.set(damage)
    if(damage>.15)this.scar('ash-'+id,location(pos),1.9+damage,damage,true)
  }

  sync(frame:IncidentFrame){
    this.frame=frame
    this.fireCenters.clear()
    const {events,roads,fires,indoor,wind,time,site}=frame
    const active=events.filter(e=>e.at_s<=time)
    const live=new Map(active.map(e=>[e.id,e]))
    this.preview=frame.preview
    this.layer.visible=!indoor
    this.used.clear()
    this.structures.sync(active,roads,indoor)
    const sources:Emitter[]=[]
    const burns=new Map<string,{at:XY;amount:number;object?:T.Object3D}>()
    const gardens=site?.plan.filter(p=>p.kind==='garden')??[]
    const burn=(id:string,at:XY,amount:number,object?:T.Object3D)=>{
      if((burns.get(id)?.amount??-1)<amount)burns.set(id,{at,amount,object})
    }
    for(const event of active){
      if(event.resolved)continue
      const at=event.at_s,position=location(event)
      if(event.kind==='collapse'&&event.object_id){
        const home=this.homes.get(event.object_id)
        sources.push({mode:'dust',position:home?location(home):position,size:home?Math.max(home.depth,home.width)*.64:8,at,heat:1})
      }
      if(event.kind==='burnout'){
        const power=event.break_type==='power'
        if(power)position.add(new T.Vector3(2.12,.19,2.11))
        sources.push({mode:power?'arc':'asphalt',position,size:power?1.45:2.4,at,heat:.4})
      }
      if(event.kind==='explosion'){
        sources.push({mode:'dust',position,size:Math.min(14,event.radius_m),at,heat:1})
      }
    }
    for(const source of fires){
      const event=live.get(source.hazard_id)
      if(!event)continue
      const at=event.at_s,tree=event.kind==='tree_fire',blast=event.kind==='explosion'
      const home=event.object_id?this.homes.get(event.object_id):null
      const position=frame.position(source)
      const sample=source.burn_center??source.origin
      const centre=home?position.clone():new T.Vector3(sample[0]-50,.14,sample[1]-50)
      const heat=clamp(source.intensity/100)
      const radius=source.flame_radius??.7,extent=source.burn_radius??.75
      const dose=source.heat_seconds??Math.max(0,time-at)*heat
      const consumed=tree?clamp(dose/12):0
      if(!home){
        this.scar('carbon-'+event.id,centre,extent*1.26+.48,clamp(.26+dose*.13))
        let planted=false
        for(const plot of gardens){
          const d=Math.hypot(plot.x-sample[0],plot.y-sample[1])
          const direct=tree&&Math.hypot(plot.x-event.x,plot.y-event.y)<.42
          if(!direct&&d>extent+.68)continue
          const damage=direct?consumed:clamp((extent+.68-d)/3.48)
          const model=site?.group.getObjectByName(plot.id)?.getObjectByName('community-tree')
          if(model)burn(plot.id,plot,damage,model)
          if(direct)planted=true
          else if(model&&heat>0&&damage<1&&d<radius+.68)
            sources.push({mode:'flame',key:event.id+'-'+plot.id,at,position:location(plot,1.65),radius:1.44,size:3.1+2.76*damage,heat,consumed:damage*.5})
        }
        if(tree&&!planted)burn(event.id,event,consumed)
      }else if(this.collapsed.has(event.object_id!)){
        position.copy(location(home,1.7))
      }
      const size=(tree?4.9:home?2.7:3.63)+heat*(tree?4.1:4.48)
      if(!home)position.copy(centre)
      const core=clamp((consumed-.43)/.57)
      if(tree)position.y=1.84*(1-core)+.105
      // The emitter accounts for wind drift, canopy burn-down and collapse.
      // Share the exact displayed position with the assigned vehicle.
      this.fireCenters.set(source.hazard_id,position)
      if(heat<=0||event.resolved)continue
      const spread=home?Math.min(home.width*.36,radius+.48):radius+.49
      const exhausted=tree?core:clamp((dose-16)/32)*.85
      sources.push({mode:blast?'burst':'flame',key:event.id,at,position,size:size*(1-.42*core),heat,
        radius:Math.max(.055,spread*(.8+.2*clamp(heat*9))),consumed:exhausted})

    }
    for(const [id,damage] of burns)this.burnTree(id,damage.at,damage.object,damage.amount)
    for(const [key,tree] of this.trees)if(!this.used.has(key)){
      tree.char.restore()
      if(tree.extra)tree.tree.removeFromParent()
      this.trees.delete(key)
      this.dirty()
    }
    for(const [key,patch] of this.scars)if(!this.used.has(key)){
      patch.dispose();this.scars.delete(key)
    }
    if(sources.length&&!this.plumes){
      this.plumes=new IncidentPlumes(this.dirty)
      this.layer.add(this.plumes.layer)
    }
    this.plumes?.sync(sources,wind,time)
  }

  step(time:number,animate:boolean){
    if(!this.layer.visible)return
    const phase=this.preview?4.75:animate?time:this.frame?.time??time
    this.structures.step(phase)
    this.plumes?.step(this.preview?time+4.75:phase,!this.preview&&animate)
  }

  dispose(){
    this.abort.abort();this.frame=undefined
    this.structures.dispose();this.plumes?.dispose()
    this.scars.forEach(item=>item.dispose());this.scars.clear()
    this.trees.forEach(item=>item.char.restore());this.trees.clear()
    if(this.spare)releaseAsset(this.spare)
    this.layer.removeFromParent()
  }
}
