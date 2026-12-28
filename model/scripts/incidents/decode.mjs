// Unpack only the indexed geometry of the residential web assets. The source
// GLB and its texture names and UV transforms remain the authority in Three.
import { readFileSync, writeFileSync } from 'node:fs'
import { MeshoptDecoder } from '../../../frontend/node_modules/three/examples/jsm/libs/meshopt_decoder.module.js'

const [, , source, target] = process.argv
const data = readFileSync(source)
const end = 20 + data.readUInt32LE(12)
const document = JSON.parse(data.toString('utf8', 20, end))
const output = new Uint8Array(document.buffers[1].byteLength)
await MeshoptDecoder.ready
for (const view of document.bufferViews) {
  const ext = view.extensions?.EXT_meshopt_compression
  if (!ext) continue
  const offset = end + 8 + ext.byteOffset
  MeshoptDecoder.decodeGltfBuffer(output.subarray(view.byteOffset, view.byteOffset + view.byteLength),
    ext.count, ext.byteStride, data.subarray(offset, offset + ext.byteLength), ext.mode, ext.filter)
}
writeFileSync(target, output)
