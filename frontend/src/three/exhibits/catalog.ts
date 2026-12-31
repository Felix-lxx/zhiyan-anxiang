import { fieldBook } from './fieldBook'
export type ExhibitKind = 'handbook'
export function exhibit(kind:ExhibitKind) {
  switch(kind){
    case 'handbook': return {model:fieldBook(),view:{height:6.22,width:10,center:1.04,tilt:.56,turn:-.28}}
  }
}
