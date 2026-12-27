"""Optional Blender 4.5 helper for paper-sketch-flow. Use blender -b --factory-startup -P ... -- ..."""
import argparse
import json
import math
from pathlib import Path
import runpy
import sys

def read_config(opts):
    data=json.loads(opts.input.read_text(encoding='utf-8-sig'))
    ns=data.get('nodes',[])
    ids=[n['id'] for n in ns]
    if len(set(ids))!=len(ids):
        raise ValueError('Expected unique node IDs.')
    nodes=dict(zip(ids,ns))
    folder=opts.out.resolve()
    if opts.scene=='encoder':
        part=nodes.get(opts.node,{})
        if part.get('kind')!='stack':
            raise ValueError('Select a stack node with --node. The default id is encoder.')
        size=part.get('layers')
        frozen=part.get('frozen')
        if not (type(size) is int and 2<=size<=12 and type(frozen) is int and 0<=frozen<=size):
            raise ValueError('This template requires 2 to 12 layers and an explicit frozen prefix length from 0 to layers.')
        return dict(folder=folder,count=size,frozen=frozen)
    def grid(name):
        values=nodes.get(name,{}).get('values')
        def valid(row):
            return (isinstance(row,list) and len(row)==6 and
                    all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=1 for v in row))
        if not (isinstance(values,list) and len(values)==6 and all(valid(row) for row in values)):
            raise ValueError('Expected a numeric 6x6 grid with values in [0,1] for '+name)
        return values
    d,m=grid('density'),grid('mask')
    if any(a not in (0,1) for r in m for a in r):
        raise ValueError('mask must be binary')
    p=[[x*y for x,y in zip(a,b)] for a,b in zip(d,m)]
    if 'masked' in nodes:
        supplied=grid('masked')
        if any(abs(v-w)>1.e-7 for a,b in zip(supplied,p) for v,w in zip(a,b)):
            raise ValueError('masked does not match density times mask')
    return dict(folder=folder,grids=[d,m,p])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scene',choices=['encoder','mask'],required=True)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--node',default='encoder')
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--samples',type=int,default=16)
    parser.add_argument('--cpu',action='store_true')
    opts=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:])
    if not 1<=opts.samples<=2048:
        parser.error('Set --samples between 1 and 2048.')
    config=read_config(opts)
    import bpy
    if not bpy.app.background:
        raise RuntimeError('This builder only creates a new background scene. Start Blender with -b.')
    folder=config['folder']
    folder.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    gpu=False
    if not opts.cpu:
        try:
            p=bpy.context.preferences.addons['cycles'].preferences
            p.compute_device_type='OPTIX'
            p.refresh_devices()
            for d in p.devices:
                d.use=(d.type=='OPTIX')
                gpu|=bool(d.use)
        except (AttributeError,RuntimeError,TypeError,KeyError):
            gpu=False
    scene_file=Path(__file__).resolve().parent/'blender'/(opts.scene+'.py')
    runpy.run_path(str(scene_file),init_globals={'CONFIG':config})
    s=bpy.context.scene
    s.cycles.device='GPU' if gpu else 'CPU'
    s.cycles.use_denoising=True
    s.cycles.denoiser='OPTIX' if gpu else 'OPENIMAGEDENOISE'
    s.cycles.samples=opts.samples
    s.render.use_persistent_data=True
    shots=[(103,'encoder')] if opts.scene=='encoder' else [(12,'density'),(68,'masked')]
    # Keep the most informative frame open when the user inspects the .blend.
    s.frame_set(shots[-1][0])
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/(opts.scene+'.blend')))
    for frame,name in shots:
        s.frame_set(frame)
        s.render.filepath=str(folder/(name+'.png'))
        bpy.ops.render.render(write_still=True)
    print('Rendered',opts.scene,s.cycles.device,[(name+'.png',frame) for frame,name in shots],flush=True)
if __name__=='__main__':
    main()
