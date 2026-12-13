import * as THREE from 'three'
import type { IndoorState } from '../domain/indoor'
import { cutFloor, stairOpenings, furnitureFits, doorPortal, doorWallPanels, fireRoomSelection, type Passage } from './indoorGeometry'
import { BlenderLibrary } from './blenderAssets'
import { kitchenFinish, backsplash } from './kitchenFinish'
import { arrangeKitchen, planKitchen } from './kitchenLayout'
import { kitchenWindowWall } from './interiorArchitecture'
import { createGasValve, type GasValveVisual } from './gasValve'
import { renderedDoorways } from './interiorDoorways'
import { ResidentialDoor } from './residentialDoor'
import { IndoorSmoke } from './indoorSmoke'
import { IndoorZoneSign } from './indoorZoneSign'
import { SceneMaterials } from './sceneMaterials'
import { createResidentialEntry } from './residentialEntry'

/** Rooms load by floor; all solids respect the frozen walking paths. */
export class IndoorFireVisuals {
  readonly group = new THREE.Group()
  private floors = new Map<number, THREE.Group>()
  private volumes = new Map<string, IndoorSmoke>()
  private cutawayWalls:Array<{object:THREE.Object3D;center:THREE.Vector3;normalX:number;normalZ:number;low?:THREE.Object3D}> = []
  private labels = new Set<THREE.Sprite>()
  private roomSigns = new Map<string,IndoorZoneSign>()
  private doors = new Map<string, ResidentialDoor>()
  private doorFrames = new Map<string, THREE.Group>()
  private valves = new Map<string, GasValveVisual>()
  private materials: SceneMaterials
  private library: BlenderLibrary
  private roomObjects = new Map<string, THREE.Group>()
  private riskMarkers = new Map<string, THREE.Mesh<THREE.RingGeometry, THREE.MeshBasicMaterial>>()
  private finishes = new Map<string,THREE.MeshStandardMaterial>()
  private details = new Map<string, THREE.Object3D[]>()
  private selectedRoom:string|null=null
  constructor(private initial: IndoorState, private point: (x: number, y: number, height: number) => THREE.Vector3,
    private register: (object: THREE.Object3D, data: Record<string, unknown>) => void, private passages: Passage[] = [],
    changed: () => void = () => {}) {
    this.materials = new SceneMaterials(changed)
    this.library = new BlenderLibrary(changed, name=>console.warn('无法加载厨房模型',name))
  }

  setQuality(quality: 'low' | 'medium' | 'high') {
    this.materials.setQuality(quality)
  }

  selectRoom(id:string|null){
    this.selectedRoom=id
    for(const [key,marker] of this.riskMarkers)marker.scale.setScalar(key===id?1.35:1)
  }

  private buildFloor(floor: number) {
    const layer = new THREE.Group(); this.group.add(layer); this.floors.set(floor, layer)
    const box = (parent: THREE.Group, w: number, h: number, d: number, color: number, x: number, y: number, z: number) => {
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshStandardMaterial({ color, roughness: .85 }))
      mesh.position.set(x, y, z); mesh.castShadow = true; mesh.receiveShadow = true; parent.add(mesh); return mesh
    }
    const zones=this.initial.zones.filter(zone => zone.floor === floor)
    const rooms=zones.filter(zone=>zone.kind==='room').sort((a,b)=>a.x-b.x)
    for (const zone of zones) {
      const smoke = new IndoorSmoke(zone.width,zone.depth,floor*17+this.volumes.size)
      smoke.mesh.position.copy(this.point(zone.x,zone.y,zone.height));layer.add(smoke.mesh);this.volumes.set(zone.id,smoke)
      if (zone.kind === 'corridor') {
        // Portal smoke zones can sit entirely on the shared landing. Only tile it once.
        if(zones.some(other=>other.kind==='corridor' && other.width>zone.width &&
          Math.abs(other.x-zone.x)+zone.width/2<=other.width/2 &&
          Math.abs(other.y-zone.y)+zone.depth/2<=other.depth/2))continue
        const corridor = new THREE.Group(); corridor.position.copy(this.point(zone.x, zone.y, zone.height)); layer.add(corridor)
        for (const tile of cutFloor({x:zone.x,y:zone.y,width:zone.width,depth:zone.depth},stairOpenings(this.passages,zone.height))) {
          const slab=box(corridor,tile.width,.018,tile.depth,0xb9b7aa,tile.x-zone.x,-.009,tile.y-zone.y)
          slab.material.dispose(); slab.material=this.materials.kitchenSurface('floor',0xf5f2e8,tile.width/4.5,tile.depth/4.5)
        }
        continue
      }
      if(zone.kind==='entry_hall'){
        // Bridge the door reveal between the private entrance and its kitchen.
        const room=rooms.find(r=>Math.abs(r.x-zone.x)<.01 && Math.abs(r.width-zone.width)<.01)
        const gap=room?zone.y-zone.depth/2-(room.y+room.depth/2):0
        const span=gap>0 && gap<.25?{...zone,y:zone.y-gap/2,depth:zone.depth+gap}:zone
        const entrance=createResidentialEntry(span,this.passages,this.materials)
        entrance.group.position.copy(this.point(span.x,span.y,span.height));layer.add(entrance.group)
        for(const wall of entrance.walls){
          const low=box(entrance.group,.1,.45,span.depth,0xb49e80,wall.position.x,.225,0)
          this.cutawayWalls.push({object:wall,low,center:this.point(zone.x,zone.y,zone.height),normalX:Math.sign(wall.position.x),normalZ:0})
        }
        this.roomObjects.set(zone.id,entrance.group)
        this.register(entrance.group,{zoneId:zone.id,title:zone.name,type:'住户玄关',
          detail:'户内过渡空间；厨房门与入户门分别影响烟气和通行。',x:zone.x,y:zone.y})
        continue
      }
      if (zone.kind !== 'room') continue
      const cool = zone.id.endsWith(':west') || (!zone.id.endsWith(':east') && rooms.indexOf(zone)%2===0)
      const kitchen = new THREE.Group(); kitchen.position.copy(this.point(zone.x, zone.y, zone.height)); layer.add(kitchen)
      this.roomObjects.set(zone.id, kitchen)
      let floorSlab:THREE.Mesh|undefined
      for(const tile of cutFloor({x:zone.x,y:zone.y,width:zone.width,depth:zone.depth},stairOpenings(this.passages,zone.height))) {
        const slab=box(kitchen,tile.width,.015,tile.depth,0xc3bda9,tile.x-zone.x,-.0075,tile.y-zone.y)
        if(tile.width===zone.width && tile.depth===zone.depth) floorSlab=slab
        else {
          slab.material.dispose()
          slab.material=this.materials.surface('tile',cool?0x879e96:0xc2926c,tile.width/2.15,tile.depth/2.15)
        }
      }
      const back={x:zone.x,y:zone.y-zone.depth/2,width:zone.width,depth:.08}
      const windowWall=furnitureFits(back,zone.height,this.passages)
        ? kitchenWindowWall(zone.width,zone.depth,this.materials,cool) : undefined
      if(windowWall) kitchen.add(windowWall)
      for (const side of [-1,1]) {
        const x=zone.x+side*zone.width/2
        // Stop the partition at the walking envelope, rather than discarding
        // a whole wall because its last few centimetres meet the corridor.
        let span=zone.depth
        while(span>.45 && !furnitureFits({x,y:zone.y+(span-zone.depth)/2,width:.08,depth:span},zone.height,this.passages)) span-=.1
        if (span<=.45) continue
        const z=(span-zone.depth)/2
        const wall=box(kitchen,.085,2.45,span,0xd5d6cf,side*zone.width/2,1.225,z)
        wall.material.dispose()
        wall.material=this.materials.kitchenSurface('plaster',cool?0xc4d3c6:0xe8d2bd,1,1)
        const shared=rooms.some(other=>other!==zone && Math.abs(other.x-x)<other.width/2+.28)
        const rise=shared ? .96 : .45
        const low=box(kitchen,.1,rise,span,cool?0x73877c:0x957d64,side*zone.width/2,rise/2,z)
        low.add(box(kitchen,.115,.028,span,0x614b37,0,rise/2,0))
        this.cutawayWalls.push({object:wall,low,center:this.point(zone.x,zone.y,zone.height),normalX:side,normalZ:0})
        box(kitchen,.028,.10,span,0x574c3c,side*(zone.width/2-.055),.05,z)
      }
      // Small historical rooms may have no safe cabinet footprint. Keep their
      // selectable marker, never fill the residents' route with decorative furniture.
      const layout = this.initial.equipment_layouts?.find(item => item.room_id === zone.id)
      const counter = layout?.counter ?? { x: zone.x, y: zone.y - zone.depth * .38, width: zone.width * .82, depth: zone.depth * .2 }
      if ((!this.initial.equipment_layout_version || layout) && furnitureFits(counter, zone.height, this.passages)) {
        const plan=planKitchen(zone,layout,this.passages,cool)
        if (plan.length) this.library.attach('stove',kitchen,model=>{
          const details=arrangeKitchen(model,plan,cool)
          this.details.set(zone.id,details)
          if (floorSlab) {
            const key=JSON.stringify([cool,zone.width,zone.depth,plan])
            let finish=this.finishes.get(key)
            if (!finish) {
              finish=kitchenFinish(zone.width,zone.depth,cool,model)
              this.finishes.set(key,finish)
            }
            if (floorSlab.material instanceof THREE.Material) floorSlab.material.dispose()
            floorSlab.material=finish
          }
          if (windowWall && model.getObjectByName('window')) {
            for (const piece of windowWall.children) {
              if (/^window-(frame|seal|latch|glass)$/.test(piece.name)) piece.visible=false
            }
          }
          const sink=plan.find(item=>item.name==='sink')
          if (sink) {
            const [x,,z]=sink.position, [sx,sy,sz]=sink.scale
            // The last 56 cm of the sink top rested on the perpendicular return in Blender.
            box(model,.56*sx,.79*sy,.53*sz,cool?0x467468:0x754531,x+1.4*sx,.395*sy,z+.29*sz).castShadow=false
          }
        })
      }
      if (windowWall) {
        const tiles=backsplash(zone.width,zone.depth,cool,this.materials.kitchenSurface('tile',cool?0xb2ccc3:0xffe6cc,.53,.42))
        kitchen.add(tiles)
        const light=new THREE.Mesh(new THREE.BoxGeometry(.46,.05,.06),new THREE.MeshBasicMaterial({color:0xffe6b7}))
        light.name='wall-mounted-kitchen-light'
        light.position.set(-zone.width*.12,2.29,-zone.depth/2+.07)
        kitchen.add(light)
      }
      const marker = new THREE.Mesh(new THREE.RingGeometry(.35, .43, 24), new THREE.MeshBasicMaterial({ color: 0xc5cbb8, side: THREE.DoubleSide }))
      marker.rotation.x = -Math.PI / 2; marker.position.y = .015; kitchen.add(marker)
      this.riskMarkers.set(zone.id, marker)
      const sign=new IndoorZoneSign(zone.width),label=sign.sprite
      // Keep the entire annotation above the 2.45 m wall, not intersecting it.
      label.position.set(0,2.53+label.scale.y/2,-zone.depth*.3);kitchen.add(label);this.labels.add(label);this.roomSigns.set(zone.id,sign)
      this.register(kitchen, { zoneId:zone.id, title: zone.name, type: '厨房房间', detail: '房门、人员路径与分区烟气使用同一空间节点。',
        fireRoom: fireRoomSelection(zone), x: zone.x, y: zone.y })
      if (layout?.gas_valve && furnitureFits(counter, zone.height, this.passages)) {
        const device=layout.gas_valve,hardware=createGasValve(counter.depth),valve=hardware.group
        valve.position.copy(this.point(device.position.x,device.position.y,device.position.height));layer.add(valve)
        this.valves.set(device.id,hardware)
        this.register(valve,{title:device.label,type:'燃气阀',action:'indoor-device',deviceId:device.id,
          detail:'打开 · 尚未收到有效关闭处置记录。点击进入处置任务。',x:device.position.x,y:device.position.y,
          fireRoom:fireRoomSelection(zone)})
      }
    }
    const floorDoors=this.initial.doors.filter(door=>door.floor===floor)
    for (const door of renderedDoorways(floorDoors,this.initial.dwellings)) {
      const room = this.initial.zones.find(zone => zone.id === door.room_id)
      const passage = this.passages.find(edge => edge.id === door.id)
      const hall = passage?.end ?? this.initial.zones.find(zone => zone.kind === 'corridor' && zone.floor === floor)
      if (!room || !hall) continue
      const legacy = doorPortal(room, hall, passage?.width_meters ?? .9)
      const opening = door.portal ? {...legacy, x:door.portal.x, y:door.portal.y,
        width:door.portal.width, rotation:Math.atan2(door.portal.normal_x,door.portal.normal_y),
        hingeX:-door.portal.width/2-.04} : legacy
      const width = opening.width
      for (const panel of doorWallPanels(room, opening)) {
        const fullHeight=furnitureFits(panel,room.height,this.passages)
        if (!fullHeight && room.kind!=='room') continue
        // A corridor can overlap a historic room outline. Keep the sill at
        // the portal itself, and use a flush floor strip on a crossing path.
        const sillHeight=fullHeight || furnitureFits(panel,room.height,this.passages,true) ? .52 : .012
        const low=box(layer,panel.width,sillHeight,panel.depth+.04,0xb49e80,0,0,0)
        low.position.copy(this.point(panel.x,panel.y,room.height));low.position.y+=sillHeight/2
        const lip=box(layer,panel.width+.01,.025,panel.depth+.075,0x69503b,0,sillHeight/2+.0125,0)
        low.add(lip)
        if (!fullHeight) continue
        const wall=box(layer,panel.width,2.45,panel.depth,0xc9c9bb,0,0,0)
        wall.position.copy(this.point(panel.x,panel.y,room.height)); wall.position.y+=1.225
        const cap=box(layer,panel.width+.015,.035,panel.depth+.015,0xe0dac9,0,0,0)
        cap.position.copy(this.point(panel.x,panel.y,room.height));cap.position.y+=2.4675
        const center=this.point(room.x,room.y,room.height)
        for(const object of [wall,cap])this.cutawayWalls.push({object,low:object===wall?low:undefined,center,normalX:Math.sin(opening.rotation),normalZ:Math.cos(opening.rotation)})
      }
      const visual=new ResidentialDoor(width,door.portal?.clearance_radius??0,door.portal?.wall_depth??.22,this.materials,door.kind==='apartment_entry')
      const frame=visual.frame;frame.position.copy(this.point(opening.x,opening.y,room.height));frame.rotation.y=opening.rotation;layer.add(frame)
      this.doors.set(door.id,visual);this.doorFrames.set(door.id,frame)
      this.register(frame, {title:door.label,type:'可操作房门',action:'indoor-door',doorId:door.id,detail:'点击查看本扇房门、占用人员与通行条件。',x:opening.x,y:opening.y})
    }
  }

  update(state: IndoorState, floor?: number) {
    const selected = floor ?? state.zones.find(zone => zone.id === state.source_zone_id)?.floor ?? 1
    if (!this.floors.has(selected)) this.buildFloor(selected)
    for (const [level, group] of this.floors) group.visible = level === selected
    const doorsByRoom=new Map(state.doors.map(door=>[door.room_id,door]))
    for (const zone of state.zones) {
      this.roomSigns.get(zone.id)?.update(zone,doorsByRoom.get(zone.id),zone.id===state.source_zone_id)
      this.volumes.get(zone.id)?.update(zone.smoke_density,zone.temperature)
      const marker = this.riskMarkers.get(zone.id)
      if (marker) marker.material.color.setHex(zone.id === state.source_zone_id ? 0xf06a43 : zone.smoke_density > .3 ? 0xe6b865 : 0x6dc6ad)
      if (marker) marker.scale.setScalar(zone.id===this.selectedRoom?1.35:1)
      const room = this.roomObjects.get(zone.id)
      if (room?.userData.selection) room.userData.selection.detail = `${zone.id === state.source_zone_id ? '本场起火房间 · ' : ''}烟气 ${Math.round(zone.smoke_density * 100)}% · ${zone.temperature} ℃ · 可见度指数 ${zone.visibility}%`
    }
    for (const door of state.doors) {
      this.doors.get(door.id)?.setOpen(door.state==='open')
      this.doors.get(door.id)?.setOccupied(door.can_close===false||Boolean(door.occupants?.length))
      const frame=this.doorFrames.get(door.id)
      if(frame?.userData.selection)frame.userData.selection.detail=door.state==='closed'?'房门关闭，当前通道不可通行。':door.can_close===false?`${door.occupants?.length??0} 人仍在房内或通过房门，暂不能关闭。`:'房门打开，人员可通行。点击查看门控与占用情况。'
    }
    for (const device of state.devices??[]) {
      const valve=this.valves.get(device.id)
      if(!valve)continue
      const closed=device.state==='closed'
      valve.setClosed(closed)
      if(valve.group.userData.selection)valve.group.userData.selection.detail=closed?'关闭 · 查看动作报告与任务核验记录。':'打开 · 尚未收到有效关闭处置记录。点击进入处置任务。'
    }
  }

  step(seconds:number,camera:THREE.Camera,quality=1,detailed=false,delta=0,animate=false){
    for(const door of this.doors.values())door.step(delta,animate)
    for(const valve of this.valves.values())valve.step(delta,animate)
    for(const label of this.labels)label.visible=!detailed
    for(const [id,objects] of this.details) {
      const visible=detailed && id===this.selectedRoom && quality>.5
      for(const object of objects)object.visible=visible
    }
    for(const [id,marker] of this.riskMarkers)marker.visible=!detailed && (id===this.selectedRoom || !this.details.has(id))
    for(const smoke of this.volumes.values())if(smoke.mesh.parent?.visible)smoke.step(seconds,quality)
    for(const wall of this.cutawayWalls){
      wall.object.visible=!(camera.position.y>wall.center.y+2.5&&(camera.position.x-wall.center.x)*wall.normalX+(camera.position.z-wall.center.z)*wall.normalZ>.4)
      if(wall.low)wall.low.visible=!wall.object.visible
    }
  }

  settleTransitions(){for(const door of this.doors.values())door.step(0,false);for(const valve of this.valves.values())valve.step(0,false)}

  dispose() {
    this.finishes.forEach(m=>{m.map?.dispose();m.dispose()})
    this.finishes.clear()
    this.library.dispose()
    this.materials.dispose()
  }
}
