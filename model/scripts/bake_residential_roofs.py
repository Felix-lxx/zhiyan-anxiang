"""Bake the existing roof imagery into weather maps in each building's own metre coordinates."""
from pathlib import Path
import math
import sys

import cv2
import numpy as np
from PIL import Image

cache = Path(sys.argv[1])
texture_dir = Path(__file__).parent / 'textures'
grain_source = np.array(Image.open(texture_dir / 'concrete-grain.jpg').convert('L'), dtype='f')
grain_source -= cv2.GaussianBlur(grain_source, (0, 0), 15)
cv2.setNumThreads(4)

# Each plan describes the cornice extent, inside edge of parapet, stair-room
# footprints, roof fixtures, vent centres and areas of older membrane repairs.
plans = {
    '01': ((7.862, 4.456), (7.277, 3.849),
           [(-1.006, -2.892, 1.568, 1.398)], [(-5.195, .332, -4.001, 1.588)],
           [(4.774, -.356)], [(-3.15, -1.40, 1.19, .69), (5.73, 1.84, .72, .89)]),
    '02': ((9.509, 5.205), (8.884, 4.486),
           [(-1.571, -3.682, 1.471, 1.046)], [(-6.648, .023, -5.298, 1.455)],
           [(5.439, -.614)], [(6.92, -2.6, 1.11, .76), (-2.68, 2.22, 2.30, .59)]),
    '04': ((8.248, 4.689), (7.713, 4.11),
           [(-1.607, -3.13, 1.243, 1.593)], [(-5.977, .169, -4.928, 1.571), (1.371, -2.633, 2.207, -.576)],
           [(4.413, -.282)], [(-3.9, -2.42, .76, 1.01), (3.64, 2.06, 1.36, .67)]),
    '05': ((15.057, 4.375), (14.469, 3.755),
           [(-8.346, -3.012, -5.755, 1.196), (5.932, -3.133, 8.552, 1.105)],
           [(-9.818, -1.529, -8.669, 1.347), (-12.424, .23, -11.009, 1.352)],
           [(-2.458, -.227), (9.14, -3.073), (1.604, 2.074), (11.731, -.348)],
           [(1.21, -1.29, 1.07, 1.41), (-10.07, -2.86, 1.41, .71), (4.19, 2.62, 2.35, .55)])
}


def save(name, pixels):
    data = np.clip(pixels, 0, 255).astype('uint8')
    Image.fromarray(data).save(cache / ('roof-' + name + '.jpg'), quality=94, subsampling=0)


def bake(name, rgb, roughness, height):
    save(name, rgb)
    save(name + '-r', roughness)
    dx = cv2.Sobel(height.astype('f'), -1, 1, 0) * .27
    dy = cv2.Sobel(height.astype('f'), -1, 0, 1) * .27
    mag = np.sqrt(1 + dx * dx + dy * dy)
    normal = np.stack([1 - dx / mag, 1 + dy / mag, 1 + 1 / mag], axis=2)
    save(name + '-n', normal * 127.5)


def mix(rgb, tint, mask):
    return rgb + (tint - rgb) * mask[:, :, None]


def rect_distance(x, y, bounds):
    left, front, right, back = bounds
    dx = np.maximum(left - x, x - right)
    dy = np.maximum(front - y, y - back)
    return np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0)


def deck(name, plan):
    (cx, cy), (ex, ey), huts, units, vents, repairs = plan
    rng = np.random.default_rng(6501 + int(name) * 191)
    ppm = 132 if cx < 10 else 119
    w, h = round(2 * cx * ppm), round(2 * cy * ppm)
    x = np.linspace(-cx, cx, w, dtype='f')[None, :]
    y = np.linspace(cy, -cy, h, dtype='f')[:, None]

    def field(cell_x, cell_y=None):
        size = (round(2 * cy / (cell_y or cell_x)), round(2 * cx / cell_x))
        return cv2.resize(rng.standard_normal(size, dtype='f'), (w, h), interpolation=cv2.INTER_CUBIC)

    old = Image.open(cache / ('roof-old-' + name + '.jpg')).convert('RGB')
    substrate = np.asarray(old.resize((w, h)), dtype='f')
    gray = cv2.cvtColor(substrate, cv2.COLOR_RGB2GRAY)
    broad, local, grit = field(1.49), field(.34), field(.038)
    fine = field(.098)
    grain = cv2.remap(grain_source, (x * 271 + y * 35).astype('f'), (y * 253 - x * 35).astype('f'),
                      cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    # The caulked expansion joints align with the original UV atlas.
    seams = np.clip((cv2.GaussianBlur(gray, (0, 0), 2.4) - gray - 6) / 24, 0, 1)
    para = np.minimum(ex - abs(x), ey - abs(y))
    skirt = abs(para)
    fixture = np.full_like(grit, 20)
    for rect in huts + units:
        fixture = np.minimum(fixture, rect_distance(x, y, rect))
    base = np.minimum(skirt, abs(fixture))
    wet = np.exp(-base / .255) * np.clip(.82 + .32 * local + .19 * fine, .15, 1.22)
    seal = np.clip((.153 - base + .014 * fine + .007 * grit) / .029, 0, 1)
    # Dried puddle margins develop along the low perimeter, including isolated deposits at corners.
    silt = np.zeros_like(local)
    ring = np.zeros_like(local)
    runs = np.zeros_like(local)
    for j in range(round(ex * 1.55)):
        a = rng.choice((-1, 1))
        horizontal = j % 3 != 1
        u = rng.uniform(-ex + .15, ex - .15) if horizontal else a * (ex - rng.uniform(.15, .82))
        v = a * (ey - rng.uniform(.10, .84)) if horizontal else rng.uniform(-ey + .12, ey - .12)
        rx, ry = rng.uniform(.62, 2.71), rng.uniform(.24, .97)
        if not horizontal:
            rx, ry = ry, rx
        q = np.hypot((x - u) / rx, (y - v) / ry) + .145 * local + .064 * fine + .028 * grit
        silt = np.maximum(silt, np.clip((1 - q) * 2, 0, 1) * rng.uniform(.54, 1.0))
        ring = np.maximum(ring, np.exp(-((q - .82) / .067) ** 2) * np.clip(.55 + .32 * local + .21 * fine, 0, 1))
    silt *= np.clip((para + .024) / .065, 0, 1)
    ring *= np.clip((para + .024) / .065, 0, 1)
    for vx, vy in vents:
        radial = np.hypot(x - vx, y - vy)
        seal = np.maximum(seal, np.clip((.26 + .008 * grit + .026 * fine - radial) / .035, 0, 1))
        runoff_y = np.sign(vy) * (y - vy)
        trail = np.exp(-((x - vx + .073 * runoff_y + .047 * fine) / .19) ** 2)
        trail *= (runoff_y > 0) * np.exp(-abs(runoff_y) / .78)
        runs = np.maximum(runs, np.exp(-radial / .38) + trail * .61)
    # Fine chipped aggregate, older hand-applied concrete repair patches and partial brush seal.
    cast = np.clip(.67 * broad + .51 * fine + .32 * grit - .62, 0, 1)
    rgb = substrate * .89 + (4.1 * broad + 3.0 * local + 2.7 * fine + .33 * grain + 1.9 * grit)[:, :, None]
    rgb = mix(rgb, np.array([127, 122, 111], 'f') + (.4 * grain + 4 * fine)[:, :, None], cast * .48)
    patch = np.zeros_like(grit)
    for j, (xx, yy, width, depth) in enumerate(repairs):
        distance = rect_distance(x, y, (xx - width / 2, yy - depth / 2, xx + width / 2, yy + depth / 2))
        distance += .013 * grit + .018 * fine + .023 * local
        mask = np.clip((.025 - distance) / .048, 0, 1)
        tint = [114, 112, 105] if j == 0 else [147, 143, 130]
        rgb = mix(rgb, np.array(tint, 'f') + (3 * fine + 6 * local + .48 * grain)[:, :, None], mask * .68)
        patch = np.maximum(patch, mask)
    crack = np.zeros((h, w), np.uint8)
    sealer = np.zeros_like(crack)

    def fissure(u, v, heading, steps, branch=False):
        points = []
        angle = heading
        for j in range(steps):
            if abs(u) > ex - .1 or abs(v) > ey - .1:
                break
            points.append((int((u + cx) * ppm), int((cy - v) * ppm)))
            angle += rng.normal(0, .42) + .34 * (heading - angle)
            u += math.cos(angle) * .079
            v += math.sin(angle) * .079
            if not branch and j > 1 and rng.random() < .074:
                fissure(u, v, angle + rng.choice([-.84, .93]), rng.integers(3, 10), True)
        if len(points) >= 2:
            cv2.polylines(crack, [np.int32(points)], False, int(rng.integers(115, 238)), 1, cv2.LINE_AA)
            if len(points) > 8 and not branch and rng.random() < .19:
                cv2.polylines(sealer, [np.int32(points[2:-1])], False, 225, 5, cv2.LINE_AA)

    for left, front, right, back in huts + units:
        for u, v, theta in [(left, front, -2.5), (right, front, -.61), (right, back, .63), (left, back, 2.43)]:
            if rng.random() < .7:
                fissure(u, v, theta, rng.integers(6, 26))
    for j in range(round(cx * 1.36)):
        fissure(rng.uniform(-ex, ex), rng.uniform(-ey, ey), rng.uniform(-math.pi, math.pi), rng.integers(5, 37))
    crack = crack.astype('f') / 255
    sealer = sealer.astype('f') / 255
    rgb -= (wet * 19 + 13 * silt + 11 * ring + 9 * seams + 31 * crack + 24 * sealer + 14 * runs)[:, :, None]
    rgb[:, :, 2] -= silt * 5 + runs * 7
    rgb = mix(rgb, np.array([86, 84, 76], 'f') + (5 * local + 3 * fine + .4 * grain)[:, :, None], seal * .79)
    height = .025 * grain + .105 * grit - .33 * cast - .89 * seams - .94 * crack + .38 * sealer + .39 * seal + .21 * patch
    roughness = 198 + 8 * grit + 5 * local + 11 * cast - 23 * seal - 14 * silt - 29 * sealer + 11 * wet
    bake('deck-' + name, rgb, roughness, height)


def secondary():
    rng = np.random.default_rng(45918)
    w, h = 2048, 768
    depth = np.linspace(0, 1, h, dtype='f')[:, None]

    def field(nx, ny):
        return cv2.resize(rng.standard_normal((ny, nx), dtype='f'), (w, h), interpolation=cv2.INTER_CUBIC)

    coarse, mid, fine, spots = field(15, 7), field(45, 21), field(179, 85), field(625, 316)
    grain = cv2.resize(grain_source, (w, h))
    drips = np.clip(.45 + .32 * field(79, 3) + .37 * field(301, 6) + .14 * mid, 0, 1)
    run = np.exp(-depth / (.055 + .19 * drips)) * (.60 + drips)
    foot = np.exp(-(1 - depth) / .097) * np.clip(.62 + .32 * mid + .20 * fine, .1, 1.1)
    bare = np.clip((coarse * .43 + mid * .36 + fine * .35 + spots * .22 + run * .41 + foot * .76 - .76) * 3, 0, 1)
    value = grain * .38 + mid * 4 + coarse * 4.5 + fine * 3 + spots * 2.4
    wall = np.array([144, 138, 124], 'f') + (value - 27 * run - 36 * foot)[:, :, None]
    wall = mix(wall, np.array([126, 120, 105], 'f') + (.46 * grain + 7 * fine)[:, :, None], bare * .79)
    bake('wall', wall, 210 + 7 * fine - 18 * run, .033 * grain + .18 * spots - .42 * bare)
    cap = np.array([142, 138, 127], 'f') + (value - 19 * bare)[:, :, None]
    bake('cap', cap, 206 + 7 * fine + 8 * bare, .03 * grain + .135 * spots - .41 * bare)
    tar = np.array([86, 84, 77], 'f') + (value * .81 - 11 * foot + 5 * bare)[:, :, None]
    bake('tar', tar, 176 + 17 * spots + 9 * bare, .019 * grain + .17 * spots - .28 * bare)


for number, entry in plans.items():
    deck(number, entry)
secondary()
