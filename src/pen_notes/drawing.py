"""Pen geometry. Data anchors are exact; only connector strokes are varied."""
import math
from .ink import pen_stroke


def line(canvas, a, b, rng, width=.45, bow=.7):
    dx, dy = b[0]-a[0], b[1]-a[1]
    distance = math.hypot(dx, dy)
    if not distance:
        return
    nx, ny = -dy/distance, dx/distance
    amount = rng.uniform(-bow, bow) * min(1, distance/30)
    count = max(3, math.ceil(distance/3))
    points = []
    for i in range(count+1):
        t = i/count
        off = math.sin(math.pi*t)*amount
        points.append((a[0]+dx*t+nx*off, a[1]+dy*t+ny*off))
    pen_stroke(canvas, points, width*rng.uniform(.85, 1.15), rng, step=.7)


def arrow(canvas, a, b, rng):
    line(canvas, a, b, rng)
    angle = math.atan2(b[1]-a[1], b[0]-a[0])
    for sign in [-1, 1]:
        head = rng.uniform(3, 4)
        theta = angle + sign*.45
        line(canvas, b, (b[0]-head*math.cos(theta), b[1]-head*math.sin(theta)), rng)


def map_point(x, y, xr, yr, box):
    left, bottom, width, height = box
    return (left+(x-xr[0])/(xr[1]-xr[0])*width,
            bottom+(y-yr[0])/(yr[1]-yr[0])*height)
