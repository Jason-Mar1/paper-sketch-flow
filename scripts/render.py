"""Render and mechanically check a paper-sketch-flow figure."""
import argparse
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image, ImageFilter, ImageOps

from canvas_export import export_figure
from drawio import write_drawio
from flow import build


def both(a,b,margin=0):
    return (min(a[2],b[2])-max(a[0],b[0])>margin and
            min(a[3],b[3])-max(a[1],b[1])>margin)


def intersects(points, box, extra=0):
    # Clip each segment to an axis-aligned box, including vertical edges.
    left,top,right,bottom = box
    for (x,y),(u,v) in zip(points,points[1:]):
        lo,hi = 0.,1.
        for a,d,b0,b1 in ((x,u-x,left-extra,right+extra),(y,v-y,top-extra,bottom+extra)):
            if abs(d)<1e-9:
                if not b0<=a<=b1:
                    hi=-1
                    break
            else:
                t,z=(b0-a)/d,(b1-a)/d
                lo,hi=max(lo,min(t,z)),min(hi,max(t,z))
        if hi>=lo:
            return True
    return False


def bounds(d):
    if 'bbox' in d:
        return d['bbox']
    if 'points' in d:
        xx,yy=zip(*d['points'])
        return min(xx),min(yy),max(xx),max(yy)
    if d['kind']=='ellipse':
        x,y=d['cx'],d['cy']
        return x-d['rx'],y-d['ry'],x+d['rx'],y+d['ry']
    x,y=d['x'],d['y']
    return x,y,x+d['w'],y+d['h']


def inspect(c):
    issues = list(c.warnings)
    reasons=c.spec.get('legend',{})
    for role in sorted(c.roles-{'ink','paper','none','muted'}):
        if not str(reasons.get(role,'')).strip():
            issues.append('missing semantic reason for color role '+role)
    if not c.spec.get('source'):
        issues.append('no source or illustrative-use statement')
    texts=[]
    links=[]
    for d in c.items:
        a,b,p,q=bounds(d)
        ext=0 if d.get('stroke')=='none' else d.get('lw',0)/2
        if (not all(math.isfinite(x) for x in (a,b,p,q)) or
            min(a-ext,b-ext,c.width-p-ext,c.height-q-ext)<-0.01):
            issues.append('outside canvas: '+d['group'])
        if d['kind'] in ('text','math'):
            texts.append(d)
        elif d['kind']=='line' and d['group'].startswith(('edge-','mark-')):
            links.append(d)
    for i,d in enumerate(texts):
        desc = '{} ({})'.format(d['group'], d['value'][:52])
        for e in texts[i+1:]:
            if both(d['bbox'],e['bbox'],.7):
                issues.append('text overlap: '+desc+' / '+e['group']+' ('+e['value'][:52]+')')
        for e in links:
            if intersects(e['points'],d['bbox'],e['lw']/2):
                issues.append('line crosses text: '+e['group']+' / '+desc)
        for name,n in c.nodes.items():
            if d['group']!='node-'+name and both(d['bbox'],n['box'],1):
                issues.append('text over another node: '+desc+' / '+name)
    nodes=list(c.nodes.values())
    for i,n in enumerate(nodes):
        for other in nodes[i+1:]:
            if both(n['box'],other['box'],.5):
                issues.append('node overlap: '+n['id']+' / '+other['id'])
        for e in links:
            if e['group'].startswith('edge-') and intersects(e['points'],n['box'],-.25):
                issues.append('edge through node: '+e['group']+' / '+n['id'])
    touched={e[k] for e in c.edges for k in ('from','to')}
    if len(c.nodes)>1:
        for n in nodes:
            if n['id'] not in touched and not n.get('inset'):
                issues.append('isolated node: '+n['id'])
    tips=[]
    for e in links:
        if e['arrow'] and e['group'].startswith('edge-'):
            x,y=e['points'][-1]
            for u,v,group in tips:
                if math.hypot(x-u,y-v)<8:
                    issues.append('crowded arrowheads: '+group+' / '+e['group'])
            tips.append((x,y,e['group']))
    return list(dict.fromkeys(issues))


def export_parts(prefix,c):
    """Export each logical SVG group on transparent paper, with original positions."""
    ns='{http://www.w3.org/2000/svg}'
    root=ET.parse(str(prefix)+'.svg').getroot()
    indexed={g.get('id'):g for g in root.iter(ns+'g')}
    defs=root.findall(ns+'defs')
    grouped={}
    for d in c.items:
        grouped.setdefault(d['group'],[]).append(d)
    records=[]
    with zipfile.ZipFile(str(prefix)+'.parts.zip','w',zipfile.ZIP_DEFLATED) as output:
        for i,(gid,items) in enumerate(grouped.items(),1):
            boxes=[bounds(d) for d in items]
            # Extra clearance for arrowheads, line caps and viewer-specific font metrics.
            pad=math.ceil(max([8]+[d.get('lw',0)*2 for d in items]+
                              [d.get('size',0)*.32 for d in items]))
            x=math.floor(min(b[0] for b in boxes))-pad
            y=math.floor(min(b[1] for b in boxes))-pad
            w=math.ceil(max(b[2] for b in boxes))+pad-x
            h=math.ceil(max(b[3] for b in boxes))+pad-y
            doc=ET.Element(ns+'svg',{'version':'1.1','width':str(w)+'px','height':str(h)+'px',
                                    'viewBox':'{} {} {} {}'.format(x,y,w,h)})
            for definition in defs:
                doc.append(definition)
            doc.append(indexed[gid])
            name='{:02d}-{}.svg'.format(i,gid)
            output.writestr(name, ET.tostring(doc,encoding='utf-8',xml_declaration=True))
            records.append(dict(group=gid,file=name,x=x,y=y,width=w,height=h))
        output.writestr('layout.json',json.dumps(
            dict(canvas=[c.width,c.height],units='px',origin='top-left',parts=records),
            ensure_ascii=False,indent=2))


def previews(prefix):
    resampling=getattr(Image,'Resampling',Image)
    with Image.open(str(prefix)+'.png') as im:
        im=im.convert('RGB')
        if max(im.size)>720:
            im.thumbnail((720,720),resampling.LANCZOS)
        im.save(str(prefix)+'.small.png')
        grey = ImageOps.grayscale(im)
        grey.filter(ImageFilter.GaussianBlur(max(1.5, im.width/230))).save(str(prefix)+'.squint.png')


def verify(prefix,c,scale):
    root=ET.parse(str(prefix)+'.svg').getroot()
    ids={n.get('id') for n in root.iter() if n.get('id')}
    missing={d['group'] for d in c.items}-ids
    if missing:
        raise ValueError('SVG is missing groups: '+', '.join(sorted(missing)))
    tree=ET.parse(str(prefix)+'.drawio')
    cells=tree.findall('.//mxCell')
    cellids={n.get('id') for n in cells}
    if len(cellids)!=len(cells) or any(n.get('parent') not in cellids for n in cells if n.get('parent')):
        raise ValueError('inconsistent drawio document identifiers')
    if len(cells)!=len(c.items)+2+len({d['group'] for d in c.items}):
        raise ValueError('incomplete drawio document')
    with Image.open(str(prefix)+'.png') as im:
        if im.size!=(c.width*scale,c.height*scale):
            raise ValueError('unexpected raster size '+str(im.size))
        im.verify()
    if not Path(str(prefix)+'.pdf').read_bytes().startswith(b'%PDF-'):
        raise ValueError('invalid PDF')


def run(source, dest, scale=2, strict=False, parts=False):
    source=Path(source).resolve()
    spec=json.loads(source.read_text(encoding='utf-8-sig'),parse_constant=reject_constant)
    c=build(spec,source.parent)
    if not isinstance(scale,int) or scale not in (1,2,3,4) or c.width*c.height*scale*scale>80000000:
        raise ValueError('use scale 1..4 and up to 80 megapixels')
    title=spec.get('title') or source.stem
    dest=Path(dest)
    dest.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(prefix='flow-',dir=str(dest)) as tmp:
        prefix=Path(tmp)/source.stem
        c.warnings.extend(export_figure(prefix,c.width,c.height,c.items,title,scale))
        write_drawio(str(prefix)+'.drawio',c.width,c.height,c.items,title)
        verify(prefix,c,scale)
        issues=inspect(c)
        previews(prefix)
        if parts:
            export_parts(prefix,c)
        report=dict(title=title,source=spec.get('source'),style=spec.get('style','paper'),
                    canvas=[c.width,c.height], main_path=c.main,
                    edges=[[e['from'],e['to']] for e in c.edges],
                    nodes=[{'id':n['id'],'kind':n['kind'],'box':n['box']} for n in c.nodes.values()],
                    color_roles={r:{'color':c.colors[r],'meaning':spec.get('legend',{}).get(r,'')}
                                 for r in sorted(c.roles-{'paper','none','muted','ink'})},
                    groups=len({d['group'] for d in c.items}),objects=len(c.items),
                    math_expressions=[d['value'] for d in c.items if d['kind']=='math'],
                    raster_images=sum(d['kind']=='image' for d in c.items),
                    warnings=issues,
                    manual_review=['Read the main route at thumbnail size and in the blurred grayscale preview.',
                                   'Verify the visual operations, layer counts, branches and mathematical conditions against the source.',
                                   'Check final text, color roles, arrows, crossings, and glyphs at the target width.'])
        Path(str(prefix)+'.audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        for f in Path(tmp).iterdir():
            os.replace(str(f),str(dest/f.name))
    print('{}: {} nodes, {} edges, {} groups, {} objects, {} warning(s)'.format(
        source.stem,len(c.nodes),len(c.edges),report['groups'],report['objects'], len(issues)))
    for warning in issues:
        print('  '+warning)
    return 2 if issues and strict else 0


def reject_constant(s):
    raise ValueError('non-finite JSON value '+s)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path,help='JSON figure spec')
    ap.add_argument('--out',required=True,type=Path,help='directory for all exported formats')
    ap.add_argument('--scale',type=int,default=2,choices=(1,2,3,4),help='PNG scale')
    ap.add_argument('--strict',action='store_true',help='return status 2 on review warnings, keeping previews')
    ap.add_argument('--parts',action='store_true',help='also save a ZIP of standalone transparent SVG groups and their coordinates')
    args=ap.parse_args()
    try:
        return run(args.source,args.out,args.scale,args.strict,args.parts)
    except (OSError,KeyError,TypeError,IndexError,ValueError) as exc:
        print('Cannot render {}: {}'.format(args.source,exc),file=sys.stderr)
        return 1


if __name__=='__main__':
    sys.exit(main())
