"""Decode a packed site building, write a texture-free rigid skin in GLB.
The runtime binds the actual building's materials including its window lighting.
"""
import json
import struct
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PUBLIC = ROOT / "frontend/public/assets"
COMPONENTS = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
STRIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def decode(variant):
    path = PUBLIC / "blender" / f"{variant}.glb"
    with path.open("rb") as f:
        f.seek(12)
        size, kind = struct.unpack("<I4s", f.read(8))
        assert kind == b"JSON"
        gltf = json.loads(f.read(size))
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "geometry.bin"
        subprocess.run(["node", HERE / "decode.mjs", path, binary], check=True)
        raw = binary.read_bytes()

    def extract(index):
        accessor = gltf["accessors"][index]
        view = gltf["bufferViews"][accessor["bufferView"]]
        t = np.dtype(COMPONENTS[accessor["componentType"]])
        dim = STRIDE[accessor["type"]]
        values = np.ndarray((accessor["count"], dim), dtype=t, buffer=raw,
                            offset=view.get("byteOffset", 0) + accessor.get("byteOffset", 0),
                            strides=(view.get("byteStride", dim * t.itemsize), t.itemsize))
        return values / np.iinfo(t).max if accessor.get("normalized") else values

    root, = gltf["nodes"]
    meshes = {}
    for p in gltf["meshes"][root["mesh"]]["primitives"]:
        name = gltf["materials"][p["material"]]["name"]
        a = p["attributes"]
        points = extract(a["POSITION"]) * root["scale"] + root["translation"]
        normals = extract(a["NORMAL"])
        uv = extract(a["TEXCOORD_0"]) if "TEXCOORD_0" in a else np.zeros((len(points), 2))
        meshes[name] = (np.column_stack((points, normals, uv)), extract(p["indices"]).reshape(-1, 3))
    return meshes


class RigidMesh:
    """All three vertices of a triangle MUST belong to the same rigid body."""

    def __init__(self):
        self.groups = defaultdict(list)
        self.bodies = []
        self.body("base", [[0, 0, 0]])

    def body(self, tag, hull, **params):
        number = len(self.bodies)
        hull = np.asarray(hull)
        self.bodies.append(dict(tag=tag, centre=hull.mean(axis=0).tolist(), hull=hull.tolist(), **params))
        return number

    def add(self, material, vertices, index, bone, color=1.):
        vertices = np.asarray(vertices)
        indices = np.asarray(index)
        joints = np.broadcast_to(bone, (len(vertices),))
        rgb = np.broadcast_to(color, (len(vertices), 3))
        self.groups[material].append((vertices, indices, joints, rgb))

    def pack(self, output, poses, rate, tool):
        gltf = {"asset": {"version": "2.0", "generator": "ZhiYan · incident rigid skin"},
                "scenes": [{"nodes": [0]}], "scene": 0,
                "nodes": [{"name": "Failure", "children": list(range(1, len(self.bodies) + 2))},
                          {"mesh": 0, "skin": 0, "name": "Residence"}],
                "bufferViews": [], "accessors": [], "meshes": [{"primitives": []}], "materials": []}
        blob = bytearray()

        def accessor(array, code, kind=None, normalized=False):
            values = np.asarray(array, dtype=COMPONENTS[code])
            layout = {1: "SCALAR", 2: "VEC2", 3: "VEC3", 4: "VEC4", 16: "MAT4"}
            item = {"bufferView": len(gltf["bufferViews"]), "componentType": code, "count": len(values),
                    "type": layout[values.shape[1] if values.ndim > 1 else 1]}
            if normalized:
                item["normalized"] = True
            if kind in ("position", "time"):
                item["min"] = np.atleast_1d(values.min(axis=0)).tolist()
                item["max"] = np.atleast_1d(values.max(axis=0)).tolist()
            gltf["accessors"].append(item)
            gltf["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": values.nbytes})
            blob.extend(values.tobytes())
            blob.extend(bytes(-len(blob) % 4))
            return len(gltf["accessors"]) - 1

        count = 0
        for name, parts in self.groups.items():
            verts, indices, bones, colors = zip(*parts)
            v = np.concatenate(verts)
            offsets = np.cumsum([0] + [len(p) for p in verts[:-1]])
            tri = np.concatenate([i.astype(np.int64) + offset for i, offset in zip(indices, offsets)])
            count += len(tri)
            j = np.concatenate(bones)
            assert np.all(j[tri] == j[tri[:, :1]]), f"{name}: stretched triangle"
            assert np.isfinite(v).all() and j.min() >= 0 and j.max() < len(self.bodies)
            normal = v[:, 3:6]
            normal /= np.maximum(np.linalg.norm(normal, axis=1)[:, None], 1.e-8)
            attributes = {
                "POSITION": accessor(v[:, :3], 5126, "position"),
                "NORMAL": accessor(normal, 5126),
                "TEXCOORD_0": accessor(v[:, 6:8], 5126),
                "COLOR_0": accessor(np.round(np.clip(np.concatenate(colors), 0, 1) * 255), 5121, normalized=True),
                "JOINTS_0": accessor(np.column_stack((j, np.zeros((len(j), 3)))), 5123),
                "WEIGHTS_0": accessor(np.tile([255, 0, 0, 0], (len(j), 1)), 5121, normalized=True),
            }
            gltf["meshes"][0]["primitives"].append({
                "attributes": attributes, "material": len(gltf["materials"]),
                "indices": accessor(tri.flatten(), 5123 if len(v) < 65536 else 5125)})
            gltf["materials"].append({"name": name, "doubleSided": True})

        # Each body has an independent joint. Poses are local to the authored
        # residential model. The arena scales the entire rig to the surveyed lot.
        inv = np.tile(np.eye(4).flatten(), (len(self.bodies), 1))
        anim = {"name": "ProgressiveFailure", "samplers": [], "channels": []}
        times = accessor(np.arange(len(poses)) / rate, 5126, "time")
        for i, body in enumerate(self.bodies):
            gltf["nodes"].append({"name": f"Rigid_{i}", "translation": body["centre"]})
            inv[i, 12:15] = -np.array(body["centre"])
            if i == 0:
                continue
            for k, channels in [("translation", slice(0, 3)), ("rotation", slice(3, 7))]:
                values = poses[:, i, channels]
                anim["channels"].append({"sampler": len(anim["samplers"]), "target": {"node": i + 2, "path": k}})
                anim["samplers"].append({"input": times, "output": accessor(values, 5126)})
        gltf["skins"] = [{"inverseBindMatrices": accessor(inv, 5126), "joints": list(range(2, len(self.bodies) + 2))}]
        gltf["animations"] = [anim]
        gltf["buffers"] = [{"byteLength": len(blob)}]
        doc = json.dumps(gltf, separators=(",", ":"), ensure_ascii=False).encode()
        doc += b" " * (-len(doc) % 4)
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "rig.glb"
            with raw.open("wb") as f:
                f.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(doc) + len(blob), len(doc), b"JSON"))
                f.write(doc)
                f.write(struct.pack("<I4s", len(blob), b"BIN\x00"))
                f.write(blob)
            subprocess.run([tool, "-i", raw, "-o", output, "-cc", "-km", "-kv", "-kn", "-vp", "16",
                            "-vn", "12", "-vtf", "-ar", "15", "-af", "0"], check=True)
        print(f"{output.name}: {len(self.bodies)} joints, {count} rigid triangles, {output.stat().st_size:,} bytes")
