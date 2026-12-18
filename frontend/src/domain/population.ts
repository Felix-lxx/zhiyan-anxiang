export interface ResidentPlacement {
  building_id:string; floor:number; room_key?:string|null; age:number
  lives_alone:boolean; mobility:boolean; direct_contact:boolean; sleeping:boolean
}

export interface PopulationProfile {
  mobility_count:number;direct_contact_count:number;sleeping_count:number
  awake_preparation_seconds:number;sleeping_preparation_seconds:number
  walking_speed:number;mobility_walking_speed:number
  placed_members?: ResidentPlacement[]
}

export function defaultPopulationProfile(total:number):PopulationProfile {
  const n=Math.max(1,Math.floor(total||1))
  return {mobility_count:1,direct_contact_count:Math.max(1,Math.floor(n/5)),sleeping_count:Math.max(1,Math.floor(n/3)),
    awake_preparation_seconds:8,sleeping_preparation_seconds:25,walking_speed:1.25,mobility_walking_speed:.65}
}

export function populationIssue(value:PopulationProfile|null,total:number):string {
  if(!value)return ''
  const placed=value.placed_members??[]
  if(placed.length>total||placed.length>100)return '指定成员不能超过居民总数或 100 人。'
  if(placed.some(member=>!member.building_id||member.room_key===''||!Number.isInteger(member.floor)||member.floor<1||member.floor>20
    ||!Number.isInteger(member.age)||member.age<1||member.age>120))return '请核对指定成员的楼栋、楼层、房间和年龄。'
  for (const [count, flag] of [['mobility_count','mobility'],['direct_contact_count','direct_contact'],['sleeping_count','sleeping']] as const) {
    const fixed=placed.filter(member=>member[flag]).length
    if(value[count]<fixed||value[count]>fixed+total-placed.length)return '指定成员与需求总数不一致，请核对总数。'
  }
  for(const key of ['mobility_count','direct_contact_count','sleeping_count'] as const){
    if(!Number.isInteger(value[key])||value[key]<0||value[key]>total)return '每项需求人数须为0至参演总人数之间的整数，三项允许重叠。'
  }
  if(!Number.isInteger(value.awake_preparation_seconds)||value.awake_preparation_seconds<0||value.awake_preparation_seconds>120
    ||!Number.isInteger(value.sleeping_preparation_seconds)||value.sleeping_preparation_seconds<0||value.sleeping_preparation_seconds>180)return '准备时间须为有效整数：清醒0–120秒，熟睡0–180秒。'
  if(value.sleeping_preparation_seconds<value.awake_preparation_seconds)return '熟睡准备时间不能短于清醒准备时间。'
  if(!Number.isFinite(value.walking_speed)||value.walking_speed<.8||value.walking_speed>1.8
    ||!Number.isFinite(value.mobility_walking_speed)||value.mobility_walking_speed<.3||value.mobility_walking_speed>1.2)return '请核对基础步速：自主行动0.8–1.8，需协助行动0.3–1.2米/秒。'
  return value.mobility_walking_speed>value.walking_speed?'需协助行动的基础步速不能高于自主行动步速。':''
}
