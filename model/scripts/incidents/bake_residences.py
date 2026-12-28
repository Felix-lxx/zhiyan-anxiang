"""Build the four textureless animation clips distributed with the web app."""
import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from masonry import build
from rig_mesh import HERE, PUBLIC, ROOT


def bake(variant, blender, packer):
    print(f"Baking {variant}", flush=True)
    model = build(variant)
    with tempfile.TemporaryDirectory() as folder:
        hulls = Path(folder) / "hulls.json"
        track = Path(folder) / "bullet.npy"
        hulls.write_text(json.dumps(model.bodies), encoding="utf8")
        subprocess.run([blender, "--background", "--factory-startup", "--python-exit-code", "1",
                        "--python", HERE / "settle.py", "--", hulls, track, variant], check=True)
        poses = np.load(track)
        bind = np.array([p["centre"] for p in model.bodies])
        assert np.isfinite(poses).all() and np.max(np.abs(poses[0, :, :3]-bind)) < .0001
        assert np.allclose(np.linalg.norm(poses[..., 3:], axis=2), 1., atol=1.e-5)
        dest = PUBLIC / "incidents" / (variant + "-fall.glb")
        dest.parent.mkdir(parents=True, exist_ok=True)
        model.pack(dest, poses[::2], 30, packer)


if __name__ == "__main__":
    variants = ["block1", "block2", "block4", "block5"]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--blender", default=shutil.which("blender"))
    p.add_argument("--packer", default=shutil.which("gltfpack") or ROOT / ".tmp/pack/gltfpack.exe")
    p.add_argument("--only", choices=variants, nargs="+")
    args = p.parse_args()
    if not args.blender or not Path(args.packer).is_file():
        p.error("Specify Blender and gltfpack paths via --blender and --packer")
    for name in args.only or variants:
        bake(name, args.blender, args.packer)
