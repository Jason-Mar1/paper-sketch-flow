"""Parametric shapes for research figures. Geometries use top-left canvas coordinates."""
import base64
import io
import math
from pathlib import Path

from PIL import Image, ImageOps


def blend(a, b, fraction):
    def rgb(col):
        return [int(col[i:i+2], 16) for i in (1, 3, 5)]
    return '#' + ''.join('%02X' % round(x + (y - x) * fraction) for x, y in zip(rgb(a), rgb(b)))


def tint(col, fraction):
    return blend(col, '#FFFFFF', fraction)


def parallel_grid(c, o, u, v, nx, ny, stroke, lw):
    x, y = o
    for first, second, divisions in ((u, v, nx), (v, u, ny)):
        for i in range(1, divisions):
            a = x + i * first[0] / divisions
            b = y + i * first[1] / divisions
            c.line([(a, b), (a + second[0], b + second[1])], stroke, lw)


def parallelogram(c, o, u, v, fill, edge, lw=1):
    x, y = o
    c.poly([(x, y), (x + u[0], y + u[1]),
            (x + u[0] + v[0], y + u[1] + v[1]), (x + v[0], y + v[1])], fill, edge, lw)


def count(n, key, default, low=1, high=48):
    i = n.get(key, default)
    if type(i) is not int or not low <= i <= high:
        raise ValueError("{}: {} must be an integer in {}..{}".format(n['id'], key, low, high))
    return i


def tensor(c, n, x, y, w, h, col):
    # The depth faces share one projection, so grid lines end on the same edges.
    dx, dy = w * .34, min(.185 * h, w * .15)
    a, u, v, z = (x, y + dy), (w - dx, dy), (0, h - 2*dy), (dx, -dy)
    front = (x + u[0], y + 2*dy)
    k = count(n, 'grid', 8, 2, 24)
    depth = count(n, 'slices', 5, 1, 24)
    edge = tint(col, .06)
    parallelogram(c, a, z, u, tint(col, .66), edge, 1)
    parallel_grid(c, a, z, u, depth, k, '#FFFFFF', .85)
    parallelogram(c, front, z, v, col, edge)
    parallel_grid(c, front, z, v, depth, 1, tint(col, .53), .85)
    parallelogram(c, a, u, v, tint(col, .28), edge)
    parallel_grid(c, a, u, v, k, k, '#FFFFFF', 1.05)


def stack(c, n, x, y, w, h, col):
    layers = count(n, 'layers', 5, 1, 48)
    frozen = count(n, 'frozen', 0, 0, layers)
    k = count(n, 'grid', 7, 2, 18)
    step = w / (layers + 1.3) if layers > 1 else 0
    face = w - (layers - 1) * step
    rim = min(face * .14, 6)
    rise = min(.14*h, .45*face)
    for i in range(layers):
        base = c.color('frozen') if i < frozen else col
        xi = x + i * step
        u, v = (face-rim, rise), (0, h-rise-rim*.5)
        ori = (xi, y + rim*.5)
        z = (rim, -rim*.5)
        edge = tint(base, .18)
        parallelogram(c, ori, u, z, tint(base, .7), edge, .85)
        parallelogram(c, (xi+u[0], y+rise+rim*.5), z, v, base, edge, .9)
        parallelogram(c, ori, u, v, tint(base, .40 if i >= frozen else .62), edge, .9)
        parallel_grid(c, ori, u, v, max(2, round(k*face/h)), k, '#FFFFFF', .9)
    if n.get('ranges'):
        if not 0 < frozen < layers:
            raise ValueError(n['id'] + ': ranges require both frozen and trainable layers')
        if len(n['ranges']) != 2:
            raise ValueError(n['id'] + ': ranges needs two labels')
        # A pair of unfilled braces labels the exact split without adding a panel.
        for l, r, color, label in [(x, x + frozen*step-4, c.color('muted'), n['ranges'][0]),
                                     (x + frozen*step + 4, x+w, col, n['ranges'][1])]:
            c.line([(l, y-9), (l, y-16), (r, y-16), (r, y-9)], color, 1.4)
            c.text((l+r)/2, y-34, label, n.get('range_size', 17), color)


def grid(c, n, x, y, w, h, col):
    rows = count(n, 'rows', 6, 1, 24)
    cols = count(n, 'cols', 5, 1, 24)
    data = n.get('values')
    if data is not None and (len(data) != rows or any(len(r) != cols for r in data)):
        raise ValueError(n['id'] + ': values must match rows and cols')
    gap = min(4, w/cols*.13, h/rows*.13)
    cw, ch = (w+gap)/cols, (h+gap)/rows
    for i in range(rows):
        for j in range(cols):
            v = data[i][j] if data is not None else None
            if v is not None and (not isinstance(v, (float, int)) or not 0 <= v <= 1):
                raise ValueError(n['id'] + ': grid values must be in [0,1]')
            t = .92 - .87*v if v is not None else .41
            c.rect(x+j*cw, y+i*ch, cw-gap, ch-gap, tint(col, t), tint(col, .22), .7)


def strip(c, n, x, y, w, h, col):
    values = n.get('values')
    cells = count(n, 'cells', len(values) if values is not None else 14, 1, 96)
    if values is not None and (len(values) != cells or any(not 0 <= v <= 1 for v in values)):
        raise ValueError(n['id'] + ': one value in [0,1] per cell is required')
    vertical = h > w
    length = (h if vertical else w)/cells
    gap = min(1.9, length*.20)
    for i in range(cells):
        fill = tint(col, .91-.88*values[i]) if values is not None else tint(col, .20)
        if vertical:
            c.rect(x, y + i*length, w, length-gap, fill)
        else:
            c.rect(x + i*length, y, length-gap, h, fill)


def projection(c, n, x, y, w, h, col):
    """A unit global direction g and a local feature r. Residual is perpendicular to g."""
    combine = n['kind'] == 'combine'
    main, accent, ink = c.color('main'), c.color('accent'), c.color('ink')
    t = min(w / 240, h / 210)
    ox, oy = x + w/2 - (69 if combine else 94)*t, y + h/2 + 76*t
    size = n.get('symbol_size', max(14, 22*t))
    # (5,-12)/13 and (12,5)/13 are orthonormal in canvas coordinates.
    def p(u, v):
        return (ox + t*(5*u + 12*v)/13., oy + t*(-12*u + 5*v)/13.)
    def arrow(a,b,color,weight=2.9,dash=False):
        c.line([p(*a),p(*b)],color,weight*max(.7,t),dash=dash,arrow=True)
    def symbol(a, b, label, color, align='center'):
        c.math(a, b, label, size, color, align)
    o = (0,0)
    g = (166, 0)
    if not combine:
        proj, r = (104,0), (104,151)
        c.line([p(*proj), p(*r)], accent, 2.1*t, dash=True)
        arrow(o, g, main)
        arrow(o, r, accent)
        c.line([p(90,0),p(90,14),p(104,14)],ink,1.45*t)
        c.ellipse(*p(*proj), 3.6*t, 3.6*t, '#FFFFFF', main, 1.7*t)
        symbol(p(*r)[0]+9*t, p(*r)[1]+1*t, n.get('r', 'r'),accent,'left')
        symbol(p(*g)[0]-9*t, p(*g)[1]-16*t, n.get('g',r'\hat{g}'),main)
        symbol(p(104,86)[0]+4*t,p(104,86)[1]-18*t,n.get('residual',r'r_{\perp}'),accent)
    else:
        a = n.get('alpha',.25)
        if not isinstance(a,(int,float)) or not 0 < a <= .65:
            raise ValueError(n['id'] + ': the scaled diagram supports 0 < alpha <= 0.65')
        b = (166, 166*a)
        norm = (1+a*a)**.5
        f = (166/norm, 166*a/norm)
        arc = [p(166*math.cos(i/100),166*math.sin(i/100)) for i in range(-25,78,2)]
        c.line(arc, tint(c.color('muted'), .57), 1.25*t)
        arrow(o,g,main)
        arrow(g,b,accent,2.7)
        c.line([p(*b),p(*f)],ink,1.1*t, dash=True)
        arrow(o,f,ink,3.3)
        symbol(p(*g)[0]-16*t,p(*g)[1]-10*t,n.get('g',r'\hat{g}'),main)
        symbol(p(*f)[0]+11*t, p(*f)[1]+12*t, n.get('result',r'f'), ink, 'left')
        symbol(p(*b)[0]+4*t, p(*g)[1]-17*t,n.get('delta',r'\alpha\hat{r}_{\perp}'),accent,'left')
    c.ellipse(ox,oy,3.8*t,3.8*t,ink)


def operator(c, n, x, y, w, h, col):
    cx, cy = x+w/2, y+h/2
    r = min(w,h)*.475
    c.ellipse(cx,cy,r,r,'#FFFFFF',col,2.7)
    kind = n['kind']
    if kind in ('sum','product'):
        for ang in ((0, math.pi/2) if kind == 'sum' else (math.pi/4, -math.pi/4)):
            dx,dy = r*.56*math.cos(ang), r*.56*math.sin(ang)
            c.line([(cx-dx,cy-dy),(cx+dx,cy+dy)], col, 2.9)
    else:
        c.math(cx,cy,n.get('symbol',r'\Vert'),min(w,h)*.46,col)


def score(c,n,x,y,w,h,col):
    """Measured values on a shared, labelled 0–1 axis. Thresholds use a distinct mark."""
    rows = n['scores']
    cuts = n.get('thresholds',[])
    if not rows or any(not 0 <= d['value'] <= 1 for d in rows) or any(not 0 <= a <= 1 for a in cuts):
        raise ValueError(n['id'] + ': provide scores and thresholds in [0,1]')
    muted = c.color('muted')
    s = n.get('text_size', 20)
    left = x+n.get('left_pad', 74)
    right = x+w-n.get('right_pad',50)
    if right-left < 64 or h < (len(rows)+1)*s:
        raise ValueError(n['id']+': score chart needs more space')
    top, bottom = y+s*1.55, y+h-s*.8
    for i,cut in enumerate(cuts):
        a = left + cut*(right-left)
        color = c.color(n.get('cut_roles', ['muted']*len(cuts))[i])
        c.line([(a,top-2),(a,bottom)], color, 1.8, dash=True)
        c.text(a, y+s*.55, format(cut,'.2f'), s*.90,color, bold=True)
    for i,d in enumerate(rows):
        b = top + (i+.5)*(bottom-top)/len(rows)
        end = left+(right-left)*d['value']
        color = c.color(d['role']) if 'role' in d else col
        c.text(left-13,b,d['label'],s,c.color('ink'),'right')
        c.line([(left,b),(right,b)],tint(muted,.78),1.8)
        if end > left:
            c.line([(left,b),(end,b)],color,5)
        c.ellipse(end,b,6.1,6.1,color,'#FFFFFF',1.5)
        c.text(right+12,b,d.get('display','{:.2f}'.format(d['value'])),s,color,'left',bold=True)
    for v in (0,1):
        c.text(left+(right-left)*v, bottom+s*.34, str(v), s*.8,muted)


def photo(c, n, x, y, w, h, col):
    path = Path(c.base, n['file']).resolve()
    if not path.is_file():
        raise ValueError(n['id'] + ': missing image ' + str(path))
    with Image.open(str(path)) as source:
        img = ImageOps.exif_transpose(source)
        if img.mode not in ('RGBA','RGB'):
            img = img.convert('RGBA')
        ratio = min(w/img.width, h/img.height)
        dw, dh = img.width*ratio, img.height*ratio
        buf = io.BytesIO()
        img.save(buf,format='PNG')
    url = 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')
    c.add('image',x=x+(w-dw)/2,y=y+(h-dh)/2,w=dw,h=dh,data=url)


def custom(c,n,x,y,w,h,col):
    """Local normalized geometry gives new operators a route outside the built-in library."""
    def pt(p):
        a,b=p
        if not 0<=a<=1 or not 0<=b<=1:
            raise ValueError(n['id'] + ': custom coordinates must be in [0,1]')
        return (x+a*w,y+b*h)
    if not n.get('parts'):
        raise ValueError(n['id']+': supply custom parts')
    for d in n['parts']:
        k = d['kind']
        color = c.color(d.get('role',n.get('role','main')))
        fill = c.color(d.get('fill','none'))
        width = d.get('lw',2)
        if k == 'line':
            c.line([pt(p) for p in d['points']], color,width,d.get('dash',False),d.get('arrow',False))
        elif k == 'polygon':
            c.poly([pt(p) for p in d['points']],fill,color,width)
        elif k == 'ellipse':
            c.ellipse(*pt(d['at']),w*d['r'][0],h*d['r'][1],fill,color,width)
        elif k in ('math','text'):
            (c.text if k=='text' else c.math)(*pt(d['at']),d['value'],d.get('size',20),color,d.get('align','center'))
        else:
            raise ValueError(n['id'] + ': unknown part '+k)


GLYPHS = {'stack':stack, 'tensor':tensor, 'grid':grid, 'strip':strip,
          'project':projection, 'combine':projection, 'sum':operator, 'product':operator,
          'concat':operator, 'scores':score, 'image':photo, 'custom':custom}
