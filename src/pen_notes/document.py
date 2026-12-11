"""Small structured-document layout engine with bounded A4 blocks."""
from io import BytesIO
from pathlib import Path
import math
import random
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from .renderer import StrokeRenderer
from .drawing import line, arrow, map_point


def number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{name} must be a finite number')
    return float(value)


class Document:
    def __init__(self, data, font=None, text_font=None):
        if not isinstance(data, dict):
            raise ValueError('Document must be a JSON object')
        self.title = str(data.get('title', 'Pen Notes'))
        settings = data.get('settings', {})
        self.size = number(settings.get('font_size', 13), 'font_size')
        self.margin = number(settings.get('margin', 54), 'margin')
        if not 9 <= self.size <= 24 or not 24 <= self.margin <= 120:
            raise ValueError('font_size must be 9..24 and margin 24..120 points')
        seed = settings.get('seed', 42)
        if not isinstance(seed, int):
            raise ValueError('seed must be an integer')
        self.r = StrokeRenderer(font, text_font, seed)
        for key, attr, default, low, high in [
            ('ink_black', 'ink_black', .95, 0, 1),
            ('stroke_width', 'stroke_width_scale', 1.3, .3, 3),
            ('variation', 'variation_strength', 1., 0, 2),
        ]:
            value = number(settings.get(key, default), key)
            if not low <= value <= high:
                raise ValueError(f'{key} is out of range')
            setattr(self.r, attr, value)
        self.rng = random.Random(seed+1)
        self.w, self.h = A4
        self.left, self.right = self.margin, self.w-self.margin
        self.width = self.right-self.left
        self.start, self.end = self.margin+38, self.h-self.margin-12
        self.buffer = BytesIO()
        self.c = canvas.Canvas(self.buffer, pagesize=A4, pageCompression=1, invariant=1)
        self.c.setTitle(self.title)
        self.c.setAuthor('')
        self.c.setCreator('Pen Notes')
        self.page = 0
        self.y = self.start
        self.new_page()

    def text(self, text, x, top, size=None, center=False):
        return self.r.draw(self.c, str(text), x, self.h-top, size or self.size, center=center)

    def new_page(self):
        if self.page:
            self.c.showPage()
        self.page += 1
        self.y = self.start
        title_size = min(12, self.size)
        if self.r.width(self.title, title_size) > self.width-32:
            raise ValueError('Document title is too wide; use a shorter title')
        self.text(self.title, self.left, self.margin+10, title_size)
        self.text(str(self.page), self.right-12, self.margin+10, title_size)
        self.c.setFillColorCMYK(0, 0, 0, self.r.ink_black)
        line(self.c, (self.left, self.h-self.margin-20),
             (self.right, self.h-self.margin-20), self.rng, width=.35)

    def ensure(self, height):
        if height > self.end-self.start:
            raise ValueError('Block is taller than a page; split it into smaller blocks')
        if self.y+height > self.end:
            self.new_page()

    def paragraph(self, text, size=None):
        size = size or self.size
        lines = []
        current = ''
        for char in str(text):
            if char == '\n':
                lines.append(current)
                current = ''
                continue
            if current and self.r.width(current+char, size) > self.width-4:
                split = current.rfind(' ')
                if split > len(current)//2:
                    lines.append(current[:split])
                    current = current[split+1:]
                else:
                    lines.append(current)
                    current = ''
            current += char
        if current:
            lines.append(current)
        for content in lines:
            self.ensure(size*1.65)
            self.text(content, self.left, self.y+size, size)
            self.y += size*1.65
        self.y += 4

    def table(self, block):
        headers = block['headers']
        rows = block.get('rows', [])
        if not headers or not isinstance(headers, list) or not isinstance(rows, list):
            raise ValueError('A table needs headers and a list of rows')
        if any(len(row) != len(headers) for row in rows):
            raise ValueError('Table rows must have the same number of cells as headers')
        weights = block.get('widths', [1]*len(headers))
        if len(weights) != len(headers):
            raise ValueError('Table widths must match its column count')
        weights = [number(v, 'column width') for v in weights]
        if any(v <= 0 for v in weights):
            raise ValueError('Table widths must be positive')
        widths = [self.width*v/sum(weights) for v in weights]
        height = (len(rows)+1)*31
        self.ensure(height+16)
        top = self.y
        bottom = top+height
        self.c.setFillColorCMYK(0, 0, 0, self.r.ink_black)
        for i in range(len(rows)+2):
            line(self.c, (self.left, self.h-top-i*31),
                 (self.right, self.h-top-i*31), self.rng)
        x = self.left
        for width in [0]+widths:
            x += width
            line(self.c, (x, self.h-top), (x, self.h-bottom), self.rng)
        for i, row in enumerate([headers]+rows):
            x = self.left
            for cell, width in zip(row, widths):
                cell = str(cell)
                size = min(self.size, 12.5)
                while self.r.width(cell, size) > width-10:
                    size -= .2
                if size < 9:
                    raise ValueError('Table cell is too wide; shorten it or increase its column width')
                self.text(cell, x+width/2, top+i*31+21, size, True)
                x += width
        self.y = bottom+16

    def plot(self, block):
        series = block.get('series', [])
        if not series or not isinstance(series, list):
            raise ValueError('Plot needs at least one series')
        validated = []
        for item in series:
            points = item.get('points', [])
            if not points or len(points) > 10000:
                raise ValueError('Each series must have 1..10000 points')
            if any(len(p) != 2 for p in points):
                raise ValueError('Plot points must be x/y pairs')
            validated.append([(number(x, 'x'), number(y, 'y')) for x, y in points])
        allpoints = [v for row in validated for v in row]
        def limits(key, index):
            values = [v[index] for v in allpoints]
            if key in block:
                raw = block[key]
                if len(raw) != 2:
                    raise ValueError('Plot range needs two values')
                lo, hi = (number(v, key) for v in raw)
            else:
                lo, hi = min(values), max(values)
                pad = (hi-lo)*.05 if hi > lo else .5
                lo, hi = lo-pad, hi+pad
            if hi <= lo or min(values) < lo or max(values) > hi:
                raise ValueError('Plot range is invalid or excludes a data point')
            return lo, hi
        xr, yr = limits('x_range', 0), limits('y_range', 1)
        self.ensure(295)
        top = self.y
        title = str(block.get('title', 'Data plot'))
        self.text(title, (self.left+self.right)/2, top+13, 12.5, True)
        box = (self.left+38, self.h-top-240, self.width-60, 200)
        ox = map_point(min(max(0, xr[0]), xr[1]), yr[0], xr, yr, box)[0]
        oy = map_point(xr[0], min(max(0, yr[0]), yr[1]), xr, yr, box)[1]
        self.c.setFillColorCMYK(0, 0, 0, self.r.ink_black)
        arrow(self.c, (box[0], oy), (box[0]+box[2]+5, oy), self.rng)
        arrow(self.c, (ox, box[1]), (ox, box[1]+box[3]+5), self.rng)
        for index, bounds in enumerate([xr, yr]):
            for i in range(5):
                value = bounds[0]+i/4*(bounds[1]-bounds[0])
                if index == 0:
                    x = map_point(value, yr[0], xr, yr, box)[0]
                    line(self.c, (x, oy-2), (x, oy+2), self.rng)
                    self.text(f'{value:.2g}', x, self.h-oy+15, 10, True)
                else:
                    y = map_point(xr[0], value, xr, yr, box)[1]
                    line(self.c, (ox-2, y), (ox+2, y), self.rng)
                    self.text(f'{value:.2g}', ox-15, self.h-y+3, 10, True)
        for index, points in enumerate(validated):
            mapped = [map_point(x, y, xr, yr, box) for x, y in points]
            for a, b in zip(mapped, mapped[1:]):
                line(self.c, a, b, self.rng, bow=.15)
            for x, y in mapped:
                if index % 2:
                    for a, b in [((x-2,y),(x+2,y)), ((x,y-2),(x,y+2))]:
                        line(self.c, a, b, self.rng, bow=.08)
                else:
                    for a, b in [((x-2,y-2),(x+2,y+2)), ((x-2,y+2),(x+2,y-2))]:
                        line(self.c, a, b, self.rng, bow=.08)
        self.text(str(block.get('x_label', 'x')), self.right-3, top+264, 11, True)
        self.text(str(block.get('y_label', 'y')), self.left+12, top+30, 11)
        self.y = top+295

    def sketch(self, block):
        height = number(block.get('height', 140), 'sketch height')
        if height < 60:
            raise ValueError('Sketch height must be at least 60 points')
        self.ensure(height+30)
        top = self.y
        def position(p):
            if len(p) != 2:
                raise ValueError('Sketch point must have x/y coordinates')
            x, y = number(p[0], 'sketch x'), number(p[1], 'sketch y')
            if not 0 <= x <= 1 or not 0 <= y <= 1:
                raise ValueError('Sketch coordinates must be between 0 and 1')
            return self.left+x*self.width, self.h-(top+10+y*(height-20))
        self.c.setFillColorCMYK(0, 0, 0, self.r.ink_black)
        for path in block.get('paths', []):
            points = [position(v) for v in path]
            for a, b in zip(points, points[1:]):
                line(self.c, a, b, self.rng)
        for label in block.get('labels', []):
            x, y = position([label['x'], label['y']])
            label_text = str(label['text'])
            if x+self.r.width(label_text, 11) > self.right:
                raise ValueError('Sketch label exceeds the page width')
            self.text(label_text, x, self.h-y, 11)
        caption = str(block.get('title', 'Sketch'))
        self.text(caption, (self.left+self.right)/2, top+height+10, 12, True)
        self.y = top+height+30

    def build(self, blocks):
        if not isinstance(blocks, list) or not blocks:
            raise ValueError('Document must contain at least one block')
        for block in blocks:
            kind = block.get('type')
            if kind == 'heading':
                self.ensure(65)
                self.paragraph(block['text'], self.size+1.5)
            elif kind in ('paragraph', 'equation'):
                self.paragraph(block['text'])
            elif kind == 'table':
                self.table(block)
            elif kind == 'plot':
                self.plot(block)
            elif kind == 'sketch':
                self.sketch(block)
            elif kind == 'page_break':
                self.new_page()
            else:
                raise ValueError(f'Unknown block type: {kind}')
        self.c.save()
        return self.buffer.getvalue()
