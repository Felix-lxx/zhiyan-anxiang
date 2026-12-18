import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile, readdir } from 'node:fs/promises'
import { setImmediate } from 'node:timers/promises'
import ts from 'typescript'
import * as THREE from 'three'

async function load(module) {
  const source = await readFile(new URL(`../src/three/${module}.ts`, import.meta.url), 'utf8')
  const compiled = ts.transpileModule(source, {
    compilerOptions: {target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext},
  }).outputText
  const code = compiled.replaceAll('import.meta.env.BASE_URL', "'/'")
    .replace(/['"](three(?:\/examples\/[^'"]+)?)['"]/g, (_, path) => JSON.stringify(import.meta.resolve(path)))
  return import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'))
}

const { BlenderLibrary, loadBlenderAsset } = await load('blenderAssets')
const { fitSiteAsset } = await load('siteAssetFit')

test('all shipped Blender GLBs contain renderable meshes and no external dependencies', async () => {
  const dir = new URL('../public/assets/blender/', import.meta.url)
  const names = (await readdir(dir)).filter(name => name.endsWith('.glb')).sort()
  assert.deepEqual(names, 'ambulance bench block1 block2 block4 block5 canopy car court gatenorth gatesouth hydrant kitchen lamp patrol shed shrub stove tree truck'.split(' ').map(name => name + '.glb'))
  for (const name of names) {
    const data = await readFile(new URL(name, dir))
    assert.equal(data.toString('ascii', 0, 4), 'glTF', name)
    assert.equal(data.readUInt32LE(4), 2)
    assert.equal(data.readUInt32LE(8), data.length)
    const json = JSON.parse(data.toString('utf8', 20, 20 + data.readUInt32LE(12)).trim())
    assert.ok(json.meshes?.length > 0, name)
    if (name === 'stove.glb') {
      const modules = json.scenes[0].nodes.map(i => json.nodes[i].name)
      for (const key of ['burner','hood','kettle','upper','sink','window','fridge','dresser','prints','dining']) {
        assert.ok(modules.includes(key), key)
      }
      const batches = json.meshes.flatMap(mesh => mesh.primitives)
      const triangles = batches.reduce((sum,p) => sum + json.accessors[p.indices].count / 3, 0)
      assert.ok(data.length < 1024 * 1024 && batches.length <= 28 && triangles < 55000)
    }
    for (const item of [...json.buffers ?? [], ...json.images ?? []]) {
      assert.ok(!item.uri || item.uri.startsWith('data:'), `${name} needs external ${item.uri}`)
    }
  }
})

test('failed stove load can retry and successful concurrent placements share one download', async t => {
  const gltf = {asset: {version: '2.0'}, scenes: [{nodes: [0]}], nodes: [{name: 'wok'}], scene: 0}
  let requests = 0
  t.mock.method(globalThis, 'fetch', async url => {
    assert.equal(url, '/assets/blender/stove.glb')
    return ++requests === 1 ? new Response('', {status: 503}) : Response.json(gltf)
  })
  const parent = new THREE.Group()
  const results = []
  const lib = new BlenderLibrary(() => results.shift()(true), () => results.shift()(false))
  t.after(() => lib.dispose())
  function place() {
    return new Promise(resolve => {
      results.push(resolve)
      lib.attach('stove', parent, () => {})
    })
  }
  assert.equal(await place(), false)
  assert.deepEqual(await Promise.all([place(), place()]), [true, true])
  assert.equal(parent.children.length, 2)
  const [a, b] = parent.children
  assert.ok(a.getObjectByName('wok'))
  assert.notEqual(a.getObjectByName('wok'), b.getObjectByName('wok'))
  await assert.rejects(loadBlenderAsset('../remote', new AbortController().signal))
  assert.equal(requests, 2)
})

test('closing a kitchen cancels unfinished downloads and keeps late results detached', async t => {
  const fetch = t.mock.method(globalThis, 'fetch', (_url, {signal}) => new Promise((_resolve, reject) => {
    signal.addEventListener('abort', () => reject(signal.reason), {once: true})
  }))
  let updates = 0
  const parent = new THREE.Group()
  const lib = new BlenderLibrary(() => updates++, () => updates++)
  lib.attach('kitchen', parent, () => {})
  lib.dispose()
  lib.attach('stove', parent, () => {})
  await setImmediate()
  assert.equal(fetch.mock.callCount(), 1)
  assert.equal(fetch.mock.calls[0].arguments[1].signal.aborted, true)
  assert.equal(parent.children.length, 0)
  assert.equal(updates, 0)
})

test('authored translation, rotation and non-uniform scale keep fitted models grounded and centred', () => {
  const source = new THREE.Group()
  source.position.set(4, 2, -3)
  source.rotation.y = .4
  source.scale.set(1.4, 1.2, .8)
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(1, 1, .6), new THREE.MeshStandardMaterial())
  mesh.position.set(.2, .5, -.1)
  source.add(mesh)
  source.updateMatrixWorld(true)
  const before = new THREE.Box3().setFromObject(source), matrix = source.matrix.clone()
  const dimensions = before.getSize(new THREE.Vector3()), scale = Math.min(1/dimensions.x, .9/dimensions.y, .6/dimensions.z)
  const fitted = fitSiteAsset(source, 1, .6, .9)
  const box = new THREE.Box3().setFromObject(fitted), size = box.getSize(new THREE.Vector3())
  assert.ok(Math.abs(box.min.y) < 1e-7)
  assert.ok(Math.abs(box.min.x + box.max.x) < 1e-7 && Math.abs(box.min.z + box.max.z) < 1e-7)
  assert.ok(size.x <= 1 + 1e-7 && size.y <= .9 + 1e-7 && size.z <= .6 + 1e-7)
  assert.ok(Math.abs(size.y - dimensions.y * scale) < 1e-7)
  assert.ok(source.matrix.equals(matrix), 'Shared source remains unchanged')
  assert.throws(() => fitSiteAsset(source, NaN, .6, .9))
})
