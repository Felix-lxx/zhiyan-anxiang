// Run with a Vite server for the handbook. To pack just the Blender
// turntables after render-case-icons.py, run with --icons (no server required).
import {readFile,writeFile} from 'node:fs/promises'

const {chromium}=await import(process.env.PLAYWRIGHT_MODULE || 'playwright')
const browser=await chromium.launch({
  executablePath:process.env.QA_BROWSER_PATH,
  args:['--enable-unsafe-swiftshader'],
})
async function save(name,encoded){
  if(!encoded.startsWith('data:image/webp;base64,'))throw Error('WebP encoding failed')
  const file=new URL('../public/assets/exhibits/'+name+'.webp',import.meta.url)
  const buffer=Buffer.from(encoded.split(',')[1],'base64')
  await writeFile(file,buffer)
  console.log(name,buffer.length,'bytes')
}

async function turntables(page){
  for(const kind of ['charging','kitchen','patrol']){
    const frames=await Promise.all(Array.from({length:16},async (_,i)=>{
      const file=kind+'/'+String(i).padStart(2,'0')+'.png'
      const bytes=await readFile(new URL('../../output/case-turntables/'+file,import.meta.url))
      return 'data:image/png;base64,'+bytes.toString('base64')
    }))
    const result=await page.evaluate(async frames=>{
      const canvas=document.createElement('canvas')
      const w=256,h=166
      canvas.width=w*frames.length
      canvas.height=h
      const ctx=canvas.getContext('2d')
      ctx.imageSmoothingQuality='high'
      for(const [index,src] of frames.entries()){
        const image=new Image()
        image.src=src
        await image.decode()
        const scale=Math.min(w/image.naturalWidth,h/image.naturalHeight)
        const width=image.naturalWidth*scale
        ctx.drawImage(image,w*index+(w-width)/2,0,width,image.naturalHeight*scale)
      }
      return canvas.toDataURL('image/webp',.915)
    },frames)
    await save(kind,result)
  }
}

async function handbook(page){
  await page.route('**/render-exhibit.html', route=>route.fulfill({
    contentType:'text/html',
    body:'<!doctype html><style>body{margin:0}canvas{display:block;width:100vw;height:100vh}</style><canvas></canvas>',
  }))
  await page.goto((process.env.QA_BASE_URL || 'http://127.0.0.1:5173')+'/render-exhibit.html')
  const poster=await page.evaluate(async()=>{
    const {mountExhibit}=await import('/src/three/exhibits/viewport.ts')
    const {exhibit}=await import('/src/three/exhibits/catalog.ts')
    const {model,view}=exhibit('handbook')
    const canvas=document.querySelector('canvas')
    if(!canvas.getContext('webgl2',{alpha:true,antialias:true}))throw Error('WebGL 2 is required for rendering')
    let stage
    try {
      return await new Promise((resolve,reject)=>{
        const timeout=setTimeout(()=>reject(Error('The exhibit did not render')),15000)
        stage=mountExhibit(canvas,model,view,()=>{
          clearTimeout(timeout)
          resolve(canvas.toDataURL('image/webp',.967))
        },()=>{},new Set())
      })
    } finally {
      stage?.dispose()
    }
  })
  await save('handbook',poster)
}

try {
  const page=await browser.newPage({viewport:{width:1440,height:896}, reducedMotion:'reduce'})
  if(process.argv.includes('--icons'))await turntables(page)
  else await handbook(page)
}finally{
  await browser.close()
}
