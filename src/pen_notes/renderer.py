"""Occurrence-specific stroke rendering without machine-specific fonts."""
import math
import random
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from .font import StrokeFont
from .ink import pen_stroke, sample_polyline, math_strokes

ALIASES = {"，": ",", "：": ":", "；": ";", "（": "(", "）": ")", "−": "-", "—": "-", "–": "-", "、": ",", "÷": "/"}
SUPER = dict(zip("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-"))
SUB = dict(zip("₀₁₂₃₄₅₆₇₈₉₊ᵢ", "0123456789+i"))

class StrokeRenderer:
    def __init__(self, font_path=None, text_font=None, seed=42):
        self.font = StrokeFont(font_path)
        self.fallback = self.font
        self.random = random.Random(seed)
        self.stroke_width_scale = 1.3
        self.ink_black = .95
        self.variation_strength = 1.0
        self.casual_mode = True
        self.humanize_math = True
        self.char_occurrences = {}
        self.glyph_stats = []
        self.missing = set()
        self.search_font = None
        if text_font:
            self.search_font = "PenSearch"
            pdfmetrics.registerFont(TTFont(self.search_font, str(text_font)))

    def search_font_for(self, char):
        if self.search_font and ord(char) in pdfmetrics.getFont(self.search_font).face.charToGlyph:
            return self.search_font
        return "Helvetica" if ord(char) < 128 else None

    @staticmethod
    def advance(char,size):
        if char.isspace(): return size*.30
        if char in SUPER or char in SUB: return size*.34
        if char in ",.，。:：;；、′": return size*.38
        if char in "()（）[]": return size*.42
        if char.isascii(): return size*(.55 if char.isalnum() else .52)
        if char in "ΔπθΣ√±≈×μ": return size*.66
        return size*.96

    def width(self,text,size):
        return sum(self.advance(ch,size) for ch in text)

    def draw(self,c,text,x,y,size,font="Hand",center=False):
        rng=self.random
        ink_black=getattr(self,'ink_black',1.)
        # Opt-in controls leave existing reports unchanged while allowing a
        # separate report to use more varied pen movements.
        hand_jitter=getattr(self,'hand_jitter',1.)
        path_variation=getattr(self,'path_variation',1.)
        total=self.width(text,size)
        if center: x-=total/2
        start=x
        variation=self.variation_strength
        advances=[self.advance(ch,size) for ch in text]
        if variation:
            varied=[a*rng.uniform(1-.065*variation,1+.065*variation) for a in advances]
            ratio=total/sum(varied) if sum(varied) else 1
            advances=[a*ratio for a in varied]
        phase=rng.uniform(0,math.tau)
        drift=rng.uniform(-.12,.12)
        baseline_walk=0.
        for i,char in enumerate(text):
            advance=advances[i]
            if char.isspace():
                x+=advance
                continue
            scale_factor=.63 if char in SUPER or char in SUB else 1.0
            vertical=size*.42 if char in SUPER else -size*.17 if char in SUB else 0
            original=SUPER.get(char,SUB.get(char,char))
            selected=self.font
            strokes=selected.glyph(original)
            if not strokes and original in ALIASES:
                original=ALIASES[original]
                strokes=selected.glyph(original)
            if not strokes:
                strokes=self.fallback.glyph(original)
                if strokes: selected=self.fallback
            pen_math=math_strokes(original) if self.casual_mode else None
            cy=y+vertical+(.27+.16*variation)*math.sin(i*.4+phase)+rng.gauss(0,.10+.10*variation)+drift*i/12
            if self.casual_mode:
                baseline_walk=.64*baseline_walk+rng.gauss(0,.23*hand_jitter)
                cy=y+vertical+baseline_walk+drift*i/8
            cx=x+rng.gauss(0,.075+.06*variation)
            scale_x=rng.uniform(1-.035*variation,1+.035*variation) if variation else 1.
            scale_y=rng.uniform(1-.045*variation,1+.045*variation) if variation else 1.
            shear=rng.uniform(-.035*variation,.035*variation) if variation else 0.
            stroke_width=rng.uniform(.31,.40)*(size/12.3)*self.stroke_width_scale
            if self.casual_mode:stroke_width=rng.uniform(.29,.44)*(size/12.3)*self.stroke_width_scale
            pressure_min,pressure_max=stroke_width,stroke_width
            warp_parameters=None
            c.saveState()
            c.setFillColorCMYK(0,0,0,ink_black)
            c.setStrokeColorCMYK(0,0,0,ink_black)
            c.setLineWidth(stroke_width)
            c.setLineCap(1)
            c.setLineJoin(1)
            if char==".":
                c.circle(cx+advance*.42,cy+size*.035,stroke_width*.72,stroke=0,fill=1)
            elif self.casual_mode and (strokes or pen_math):
                if pen_math:
                    if getattr(self,'humanize_math',False):
                        actual=[[(cx+advance*(.5+(px-.5)*scale_x+shear*py),cy+size*scale_factor*py*scale_y) for px,py in s] for s in pen_math]
                    else:
                        actual=[[(cx+advance*px,cy+size*scale_factor*py) for px,py in s] for s in pen_math]
                else:
                    factor=size*.80/selected.height*scale_factor
                    pts=[p for s in strokes for p in s];xc=selected.center_x
                    if not ('\u4e00'<=original<='\u9fff'):
                        xc=(min(p[0] for p in pts)+max(p[0] for p in pts))/2
                        ey=max(p[1] for p in pts)-min(p[1] for p in pts)
                        if ey:factor=min(factor,size*.83*scale_factor/ey)
                    ex=max(p[0] for p in pts)-min(p[0] for p in pts)
                    fx=factor if '\u4e00'<=original<='\u9fff' else min(factor,advance*.90/ex) if ex else factor
                    actual=[[(cx+advance/2+(px-xc)*fx*scale_x+shear*(selected.bottom-py)*factor,cy+(selected.bottom-py)*factor*scale_y) for px,py in s] for s in strokes]
                # Non-affine, occurrence-specific changes alter stroke structure
                # as well as overall size, without changing character topology.
                ax,ay=rng.uniform(.12,.38)*path_variation,rng.uniform(.10,.28)*path_variation
                p1,p2=rng.uniform(0,math.tau),rng.uniform(0,math.tau)
                warp_parameters=[round(v,5) for v in (ax,ay,p1,p2)]
                pressure_min=float('inf');pressure_max=0.
                for s in actual:
                    sampled=sample_polyline(s,.48)
                    shiftx,shifty=rng.gauss(0,.10),rng.gauss(0,.10)
                    tilt=rng.uniform(-.023,.023)
                    endpoint_x,endpoint_y=rng.uniform(-.19,.19),rng.uniform(-.15,.15)
                    changed=[]
                    for j,(px,py) in enumerate(sampled):
                        ux=(px-cx)/max(size,.01);uy=(py-cy)/max(size,.01)
                        frac=j/max(1,len(sampled)-1)-.5
                        wx=ax*math.sin(uy*4.2+p1)+ax*.32*math.sin(ux*3.3+p2)
                        wy=ay*math.sin(ux*4.0+p2)+tilt*(px-cx)
                        changed.append((px+wx+shiftx+frac*endpoint_x,py+wy+shifty+frac*endpoint_y))
                    lo,hi=pen_stroke(c,changed,stroke_width*rng.uniform(.88,1.14),rng,step=.48)
                    pressure_min=min(pressure_min,lo);pressure_max=max(pressure_max,hi)
            elif strokes:
                factor=size*.80/selected.height*scale_factor
                # Preserve the actual stroke paths and each glyph's natural size;
                # do not turn a font outline into a thin contour drawing.
                all_points=[p for s in strokes for p in s]
                xcenter=selected.center_x
                if not ("\u4e00"<=original<="\u9fff"):
                    xcenter=(min(p[0] for p in all_points)+max(p[0] for p in all_points))/2
                    extent_y=max(p[1] for p in all_points)-min(p[1] for p in all_points)
                    if extent_y>0:
                        factor=min(factor,size*.83*scale_factor/extent_y)
                extent_x=max(p[0] for p in all_points)-min(p[0] for p in all_points)
                horizontal=factor
                if not ("\u4e00"<=original<="\u9fff") and extent_x>0:
                    horizontal=min(horizontal,advance*.90/extent_x)
                slope=rng.uniform(-.009,.009)
                for stroke_index,stroke in enumerate(strokes):
                    c.setLineWidth(stroke_width*(1+.13*variation*math.sin(phase+stroke_index*.85)))
                    points=[(cx+advance/2+(px-xcenter)*horizontal*scale_x+shear*(selected.bottom-py)*factor,cy+(selected.bottom-py)*factor*scale_y+slope*(px-xcenter)*horizontal) for px,py in stroke]
                    if len(points)==1:
                        c.circle(points[0][0],points[0][1],stroke_width*.50,stroke=0,fill=1)
                        continue
                    path=c.beginPath()
                    path.moveTo(*points[0])
                    # Catmull-Rom interpolation passes through the sampled pen
                    # positions, making coarse recordings look continuous.
                    for j in range(len(points)-1):
                        p0=points[max(0,j-1)];p1=points[j];p2=points[j+1];p3=points[min(len(points)-1,j+2)]
                        path.curveTo(p1[0]+(p2[0]-p0[0])/6,p1[1]+(p2[1]-p0[1])/6,
                                     p2[0]-(p3[0]-p1[0])/6,p2[1]-(p3[1]-p1[1])/6,*p2)
                    c.drawPath(path,stroke=1,fill=0)
            if not (strokes or pen_math or char == "."):
                self.missing.add(char)
                raise ValueError(f"No stroke glyph for U+{ord(char):04X}; provide a font covering this character")
            c.restoreState()
            occurrence=self.char_occurrences.get(char,0);self.char_occurrences[char]=occurrence+1
            self.glyph_stats.append({"char":char,"x":round(cx,3),"y":round(cy,3),"trajectory":bool(strokes or pen_math),"font":"pen math" if pen_math else selected.name if strokes else "math fallback","width":round(stroke_width,4),"scale_x":round(scale_x,4),"scale_y":round(scale_y,4),"shear":round(shear,4),"occurrence":occurrence,"warp":warp_parameters,"pressure_min":round(pressure_min,4),"pressure_max":round(pressure_max,4),"unsmoothed":self.casual_mode})
            x+=advance
        # One invisible line preserves words when PDF extractors infer spaces
        # from separately transformed characters. Never encode an input path.
        search_font = None
        if self.search_font and all(ord(ch) in pdfmetrics.getFont(self.search_font).face.charToGlyph or ch.isspace() for ch in text):
            search_font = self.search_font
        elif all(ord(ch) < 128 for ch in text):
            search_font = "Helvetica"
        if search_font and text:
            c.saveState()
            t = c.beginText(start, y)
            t.setFont(search_font, size)
            t.setTextRenderMode(3)
            natural = pdfmetrics.stringWidth(text, search_font, size)
            if natural:
                t.setHorizScale(100 * total / natural)
            t.textOut(text)
            c.drawText(t)
            c.restoreState()
        return start,x
