"""Build semantic figure groups and connectors from the skill's UTF-8 JSON spec."""
import math
import random
import re
from collections import OrderedDict

from glyphs import GLYPHS

DEFAULTS = dict(main='#205785', accent='#AC3D32', frozen='#788695', ink='#182533',
                muted='#52647A', paper='#FFFFFF', none='none')
SIZES = dict(stack=(205,136), tensor=(105,125), grid=(110,135), strip=(26,130),
             sum=(58,58), product=(58,58), concat=(58,58), project=(240,210),
             combine=(240,210), image=(260,160), scores=(360,170), custom=(145,110),
             text=(160,64), math=(160,64))
ID = re.compile(r'[a-zA-Z][a-zA-Z0-9_-]{0,70}\Z')
HAN = re.compile(r'[\u3000-\u303f\u3400-\u9fff\uf900-\ufaff\uff01-\uffef]')
RAW = re.compile(r'\\[a-zA-Z]+|[$]|[a-zA-Z0-9)](?:[_^][{a-zA-Z0-9])')


def pair(value, tag, positive=False):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(tag + ': expected a coordinate pair')
    if any(type(a) not in (int, float) or not math.isfinite(a) or (positive and a <= 0) for a in value):
        raise ValueError(tag + ': invalid coordinate or size')
    return tuple(value)


class Scene:
    def __init__(self, spec, base):
        self.spec = spec
        self.base = base
        self.colors = DEFAULTS.copy()
        self.colors.update(spec.get('colors', {}))
        for role, value in self.colors.items():
            if role != 'none' and not re.fullmatch('#[0-9a-fA-F]{6}', value):
                raise ValueError('Expected #RRGGBB for role '+role)
        self.roles = set()
        self.items = []
        self.warnings = []
        self.group = None
        if spec.get('style','paper') not in ('paper', 'pen'):
            raise ValueError('style must be paper or pen')
        self.pen = spec.get('style') == 'pen'
        self.rng = random.Random(17)
        self.fonts = {'zh': 'KaiTi' if self.pen else 'Microsoft YaHei',
                      'latin': 'Times New Roman' if not self.pen else 'Arial'}
        self.fonts.update(spec.get('fonts',{}))

    def color(self, role):
        if role not in self.colors:
            raise ValueError('unknown color role '+str(role))
        self.roles.add(role)
        return self.colors[role]

    def add(self, kind, **kwargs):
        self.items.append(dict(group=self.group,kind=kind,**kwargs))

    def line(self, points, color, lw=2, dash=False, arrow=False):
        points = [pair(p, self.group) for p in points]
        if len(points) < 2 or (arrow and math.hypot(points[-2][0]-points[-1][0],points[-2][1]-points[-1][1]) < 1):
            raise ValueError(self.group + ': line or arrow too short')
        # Keep measured values and exact geometry intact, even in the pen style.
        if self.pen and lw>=1.6 and not dash and self.group.startswith(('edge-','mark-')):
            new = [points[0]]
            for (x,y), (u,v) in zip(points,points[1:]):
                dist=math.hypot(u-x,v-y)
                if dist > 46:
                    a = self.rng.uniform(-1.1, 1.1)
                    for f in (.22,.48,.72):
                        delta = a*math.sin(f*math.pi) + self.rng.uniform(-.33,.33)
                        new.append((x+(u-x)*f-(v-y)*delta/dist, y+(v-y)*f+(u-x)*delta/dist))
                new.append((u,v))
            points = new
        self.add('line',points=points,stroke=color,lw=lw,dash=dash,arrow=arrow)

    def poly(self, points, fill, stroke='none', lw=0):
        if len(points) < 3:
            raise ValueError(self.group + ': polygon needs at least three points')
        self.add('polygon',points=points,fill=fill,stroke=stroke,lw=lw)

    def rect(self, x, y, w, h, fill, stroke='none', lw=0):
        self.poly([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],fill,stroke,lw)

    def ellipse(self, cx, cy, rx, ry, fill, stroke='none', lw=0):
        self.add('ellipse',cx=cx,cy=cy,rx=rx,ry=ry,fill=fill,stroke=stroke,lw=lw)

    def text(self, x, y, value, size, color, align='center', bold=False, font=None):
        if not value or size<=0 or align not in ('left','center','right'):
            raise ValueError(self.group + ': invalid label or text anchor')
        if RAW.search(value):
            self.warnings.append(self.group + ': check possible raw math/code in "'+value+'"')
        font = font or self.fonts['zh' if HAN.search(value) else 'latin']
        self.add('text',x=x,y=y,value=value,size=size,color=color,font=font,align=align,bold=bold)

    def math(self, x, y, value, size, color, align='center'):
        if not value or '$' in value or '\n' in value or size<=0 or align not in ('left','center','right'):
            raise ValueError(self.group + ': math must be a single expression without dollar signs')
        self.add('math',x=x,y=y,value=value,size=size,color=color,font='STIXGeneral',align=align,bold=False)

    def annotation(self, d, pt, size, role, key='text'):
        x,y = pair(d.get('at', pt), self.group)
        align = d.get('align','center')
        col = self.color(d.get('role', role))
        if key in d and 'math' in d:
            raise ValueError(self.group+': choose text or math, one per annotation')
        if 'math' in d:
            self.math(x,y,d['math'],d.get('size',size),col,align)
        else:
            self.text(x,y,d[key],d.get('size',size),col,align,d.get('bold',False),d.get('font'))


def layout(spec):
    nodes = OrderedDict()
    for original in spec['nodes']:
        n = original.copy()
        name = n['id']
        if not ID.fullmatch(name) or name in nodes:
            raise ValueError('use a unique ASCII node id: '+name)
        if n['kind'] not in SIZES:
            raise ValueError('unknown kind {} in {}'.format(n['kind'],name))
        n['size'] = pair(n.get('size', SIZES[n['kind']]), name, True)
        nodes[name] = n
    if not nodes:
        raise ValueError('empty diagram')
    auto = not any('at' in n for n in nodes.values())
    natural_w = math.ceil(sum(n['size'][0] for n in nodes.values()) + 104*(len(nodes)-1)+128)
    natural_h = math.ceil(max(n['size'][1] for n in nodes.values()) + 232)
    if not auto and 'canvas' not in spec:
        raise ValueError('explicit node coordinates require canvas')
    w,h = pair(spec.get('canvas',[natural_w,natural_h]), 'canvas', True)
    if min(w,h)<100 or max(w,h)>12000 or w*h>36000000 or int(w)!=w or int(h)!=h:
        raise ValueError('canvas must be integer pixels, 100..12000 on each side and <=36 MP')
    if auto:
        gap = (w - 128 - sum(n['size'][0] for n in nodes.values()))/max(1,len(nodes)-1)
        if len(nodes)>1 and gap<40:
            raise ValueError('not enough room for auto layout, enlarge canvas or set explicit coordinates')
        left = 64
        for n in nodes.values():
            n['at'] = (left+n['size'][0]/2 if len(nodes)>1 else w/2, h/2)
            left += n['size'][0]+gap
    for n in nodes.values():
        n['at'] = pair(n.get('at'),n['id']+' at')
        x,y = n['at']
        nw,nh = n['size']
        n['box'] = x-nw/2, y-nh/2,x+nw/2,y+nh/2
    edges = spec.get('edges')
    if edges is None:
        if not auto and len(nodes)>1:
            raise ValueError('explicit layouts require edges (use [] for independent panels)')
        names = list(nodes)
        edges = [{'from':a, 'to':b} for a,b in zip(names,names[1:])]
    arcs = set()
    for edge in edges:
        a,b = edge['from'], edge['to']
        if a not in nodes or b not in nodes:
            raise ValueError('unknown edge endpoint: '+str(a)+' -> '+str(b))
        if a==b and not edge.get('via'):
            raise ValueError('a loop needs explicit ports and via points')
        arcs.add((a,b))
    main = spec.get('main_path',list(nodes) if auto and 'edges' not in spec else [])
    if any(name not in nodes for name in main):
        raise ValueError('unknown node on main_path')
    for a,b in zip(main,main[1:]):
        if (a,b) not in arcs:
            raise ValueError('missing directed edge on main_path: '+a+' -> '+b)
    return int(w),int(h),nodes,edges,main


def port(n, side, gap, offset=0):
    x,y=n['at']
    w,h=n['size']
    pts = {'l':(x-w/2-gap,y),'r':(x+w/2+gap,y),
           't':(x,y-h/2-gap),'b':(x,y+h/2+gap)}
    if side not in pts:
        raise ValueError('use l/r/t/b ports for '+n['id'])
    if abs(offset) > (h if side in 'lr' else w)/2:
        raise ValueError(n['id']+': port offset lies outside the selected side')
    a,b=pts[side]
    return (a,b+offset) if side in 'lr' else (a+offset,b)


def route(c,e,nodes,primary):
    a,b=nodes[e['from']],nodes[e['to']]
    dx=b['at'][0]-a['at'][0]
    dy=b['at'][1]-a['at'][1]
    default = ('rl' if dx>=0 else 'lr') if abs(dx)>=abs(dy) else ('bt' if dy>=0 else 'tb')
    ports = e.get('ports',default)
    if len(ports)!=2:
        raise ValueError(c.group+': invalid ports')
    via = [pair(p, c.group+' via') for p in e.get('via',[])]
    start=port(a,ports[0],e.get('gap',7),e.get('start_offset',0))
    end=port(b,ports[1],e.get('gap',7),e.get('end_offset',0))
    points = [start]+via+[end]
    if not via and ports[0]!=ports[1]:
        ux,uy = end[0]-start[0],end[1]-start[1]
        if {'r':ux,'l':-ux,'b':uy,'t':-uy}[ports[0]]<=0:
            raise ValueError(c.group + ': edge reverses at source, adjust node spacing, ports or via')
    if math.hypot(points[-1][0]-points[-2][0],points[-1][1]-points[-2][1])<14:
        c.warnings.append(c.group+': short last segment may hide arrow')
    role=e.get('role','main')
    if e.get('dash') and not (e.get('meaning') or e.get('label') or e.get('math')):
        c.warnings.append(c.group+': explain the dashed edge')
    c.line(points,c.color(role),e.get('lw',3.6 if primary else 2.55),e.get('dash',False),e.get('arrow',True))
    if 'label' in e or 'math' in e:
        aa,bb=max(zip(points,points[1:]),key=lambda p:math.hypot(p[0][0]-p[1][0],p[0][1]-p[1][1]))
        p=((aa[0]+bb[0])/2,(aa[1]+bb[1])/2-19)
        c.annotation(e,p,18,role,'label')


def place(c,n):
    c.group = 'node-'+n['id']
    cx,cy=n['at']
    x,y,x2,y2=n['box']
    w,h=n['size']
    k=n['kind']
    col=c.color(n.get('role','ink' if k in ('text','math','image') else 'main'))
    if k=='text':
        c.text(cx,cy,n['value'],n.get('text_size',23),col,bold=n.get('bold',True))
    elif k=='math':
        c.math(cx,cy,n['value'],n.get('text_size',28),col)
    else:
        GLYPHS[k](c,n,x,y,w,h,col)
    if 'label' in n:
        side = n.get('label_side','top')
        if side not in ('top','bottom'):
            raise ValueError(c.group+': label_side is top or bottom')
        size=n.get('label_size',23)
        dy = size*.65+13+(45 if 'ranges' in n and side=='top' else 0)
        c.text(cx, y-dy if side=='top' else y2+dy,n['label'],size,
               c.color(n.get('label_role','ink')),bold=True)
    below = y2 + (n.get('label_size',23)*1.45+14 if 'label' in n and n.get('label_side')=='bottom' else 0)
    if 'caption' in n:
        size=n.get('caption_size',18)
        c.text(cx,below+13+size*.65,n['caption'],size,c.color(n.get('caption_role','muted')))
        below+=13+size*1.4
    if 'formula' in n:
        size=n.get('formula_size',25)
        c.math(cx,below+13+size*.71,n['formula'],size,c.color(n.get('formula_role','ink')))


def build(spec,base):
    c=Scene(spec,base)
    c.width,c.height,c.nodes,c.edges,c.main=layout(spec)
    primary=set(zip(c.main,c.main[1:]))
    if len(c.nodes)>1 and not c.main:
        c.warnings.append('main_path unspecified: inspect reading order manually')
    for i,e in enumerate(c.edges):
        c.group='edge-{}-{}-{}'.format(i+1,e['from'],e['to'])
        route(c,e,c.nodes,(e['from'],e['to']) in primary)
    for n in c.nodes.values():
        place(c,n)
    for i,d in enumerate(spec.get('notes',[])):
        c.group='note-'+str(i+1)
        c.annotation(d,None,21,'ink')
    for i,d in enumerate(spec.get('marks',[])):
        c.group='mark-'+str(i+1)
        c.line(d['points'],c.color(d.get('role','muted')),d.get('lw',1.5),d.get('dash',False),d.get('arrow',False))
    return c
