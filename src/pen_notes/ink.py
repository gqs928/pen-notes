"""Render sampled pen movement with local width variation and unfiltered joins."""
import math

def sample_polyline(points,step=.48):
    if not points:return []
    out=[points[0]]
    for a,b in zip(points,points[1:]):
        distance=math.hypot(b[0]-a[0],b[1]-a[1])
        count=max(1,math.ceil(distance/step))
        for j in range(1,count+1):
            t=j/count;out.append((a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t))
    return out

def pen_stroke(c,points,width,rng,step=.48,taper=True):
    """Coordinates use PDF's upward y. Corners follow the recorded points."""
    ps=sample_polyline(points,step)
    if not ps:return (0.,0.)
    if len(ps)==1:
        c.circle(ps[0][0],ps[0][1],width*.38,stroke=0,fill=1);return (width,width)
    distances=[0.]
    for a,b in zip(ps,ps[1:]):distances.append(distances[-1]+math.hypot(b[0]-a[0],b[1]-a[1]))
    length=distances[-1] or 1.
    knots=[rng.uniform(-.20,.20) for _ in range(6)]
    gradient=rng.uniform(-.20,.20)
    left=[];right=[];widths=[]
    for j,(x,y) in enumerate(ps):
        t=distances[j]/length
        z=t*5;k=min(4,int(z));f=z-k;f=f*f*(3-2*f)
        pressure=1+knots[k]*(1-f)+knots[k+1]*f+gradient*(t-.5)
        if taper:
            pressure*=(.57+.48*(1-math.exp(-t/.055)))*(.48+.57*(1-math.exp(-(1-t)/.07)))
        local=max(width*.32,width*pressure);widths.append(local)
        a=ps[max(0,j-1)];b=ps[min(len(ps)-1,j+1)]
        dx,dy=b[0]-a[0],b[1]-a[1];norm=math.hypot(dx,dy) or 1.
        nx,ny=-dy/norm,dx/norm;rad=local/2
        left.append((x+nx*rad,y+ny*rad));right.append((x-nx*rad,y-ny*rad))
    # Consistent winding makes crossing pen strokes add ink rather than cut holes.
    path=c.beginPath()
    # Short ribbon pieces preserve crossing-stroke unions while avoiding
    # redundant shared vertices in the printer's vector spool.
    for j in range(0,len(ps)-1,5):
        stop=min(len(ps)-1,j+5)
        outline=left[j:stop+1]+list(reversed(right[j:stop+1]))
        path.moveTo(*(round(v,3) for v in outline[0]))
        for p in outline[1:]:path.lineTo(*(round(v,3) for v in p))
        path.close()
    for j in (0,len(ps)-1):
        x,y=ps[j];rad=widths[j]/2
        cap=[(x+rad*math.cos(-k*math.tau/10),y+rad*math.sin(-k*math.tau/10)) for k in range(10)]
        path.moveTo(*cap[0])
        for p in cap[1:]:path.lineTo(*p)
        path.close()
    c.drawPath(path,stroke=0,fill=1,fillMode=1)
    return (min(widths),max(widths))

def math_strokes(char):
    if char=='∂':return [[(.22,.81),(.40,.89),(.65,.79),(.79,.61),(.82,.39),(.73,.19),(.55,.10),(.33,.12),(.18,.27),(.20,.45),(.35,.58),(.56,.59),(.75,.49)]]
    if char=='μ':return [[(.16,.78),(.16,.26),(.20,.14),(.31,.10),(.42,.14),(.48,.27),(.48,.73),(.48,.27),(.53,.14),(.64,.10),(.76,.14),(.82,.27),(.82,-.12)]]
    if char=='Δ':return [[(.10,.09),(.50,.84),(.92,.10),(.10,.09)]]
    if char=='π':return [[(.06,.66),(.46,.69),(.94,.65)],[(.30,.67),(.29,.40),(.23,.10)],[(.74,.66),(.72,.36),(.75,.12),(.87,.14)]]
    if char=='θ':return [[(.50+.34*math.cos(a*math.tau/24),.47+.38*math.sin(a*math.tau/24)) for a in range(25)],[(.18,.46),(.50,.49),(.82,.47)]]
    if char=='Σ':return [[(.90,.84),(.12,.83),(.52,.46),(.12,.10),(.92,.11)]]
    if char=='√':return [[(.03,.34),(.18,.42),(.31,.10),(.50,.84),(.98,.84)]]
    if char=='×':return [[(.12,.72),(.87,.15)],[(.88,.73),(.11,.14)]]
    if char=='±':return [[(.08,.57),(.91,.56)],[(.50,.82),(.49,.30)],[(.10,.12),(.91,.13)]]
    if char=='≈':return [[(.07+i*.086,.60+row+.075*math.sin(i*math.pi/5)) for i in range(11)] for row in (0.,-.28)]
    return None
