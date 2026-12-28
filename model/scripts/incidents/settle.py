"""Blender/Bullet bake for the exercise only. No live structural predictions."""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Quaternion, Vector

RATE = 60
LENGTH = 7
Y = Vector((0, 1, 0))


def to_blender(v):
    return Vector((v[0], -v[2], v[1]))


def collider(name, centre, points):
    geom = bpy.data.meshes.new(name)
    hull = bmesh.new()
    for p in points:
        hull.verts.new(to_blender(p))
    bmesh.ops.convex_hull(hull, input=list(hull.verts), use_existing_faces=False)
    hull.to_mesh(geom)
    hull.free()
    obj = bpy.data.objects.new(name, geom)
    bpy.context.collection.objects.link(obj)
    obj.location = to_blender(centre)
    obj.rotation_mode = 'QUATERNION'
    obj.select_set(True)
    return obj


def configure(o, section, rng, width, first_x):
    normal = Vector(section['normal'])
    tag = section['tag']
    x, y, z = section['centre']
    slab = tag in ('floor', 'roof')
    low = 1-min(1., y/9.)
    # Local failure travels across the plan and up through each supported bay.
    dx = (x-first_x)/width
    distance = math.hypot(dx, .075*(z-3.8))
    start = .105 + .68*distance + .028*y + rng.uniform(-.052, .052)
    if tag == 'hut':
        start = 1.023 + .012*x + rng.uniform(-.031, .048)
    elif tag == 'air':
        start -= .045
    elif slab:
        start += .082
    start = max(.045, start)
    delay = round(start*RATE)
    span = round(rng.uniform(.155, .212)*RATE)
    direction = Vector((max(-1., min(1., -dx*2)), 0, .28-.11*z))
    # The unsupported lower masonry kicks or folds at an angle. A slab
    # pitches towards the failed bay before gravity and contacts take over.
    if slab:
        axis = Vector((-.15+rng.uniform(-.27, .27), rng.uniform(-.08, .08), dx+rng.uniform(-.26, .26)))
        angle = rng.uniform(.018, .048)
        drift = direction*.042
    else:
        outward = rng.uniform(-1., 1.)
        if tag == 'air':
            outward = .96
        if tag == 'hut' and normal.y > .8:
            normal = Vector((0, 0, 1))
        axis = Y.cross(normal)*math.copysign(1., outward)
        axis += Vector((rng.uniform(-.27, .27), rng.uniform(-.27, .27), rng.uniform(-.27, .27)))
        angle = (.018+.05*abs(outward)) * (1+low*.46)
        drift = direction*.044 + normal * (outward*(.036+.048*low))
    drift.y = -min(max(0., y-1.24), (.5*3.35*(span/RATE)**2))
    origin = o.location.copy()
    rb = o.rigid_body
    rb.collision_shape = 'CONVEX_HULL'
    rb.mesh_source = 'BASE'
    rb.use_margin = True
    rb.collision_margin = .009
    rb.restitution = .079 if not slab else .048
    rb.friction = .72
    rb.mass = 67. if tag == 'air' else max(52., section['area']*(492. if slab else 317.))
    rb.linear_damping = .046
    rb.angular_damping = .51
    rb.use_deactivation = True
    rb.deactivate_linear_velocity = .19
    rb.deactivate_angular_velocity = .21
    # Explicit end velocities avoid any dependence on automatic Bezier handles.
    for step in (0, span//3, 2*span//3, span-2, span-1, span):
        f = (step/span)**2
        o.location = origin + to_blender(drift)*f
        o.rotation_quaternion = Quaternion(to_blender(axis.normalized()), angle*f)
        o.keyframe_insert(data_path='location', frame=1+delay+step)
        o.keyframe_insert(data_path='rotation_quaternion', frame=1+delay+step)
    rb.kinematic = True
    o.keyframe_insert(data_path='rigid_body.kinematic', frame=1+delay+span)
    rb.kinematic = False
    o.keyframe_insert(data_path='rigid_body.kinematic', frame=2+delay+span)
    o.location = origin
    o.rotation_quaternion = Quaternion()


def simulate(bodies, seed):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = RATE
    scene.frame_end = 1+RATE*LENGTH
    scene.gravity[2] = -9.81
    width = max(abs(p['centre'][0]) for p in bodies if p['tag'] == 'wall')
    rng = random.Random(seed + 7256)
    source = width * (.25 if seed%2 == 0 else -.31)
    floor = collider("Pavement", (0, -.53, 0), [(x, y, z) for x in (-45, 45)
                                                for y in (-.5, .5) for z in (-45, 45)])
    objects = [floor]
    for i, body in enumerate(bodies[1:], 1):
        hull = np.array(body['hull']) - np.array(body['centre'])
        n = np.abs(np.array(body['normal']))
        # Leave clearance inside jagged, non-convex pieces. A full convex
        # envelope would overlap its neighbours and inject energy at release.
        shrink = {'wall':.764, 'hut':.69, 'air':.76}.get(body['tag'], .874)
        hull *= shrink + n*(.917-shrink)
        o = collider(f"{body['tag']}-{i:03}", body['centre'], hull)
        objects.append(o)
    bpy.context.view_layer.objects.active = floor
    bpy.ops.rigidbody.objects_add(type='ACTIVE')
    world = scene.rigidbody_world
    world.substeps_per_frame = 6
    world.solver_iterations = 25
    world.point_cache.frame_end = scene.frame_end
    floor.rigid_body.type = 'PASSIVE'
    floor.rigid_body.collision_shape = 'BOX'
    floor.rigid_body.friction = .87
    floor.rigid_body.restitution = .11
    for obj, body in zip(objects[1:], bodies[1:]):
        configure(obj, body, rng, width, source)

    scene.frame_set(1)
    frames = np.empty((scene.frame_end, len(bodies), 7), dtype='<f4')
    for frame in range(scene.frame_end):
        scene.frame_set(frame+1)
        frames[frame, 0, :] = (0., 0., 0., 0., 0., 0., 1.)
        for i, obj in enumerate(objects[1:], 1):
            pose = obj.matrix_world
            t, q = pose.translation, pose.to_quaternion()
            frames[frame, i, :] = (t.x, t.z, -t.y, q.x, q.z, -q.y, q.w)
        if frame%RATE == 0:
            print(f"  {frame//RATE}s / peak centre height {frames[frame,:,1].max():.2f}", flush=True)
    return frames


if __name__ == "__main__":
    source, dest, variant = sys.argv[sys.argv.index("--")+1:]
    data = simulate(json.loads(Path(source).read_text(encoding="utf8")), int(variant[-1]))
    np.save(dest, data)
