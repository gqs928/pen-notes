"""Read stroke data without extracting archives or using operating-system fonts."""
from functools import lru_cache
from pathlib import Path
import json
import math
import statistics
import struct
import zipfile


class StrokeFont:
    def __init__(self, filename=None):
        path = Path(filename) if filename else Path(__file__).with_name('demo_strokes.json')
        self.name = 'demo strokes' if filename is None else 'external strokes'
        self.archive = None
        self.data = {}
        if path.suffix.lower() == '.json':
            self.data = json.loads(path.read_text(encoding='utf-8'))['glyphs']
            if not isinstance(self.data, dict) or not self.data:
                raise ValueError('Font must contain a nonempty glyph mapping')
            self.keys = set(self.data)
        else:
            self.archive = zipfile.ZipFile(path)
            entries = self.archive.infolist()
            if len(entries) > 100000 or sum(v.file_size for v in entries) > 128 * 1024 * 1024:
                raise ValueError('Stroke archive exceeds the supported resource limit')
            self.keys = set(self.archive.namelist())
        boxes = []
        for ch in '实验数据测量平均值ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789':
            strokes = self.glyph(ch)
            if strokes:
                points = [p for stroke in strokes for p in stroke]
                xs, ys = zip(*points)
                if max(ys) > min(ys):
                    boxes.append((max(ys)-min(ys), (min(xs)+max(xs))/2, max(ys)))
        if not boxes:
            for key in list(self.keys)[:100]:
                ch = chr(int(key)) if self.archive and key.isdecimal() else key
                if len(ch) != 1:
                    continue
                strokes = self.glyph(ch)
                if strokes:
                    xs, ys = zip(*(p for stroke in strokes for p in stroke))
                    if max(ys) > min(ys):
                        boxes.append((max(ys)-min(ys), (min(xs)+max(xs))/2, max(ys)))
        if not boxes:
            raise ValueError('Font has no usable character trajectories')
        self.height, self.center_x, self.bottom = [statistics.median(v[i] for v in boxes) for i in range(3)]

    @lru_cache(maxsize=1600)
    def glyph(self, char):
        if not self.archive:
            strokes = self.data.get(char)
            if strokes is None:
                return None
        else:
            key = str(ord(char))
            if key not in self.keys:
                return None
            info = self.archive.getinfo(key)
            if info.file_size > 1024 * 1024:
                raise ValueError('Glyph exceeds resource limit')
            raw = self.archive.read(key)
            if len(raw) < 10:
                raise ValueError('Truncated glyph')
            code, count = struct.unpack_from('>HI', raw)
            if code != ord(char) or count % 2 or count > 50000:
                raise ValueError('Unsupported glyph header')
            end = 6+count*4
            if end+4 > len(raw):
                raise ValueError('Truncated glyph coordinates')
            coords = struct.unpack_from('>'+str(count)+'f', raw, 6)
            flags = raw[end+4:]
            nflags = struct.unpack_from('>I', raw, end)[0]
            if nflags != len(flags) or nflags != count//2 or not set(flags) <= {0, 1}:
                raise ValueError('Invalid stroke flags')
            strokes = []
            for i, flag in enumerate(flags):
                if flag == 0 or not strokes:
                    strokes.append([])
                strokes[-1].append((coords[2*i], coords[2*i+1]))
        if not strokes or any(not stroke for stroke in strokes):
            raise ValueError('Glyph contains empty strokes')
        for stroke in strokes:
            for point in stroke:
                if len(point) != 2 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in point):
                    raise ValueError('Glyph contains invalid coordinates')
        return strokes
