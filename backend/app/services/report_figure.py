"""Render data primitives into a high resolution embedded Word figure."""
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

from app.services.history_pdf import font_path


def render(items):
    scale = 4
    canvas = Image.new('RGB', (516*scale, int(items[0][-1]*scale)), 'white')
    draw = ImageDraw.Draw(canvas)
    path = font_path()
    fonts = {}

    def xy(x, y):
        return round(x*scale), round(y*scale)

    for kind, color, *args in items:
        if kind == 'rect':
            x, y, w, h = args
            if w > 0 and h > 0:
                draw.rectangle([xy(x, y), xy(x+w, y+h)], fill=color)
        elif kind == 'line':
            weight, x, y, x2, y2 = args
            draw.line([xy(x, y), xy(x2, y2)], fill=color, width=max(1, round(weight*scale)))
        elif kind == 'dot':
            x, y, r = args
            draw.ellipse([xy(x-r, y-r), xy(x+r, y+r)], fill=color)
        elif kind == 'text':
            x, y, size, label = args
            if size not in fonts:
                fonts[size] = ImageFont.truetype(path, size=round(size*scale))
            draw.text(xy(x, y), str(label), fill=color, font=fonts[size], anchor='ls')
    stream = BytesIO()
    canvas.save(stream, format='PNG', dpi=(288, 288))
    stream.seek(0)
    return stream
