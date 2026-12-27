"""Construct an editable, numbered 2–12 layer encoder. Called only by blender_parts.py."""
import bpy,math,sys,json
from pathlib import Path
from mathutils import Vector
from math import sin,cos,pi,radians
HERE=CONFIG['folder']
N_LAYERS=CONFIG['count']
FROZEN=CONFIG['frozen']
center=(N_LAYERS-1)/2
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.cycles.samples=12
sc.cycles.max_bounces=3
sc.cycles.diffuse_bounces=2
sc.cycles.glossy_bounces=2
sc.cycles.transparent_max_bounces=3
sc.cycles.transmission_bounces=1
sc.cycles.use_denoising=True
sc.cycles.use_adaptive_sampling=True
sc.cycles.adaptive_threshold=.055
sc.render.use_persistent_data=True
sc.render.film_transparent=True
sc.render.resolution_x=1200
sc.render.resolution_y=900
sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGBA'
sc.render.image_settings.color_depth='8'
sc.render.image_settings.compression=20
sc.render.fps=15
sc.frame_start=1
sc.frame_end=135
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=.2
sc.world=bpy.data.worlds.new('Soft daylight')
sc.world.use_nodes=True
bg=sc.world.node_tree.nodes.get('Background')
bg.inputs['Color'].default_value=(0.76,.86,1.,1)
bg.inputs['Strength'].default_value=.58
def rgb(h):
    def lin(a):
        v=int(a,16)/255
        return ((v+.055)/1.055)**2.4 if v>.04045 else v/12.92
    return (*[lin(h[j:j+2]) for j in (0,2,4)],1)
def material(name,h,metal=0.,rough=.36,coat=0.):
    m=bpy.data.materials.new(name);m.use_nodes=True
    s=m.node_tree.nodes.get('Principled BSDF')
    m.diffuse_color=rgb(h)
    for k,v in [('Base Color',rgb(h)),('Metallic',metal),('Roughness',rough),('Coat Weight',coat),('Coat Roughness',.22)]:
        s.inputs[k].default_value=v
    return m
def link(o):
    sc.collection.objects.link(o);return o
def root(name):
    o=link(bpy.data.objects.new(name,None));o.empty_display_size=.10
    return o
def cube(name,loc,dim,m,b=0,par=None,seg=3):
    # Create dimensioned mesh geometry instead of an unapplied scale modifier.
    dx,dy,dz=[v*.5 for v in dim]
    vv=[(i*dx,j*dy,k*dz) for k in (-1,1) for j in (-1,1) for i in (-1,1)]
    ff=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(vv,[],ff);mesh.materials.append(m);mesh.update()
    obj=link(bpy.data.objects.new(name,mesh))
    obj.parent=par;obj.location=loc
    if b:
        mod=obj.modifiers.new('Soft edge','BEVEL');mod.width=b;mod.segments=seg;mod.harden_normals=True
        normal=obj.modifiers.new('Weighted studio normals','WEIGHTED_NORMAL');normal.keep_sharp=True
    return obj
def light(name,loc,energy,size,color,target=(0,0,1.6),size_y=None):
    data=bpy.data.lights.new(name,'AREA');data.shape='RECTANGLE';data.size=size;data.size_y=size_y or size;data.energy=energy;data.color=color
    obj=link(bpy.data.objects.new(name,data));obj.location=loc
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    return obj
def fontobj(txt,par,loc,size,mat):
    cv=bpy.data.curves.new('Layer number '+txt,'FONT');cv.body=txt;cv.align_x='CENTER';cv.align_y='CENTER';cv.size=size;cv.extrude=.001;cv.resolution_u=4
    cv.font=font;cv.materials.append(mat)
    obj=link(bpy.data.objects.new('Engraving '+txt,cv));obj.parent=par;obj.location=loc
    obj.rotation_euler=(pi/2,0,0)
    return obj
fontpath=Path('C:/Windows/Fonts/consolab.ttf')
font=bpy.data.fonts.load(str(fontpath)) if fontpath.is_file() else bpy.data.fonts[0]
frozen=material('Frost · titanium','A2AEBD',.30,.32,.22)
main=material('Fine tuning · marine enamel','1357A7',.24,.29,.31)
frozen_rim=material('Frost · polished edge','D5E0EA',.42,.24,.15)
main_rim=material('Enamel · light bevel','62ACEA',.42,.23,.22)
frozen_face=material('Frost · ceramic','BFCBD7',.15,.39)
main_face=material('Enamel · ceramic','3379BA',.12,.34)
silver=material('Satin silver','CBD8E1',.46,.2)
white=material('Cool enamel white','FCFEFF',.06,.32)
slate=material('Graphite','344B63',.34,.42)
accent=material('Cyan enamel','8ED7FF',.10,.35)
grey_tiles=[material('Neutral patch '+str(i),h,.14,.34) for i,h in enumerate(('B8C6D5','AEBDCC','A5B7C8','C3CFDE'))]
blue_tiles=[material('Signal patch '+str(i),h,.14,.32) for i,h in enumerate(('2D78B9','488ED1','3D84CA','589BD5'))]
layers=[]
H=3.69;D=3.18;thick=.272
for i in range(N_LAYERS):
    cold=i<FROZEN
    block=root('%02d • %s'%(i+1,('Frozen','Learnable')[not cold]))
    layers.append(block)
    body=frozen if cold else main
    edge=frozen_rim if cold else main_rim
    face=frozen_face if cold else main_face
    tiles=grey_tiles if cold else blue_tiles
    cube('Plate %02d'%(i+1),(0,0,0),(thick,D,H),body,.059,block,5)
    cube('Chamfered rim',(thick/2+.007,0,0),(.035,D-.080,H-.080),edge,.015,block)
    cube('Inset plane',(thick/2+.030,0,0),(.025,D-.146,H-.146),face,.012,block)
    rows,cols=8,7
    margin=.135
    pitch=(D-2*margin)/cols
    step=(H-2*margin)/rows
    for row in range(rows):
        for col in range(cols):
            x=thick/2+.050;y=-D/2+margin+(col+.5)*pitch;z=H/2-margin-(row+.5)*step
            m=tiles[(row*5+col*3+(row//2)*col+i*2)%4]
            cube('Patch %d.%d'%(row+1,col+1),(x,y,z),(.035,pitch-.021,step-.021),m,.009,block,2)
    # Numbered spines stay visible from the track camera.
    fontobj('%02d'%(i+1),block,(0,-D/2-.005,H/2-.278),.202,slate if cold else white)
    cube('Index stripe',(0,-D/2-.004,H/2-.496),(.148,.009,.022),slate if cold else accent,.002,block)
    for j in range(3):
        cube('Etched mark',(0,-D/2-.003,-H/2+.165+j*.051),(.124,.007,.017),frozen_rim if cold else main_rim,.003,block)
    cube('Upper edge light',(.032,0,H/2+.003),(.041,D-.22,.008),edge,.003,block)
floor=cube('Shadow plane',(0,0,-.155),(200,200,.3),material('White floor','FCFBF5',0,.73))
floor.visible_camera=False
light('Key: large warm window',(-4,-6,10),980,7,(1,.931,.868))
light('Front diffuse fill',(7,-8,5.4),820,6,(.78,.889,1))
light('Thin edge light',(1,5,6.7),1240,7,(.82,.92,1),size_y=1.6)
light('Panel reflections',(11,3,4.1),620,5,(1,.986,.949),size_y=4)
cam=link(bpy.data.objects.new('Orthographic track',bpy.data.cameras.new('Hero lens')))
sc.camera=cam;cam.data.type='ORTHO';cam.data.lens=58;cam.data.clip_end=300
def ease(x):
    x=max(0,min(1,x));return x*x*(3-2*x)
def clamp(a,x,y):return max(x,min(y,a))
def smooth(t,a,b):return ease((t-a)/(b-a))
def location(i,t):
    first=t<4
    if first:
        expansion=smooth(t,.14,2.64)
        gap=.475+.090*expansion
        split=.22+.42*expansion
        x=(i-center)*gap+(-.5 if i<FROZEN else .5)*(split if 0<FROZEN<N_LAYERS else 0.)
        a=1-smooth(t,.05+.07*i,1.20+.07*i)
        z=H/2+.05+.52*a
        y=.34*a*(i-center)/center
        ang=-.085*a
    else:
        s=t-4
        shift=smooth(s,.20,2.44)
        gap=.524+.043*shift
        split=.24+1.10*shift
        x=(i-center)*gap+(-.5 if i<FROZEN else .5)*(split if 0<FROZEN<N_LAYERS else 0.)
        z=H/2+.048+(.38 if i>=FROZEN else .0)*smooth(s,.54,1.78)*(1-.84*smooth(s,3.23,4.65))
        y=(.15 if i>=FROZEN else -.12)*shift
        ang=-.04*math.sin(pi*shift)
    return (x,y,z),ang
def motion(t):
    if t<4:
        u=smooth(t,0,4)
        az=41-19*u
        el=25-8*u
        scale=10.48-.60*u
    else:
        v=t-4;u=smooth(v,0,4.97)
        az=14.4+8.4*u
        el=20.5-7.2*u
        scale=9.08+1.54*smooth(v,.05,2.49)
    az,el=map(radians,(az,el))
    target=Vector((0,.0,2.01))
    cam.location=target+Vector((cos(el)*sin(az),-cos(el)*cos(az),sin(el)))*27
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=scale*(.91+.09*N_LAYERS/12)
    for i,layer in enumerate(layers):
        loc,ang=location(i,t);layer.location=loc;layer.rotation_euler.z=ang
def keyframes():
    meta=[]
    for f in range(1,136):
        t=(f-1)/15;motion(t)
        cam.keyframe_insert('location',frame=f);cam.keyframe_insert('rotation_euler',frame=f)
        cam.data.keyframe_insert('ortho_scale',frame=f)
        for obj in layers:
            obj.keyframe_insert('location',frame=f);obj.keyframe_insert('rotation_euler',frame=f)
        # Camera-space registration for labels; compute analytically, matching the ortho projection.
        inv=cam.rotation_euler.to_matrix().transposed()
        def project(v):
            p=inv@(v-cam.location)
            return [round(600+1200*p[0]/cam.data.ortho_scale,3),round(450-1200*p[1]/cam.data.ortho_scale,3)]
        pts=[]
        for i,layer in enumerate(layers):
            rot=layer.rotation_euler.to_matrix()
            pts.append({'top':project(layer.location+rot@Vector((0,-D/2,H/2))),
                        'foot':project(layer.location+rot@Vector((0,-D/2,-H/2))),
                        'back':project(layer.location+rot@Vector((0,D/2,H/2))),
                        'anchor':project(layer.location+rot@Vector((0,-D/2,0)))})
        meta.append(pts)
    (HERE/'encoder-anchors.json').write_text(json.dumps(meta),encoding='utf8')
    sc.frame_set(1)
keyframes()

sc.render.filepath='//frames/encoder_'
