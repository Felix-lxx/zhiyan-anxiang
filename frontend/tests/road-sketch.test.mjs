import { test } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import ts from 'typescript'

const source = fs.readFileSync(new URL('../src/domain/road-sketch.ts', import.meta.url), 'utf8')
const code = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } }).outputText
const load = (prefix = '') => import('data:text/javascript;base64,' + Buffer.from(prefix + code).toString('base64'))
const { distance, moveJunction, placeJunction, projectPoint, shortestPath, simplifyStroke, sketchRoad, snapRoadPoint } = await load()
const p = (x, y) => ({ x, y })
const node = (id, x, y) => ({ id, name: '路口 ' + id, x, y, is_exit: false })
const road = { name: '新路', width_meters: 4, status: 'open' }
const edge = (start, end, changes = {}) => ({
  id: start + end, start_node_id: start, end_node_id: end, ...road, ...changes,
})
const empty = () => ({ nodes: [], edges: [] })
const street = (changes = {}) => ({
  nodes: [node('a', 10, 10), node('b', 20, 10)],
  edges: [edge('a', 'b', changes)],
})
const at = (graph, x, y) => graph.nodes.find(n => distance(n, p(x, y)) < 1e-4)
const path = (...args) => shortestPath(...args).map(n => n.id)
const degree = (graph, id) => graph.edges.filter(e => e.start_node_id === id || e.end_node_id === id).length

function checkGraph(graph) {
  const nodes = new Map(graph.nodes.map(n => [n.id, n]))
  const links = new Set()
  assert.equal(nodes.size, graph.nodes.length)
  assert.equal(new Set(graph.edges.map(e => e.id)).size, graph.edges.length)
  for (const n of nodes.values()) assert.ok(degree(graph, n.id) > 0, 'disconnected node ' + n.name)
  for (const { start_node_id: a, end_node_id: b } of graph.edges) {
    assert.ok(nodes.has(a) && nodes.has(b))
    assert.ok(distance(nodes.get(a), nodes.get(b)) >= 1e-6)
    links.add([a, b].sort().join('/'))
  }
  assert.equal(links.size, graph.edges.length)
}

test('zero snap radius retains exact coordinates, freehand points use the grid, and a near endpoint wins over a tiny split', () => {
  const g = street()
  const precise = p(18.372, 34.827)
  assert.deepEqual(snapRoadPoint(g, precise, 0), precise)
  assert.deepEqual(snapRoadPoint(g, precise), p(18.5, 35))
  assert.deepEqual(snapRoadPoint(g, p(15.2, 11)), p(15.2, 10))
  assert.equal(placeJunction(g, p(10.35, 11.79)).id, 'a')
  assert.deepEqual(g, street())
})

test('inserting a bend on a diagonal preserves its traffic and original segment ID', () => {
  const changes = { name: '东门支路', width_meters: 3.45, status: 'blocked' }
  const g = street(changes)
  g.nodes[1].y = 15
  const foot = projectPoint(p(12.5, 14), ...g.nodes)
  const bend = placeJunction(g, foot, .001)
  assert.deepEqual(p(bend.x, bend.y), foot)
  assert.equal(g.edges[0].id, 'ab')
  assert.equal(g.edges[0].end_node_id, bend.id)
  assert.equal(g.edges[1].start_node_id, bend.id)
  for (const { name, width_meters, status } of g.edges) assert.deepEqual({ name, width_meters, status }, changes)
  assert.deepEqual(path(g, 'a', 'b'), [])
  assert.equal(placeJunction(g, foot).id, bend.id)
  checkGraph(g)
})

test('moving an exit to a precise point keeps both incident street IDs and does not strand the original node', () => {
  const g = street({ status: 'restricted', width_meters: 3.25 })
  g.nodes[0].is_exit = true
  g.nodes.push(node('c', 10, 22))
  g.edges.push(edge('c', 'a', { name: '联络道' }))
  const initial = structuredClone(g)
  const end = p(4.125, 8.375)
  const next = moveJunction(g, 'a', end)
  assert.deepEqual(g, initial)
  assert.deepEqual(next.nodes, [{ ...g.nodes[0], ...end }, ...g.nodes.slice(1)])
  assert.deepEqual(next.edges, g.edges)
  assert.deepEqual(path(next, 'c', 'b'), ['c', 'a', 'b'])
  assert.throws(() => moveJunction(g, 'a', p(20.2, 10)), /过近/)
  checkGraph(next)
})

test('moving a node over a crossing road creates a shared junction with four usable directions', () => {
  const g = street()
  g.nodes.push(node('c', 15, 5), node('d', 15, 8))
  g.edges.push(edge('c', 'd', { width_meters: 3.8 }))
  const next = moveJunction(g, 'd', p(15, 15))
  const joint = at(next, 15, 10)
  assert.equal(degree(next, joint.id), 4)
  assert.deepEqual(path(next, 'a', 'd'), ['a', joint.id, 'd'])
  assert.equal(next.edges.filter(e => e.width_meters === 3.8).length, 2)
  assert.ok(next.edges.some(e => e.id === 'cd'))
  checkGraph(next)
})

test('a dragged node just beside another road snaps into a T without leaving a tiny orphan spur', () => {
  const g = street()
  g.nodes.push(node('c', 15, 5), node('d', 15, 8))
  g.edges.push(edge('c', 'd'))
  const next = moveJunction(g, 'd', p(15.25, 10.15))
  assert.equal(at(next, 15.25, 10).id, 'd')
  assert.equal(degree(next, 'd'), 3)
  assert.equal(next.nodes.length, 4)
  assert.deepEqual(path(next, 'a', 'c'), ['a', 'd', 'c'])
  checkGraph(next)
})

test('moving a branch partly on top of another road is rejected without losing either incident ID', () => {
  const g = street()
  g.nodes.push(node('c', 10, 18))
  g.edges.push(edge('a', 'c', { status: 'blocked' }))
  const initial = structuredClone(g)
  assert.throws(() => moveJunction(g, 'c', p(25, 10)), /重叠/)
  assert.deepEqual(g, initial)
})

test('brush joins a T, reuses each crossing from either direction and never duplicates an existing road', () => {
  const g = street({ status: 'restricted' })
  const first = sketchRoad(g, [p(15, 2), p(15, 9.2)], road)
  const joint = first.last
  assert.equal(degree(first.graph, joint.id), 3)
  const second = sketchRoad(first.graph, [p(15, 18), p(15, 2)], road)
  assert.equal(degree(second.graph, joint.id), 4)
  assert.equal(second.added, 1)
  assert.equal(second.graph.edges.filter(e => e.status === 'restricted').length, 2)
  assert.throws(() => sketchRoad(second.graph, [p(15, 2), p(15, 18)], road), /已有道路/)
  assert.deepEqual(g, street({ status: 'restricted' }))
  checkGraph(second.graph)
})

test('retracing a closed street through legacy loose nodes only adds the extension, never an open bypass', () => {
  for (const reverse of [false, true]) {
    const g = street({ status: 'blocked' })
    g.nodes.push(node('c', 13, 10), node('d', 17, 10))
    const points = [p(10, 10), p(25, 10)]
    const { graph, added } = sketchRoad(g, reverse ? points.reverse() : points, road)
    assert.equal(added, 1)
    assert.equal(graph.edges.filter(e => e.status === 'blocked').length, 3)
    assert.deepEqual(path(graph, 'a', at(graph, 25, 10).id), [])
    assert.equal(graph.edges.find(e => e.id === 'ab').end_node_id, 'c')
    checkGraph(graph)
  }
})

test('a crossing beside an existing bend goes through it and leaves original geometry unchanged', () => {
  const g = street()
  g.nodes[0].x = 9.8
  const { graph } = sketchRoad(g, [p(10, 4), p(10, 16)], road)
  assert.equal(graph.nodes.length, 4)
  assert.equal(degree(graph, 'a'), 3)
  assert.deepEqual(graph.edges[0], g.edges[0])
  assert.deepEqual(path(graph, at(graph, 10, 4).id, 'b').slice(1), ['a', 'b'])
  checkGraph(graph)
})

test('brushing along a blocked lane with a slight pointer offset cannot bypass the closure', () => {
  const g = street({ status: 'blocked' })
  for (const n of g.nodes) n.y = 10.2
  const { graph, added } = sketchRoad(g, [p(2, 10), p(28, 10)], road)
  assert.equal(added, 2)
  assert.deepEqual(path(graph, at(graph, 2, 10).id, at(graph, 28, 10).id), [])
  assert.deepEqual(graph.edges[0], g.edges[0])
  checkGraph(graph)
})

test('a continuous self-crossing stroke connects its own crossing and drops redundant pointer samples', () => {
  const stroke = [p(4, 4), p(7, 7.1), p(14, 14), p(8, 14), p(4, 14), p(14, 4), p(4, 4)]
  const reduced = simplifyStroke(stroke)
  assert.deepEqual(reduced, [stroke[0], stroke[2], stroke[4], stroke[5], stroke[6]])
  const { graph, last } = sketchRoad(empty(), reduced, road)
  assert.equal(last.id, at(graph, 4, 4).id)
  assert.equal(degree(graph, at(graph, 9, 9).id), 4)
  checkGraph(graph)
})

test('long strokes expose access nodes and later brushes snap to the same access IDs', () => {
  const first = sketchRoad(empty(), [p(5, 50), p(95, 50)], road)
  assert.equal(first.added, 6)
  const second = sketchRoad(first.graph, [p(50, 10), p(50, 90)], road)
  assert.equal(degree(second.graph, at(first.graph, 50, 50).id), 4)
  assert.ok(path(second.graph, first.last.id, second.last.id).length > 2)
  assert.equal(degree(first.graph, at(first.graph, 50, 50).id), 2)
  checkGraph(second.graph)
})

test('routing follows weighted streets, takes a detour around live closures and returns no path if cut off', () => {
  const g = street({ status: 'blocked' })
  g.nodes.push(node('c', 15, 30), node('d', 13, 11), node('e', 17, 11))
  g.edges.push(edge('a', 'c'), edge('b', 'c'), edge('a', 'd'), edge('e', 'd', { status: 'restricted' }), edge('e', 'b'))
  assert.deepEqual(path(g, 'a', 'b'), ['a', 'd', 'e', 'b'])
  assert.deepEqual(path(g, 'a', 'b', new Set(['ed'])), ['a', 'c', 'b'])
  assert.deepEqual(path(g, 'a', 'b', new Set(['ed', 'ac'])), [])
  assert.deepEqual(path(g, 'missing', 'b'), [])
  assert.deepEqual(path(g, 'b', 'b'), ['b'])
  g.nodes = g.nodes.filter(n => n.id !== 'c')
  assert.deepEqual(path(g, 'a', 'b', new Set(['ed'])), [])
})

test('a non-secure classroom origin can still generate the UUID4 identifiers the edit API expects', async () => {
  const http = await load('const crypto = { getRandomValues: bytes => globalThis.crypto.getRandomValues(bytes) };\n')
  const { graph } = http.sketchRoad(empty(), [p(10, 10), p(20, 20)], road)
  for (const { id } of [...graph.nodes, ...graph.edges])
    assert.match(id, /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/)
  checkGraph(graph)
})
