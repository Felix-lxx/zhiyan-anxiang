"""Small PBR atlases for the gatehouse, painted for its sill, drip edge and foot courses."""
import tempfile
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

cache = Path(tempfile.gettempdir()) / 'zhiyan-aged-surfaces'
cache.mkdir(exist_ok=True)
rng = np.random.default_rng(923)
w, h = 1536, 1024
x = np.linspace(0, 1, w, dtype='f')[None, :]
z = np.linspace(1, 0, h, dtype='f')[:, None]

def field(nx, ny):
    values = rng.normal(size=(ny, nx)).astype('f')
    return cv2.resize(values, (w, h), interpolation=cv2.INTER_CUBIC)

def blend(a, b, t):
    return a + (b-a)*np.clip(t, 0, 1)[:, :, None]

def save(label, values):
    arr = np.uint8(np.clip(values, 0, 255))
    Image.fromarray(arr).save(cache / ('kiosk-' + label + '.jpg'), quality=95, subsampling=0)

def bake(name, rgb, rough, height, strength=.36):
    save(name, rgb)
    save(name+'-r', rough)
    dx = cv2.Sobel(height.astype('f'), -1, 1, 0)*strength
    dy = cv2.Sobel(height.astype('f'), -1, 0, 1)*strength
    length = np.sqrt(dx*dx + dy*dy + 1)
    save(name+'-n', 127.5*np.stack([1-dx/length, 1+dy/length, 1+1/length], 2))

large = field(12, 7)
med = field(65, 39)
pore = field(327, 225)
grain = rng.normal(size=(h, w)).astype('f')
runs = field(112, 5)
rim = np.exp(-np.minimum(x, 1-x)/.02)
foot = np.exp(-z/.115)
head = np.exp(-(1-z)/.14)
drips = np.maximum(0, runs-.31)*head
mottle = 4.2*med + 3.4*pore + 2.4*grain
wear = .61*large + .4*med + .28*pore + .19*grain + 1.22*rim + 1.43*foot + .66*head
chip = np.clip((wear-1.37)*3.3, 0, 1)
rust = np.clip((wear-1.67)*3.14, 0, 1)
surface = np.array([107, 123, 112]) + (mottle + 4.4*large - 17*foot - 13*drips - 4*runs)[:, :, None]
surface = blend(surface, np.array([153, 144, 118]) + mottle[:, :, None], chip)
surface = blend(surface, np.array([100, 73, 53]) + (.83*mottle)[:, :, None], rust)
bake('clad', surface, 167 + 38*chip + 7*med + 8*foot, .073*grain + .102*pore - .48*chip + .12*rust)
bare = np.clip((.44*med + .35*large + .31*pore + .23*grain - .89)*2.7, 0, 1)
rgb = np.array([110, 111, 103]) + (4*med + 5*large + 2*pore + 2*grain - 3*runs)[:, :, None]
rgb = blend(rgb, np.array([132, 102, 74]) + mottle[:, :, None], bare)
bake('metal', rgb, 143 + 58*bare + 5*pore, .08*pore + .06*grain - .35*bare)
sample = np.asarray(Image.open(Path(__file__).parent/'textures'/'concrete-grain.jpg').convert('L').resize((w,h))).astype('f')
sample -= cv2.GaussianBlur(sample, (0,0), 12)
wear = np.clip((.78*large + .32*med + .28*pore + 1.27*foot - .84)*1.8, 0, 1)
dirt = foot*(22 + 5*med + 4*runs)
stone = np.array([146, 139, 121]) + (sample*.74 + 4*large + mottle - 9*wear - dirt - 8*drips)[:, :, None]
bake('concrete', stone, 204 + 7*med + 6*wear, .03*sample + .15*pore + .07*grain - .55*wear)
edge = np.minimum(np.minimum(x, 1-x), np.minimum(z, 1-z))
damp = np.clip((.31*large + .14*med + .27*pore + .79*np.exp(-edge/.12))*.82, 0, 1)
surface = np.array([122, 120, 111]) + (mottle + sample*.56 + 4*large - 27*damp)[:, :, None]
bake('roof', surface, 201 - 23*damp + 5*med, .032*sample + .21*pore + .08*grain - .12*damp)
save('glass-r', 31 + 3*grain + 6*med + 4*runs + 28*np.exp(-edge/.041))

plate = Image.new('RGB', (720, 200), (48, 80, 91))
pen = ImageDraw.Draw(plate)
pen.rounded_rectangle((7, 7, 712, 192), radius=9, outline=(192, 196, 179), width=5)
font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 115)
pen.text((360, 94), '门 卫 值 班 室', font=font, fill=(222, 216, 188), anchor='mm')
surface = np.array(plate).astype('f')
fade = cv2.resize(large + .45*med + .67*pore, plate.size)
surface += (fade*4)[:, :, None]
surface = blend(surface, np.array([133, 111, 80]), (fade-2.31)*.65)
save('plate', surface)
