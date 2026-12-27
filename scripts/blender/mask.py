"""Construct the 6×6 density animation using validated values in CONFIG."""
import bpy,math
from mathutils import Vector
density,mask,product=CONFIG['grids']
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.08
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 3
scene.render.resolution_x = 1000
scene.render.resolution_y = 830
scene.render.resolution_percentage = 100
scene.render.pixel_aspect_x = 1
scene.render.pixel_aspect_y = 1
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.color_depth = "8"
scene.render.film_transparent = True
scene.render.filepath = "//frames/mask_"
scene.frame_start = 1
scene.frame_end = 75
scene.render.fps = 15
scene.render.fps_base = 1.0
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = 0
scene.view_settings.gamma = 1
world = bpy.data.worlds.new("Studio environment") if not bpy.data.worlds else bpy.data.worlds[0]
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.78, 0.86, 1.0, 1.0)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.25

def linear_channel(x):
    x /= 255
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4

def color(hexcode):
    return tuple(linear_channel(int(hexcode[i:i+2], 16)) for i in (0, 2, 4)) + (1.0,)

def material(name, hexcode, roughness, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = color(hexcode)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = color(hexcode)
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    return m

body = material("Porcelain | housing", "DDE3E5", 0.32, 0.08)
tile_mat = material("Mist white | ceramic tiles", "E7ECEF", 0.38, 0.03)
lower = material("Graphite | lower seam", "75848E", 0.32, 0.45)
blue = material("Density | cobalt blue resin", "276CB5", 0.28, 0.10)
blue_top = material("Density | satin top", "4086C6", 0.30, 0.10)
amber = material("Mask | amber anodized inlay", "CE7225", 0.28, 0.38)

def bevel(obj, width, segments=3):
    if width > 0:
        b = obj.modifiers.new("Machined radii", "BEVEL")
        b.width = width
        b.segments = segments
        b.limit_method = "ANGLE"
        b.harden_normals = True
    n = obj.modifiers.new("Face-weighted normals", "WEIGHTED_NORMAL")
    n.keep_sharp = True
    n.weight = 40

def box(name, center, dims, mat, radius):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    o = bpy.context.object
    o.name = name
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    bevel(o, radius)
    return o

# Substantial layered housing, with small corner radii and a recessed seam.
box("01 | lower housing", (0, 0, -0.335), (6.24, 6.24, 0.13), body, 0.095)
box("02 | recessed seam", (0, 0, -0.249), (6.20, 6.20, 0.048), lower, 0.055)
box("03 | upper housing", (0, 0, -0.137), (6.30, 6.30, 0.20), body, 0.105)

def ring_mesh():
    outer, inner, h = 0.426, 0.386, 0.023
    def square(r):
        return [(-r,-r), (r,-r), (r,r), (-r,r)]
    verts = [(x,y,z) for z in (0.0,h) for r in (outer,inner) for x,y in square(r)]
    faces = []
    for i in range(4):
        j = (i + 1) % 4
        faces += [(8+i,8+j,12+j,12+i), (i,4+i,4+j,j),
                  (i,j,8+j,8+i), (4+j,4+i,12+i,12+j)]
    mesh = bpy.data.meshes.new("Mask inlay | rounded square")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(amber)
    return mesh

ring_data = ring_mesh()

def make_column(name, x, y, z, height):
    w = 0.49 / 2
    verts = [(-w,-w,0),(w,-w,0),(w,w,0),(-w,w,0),
             (-w,-w,height),(w,-w,height),(w,w,height),(-w,w,height)]
    faces = [(3,2,1,0),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(blue)
    mesh.materials.append(blue_top)
    mesh.polygons[5].material_index = 1
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = (x,y,z)
    bevel(obj, min(0.034, height * 0.20), 4)
    return obj

def smooth_keys(obj, path, frames_values, index=None):
    for frame, value in frames_values:
        if index is None:
            setattr(obj, path, value)
            obj.keyframe_insert(data_path=path, frame=frame)
        else:
            getattr(obj, path)[index] = value
            obj.keyframe_insert(data_path=path, index=index, frame=frame)
    act = obj.animation_data.action
    if act:
        for curve in act.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = "BEZIER"
                point.handle_left_type = "AUTO_CLAMPED"
                point.handle_right_type = "AUTO_CLAMPED"

# Row zero is the far side of the board. Every height uses the same scale.
HEIGHT_SCALE = 2.05
BASE_Z = 0.047
for r in range(6):
    for c in range(6):
        x, y = c - 2.5, 2.5 - r
        tag = f"{r+1:02d}.{c+1:02d}"
        box("Tile " + tag, (x,y,0.003), (0.922,0.922,0.083), tile_mat, 0.045)
        h = float(density[r][c]) * HEIGHT_SCALE
        if h == 0:
            # A mask cell with zero input still gets its amber inlay.
            h = 0.00001
        col = make_column("Density " + tag, x,y,BASE_Z,h)
        col["density"] = density[r][c]
        col["mask"] = mask[r][c]
        col["masked_density"] = product[r][c]
        if density[r][c] == 0:
            col.hide_render = True
            col.hide_viewport = True
        if mask[r][c] == 0 and density[r][c] != 0:
            smooth_keys(col, "scale", [(1,1.0),(39,1.0),(58,0.0)], 2)
            col.hide_render = False
            col.keyframe_insert(data_path="hide_render", frame=1)
            col.hide_render = True
            col.keyframe_insert(data_path="hide_render", frame=58)
            for curve in col.animation_data.action.fcurves:
                if curve.data_path == "hide_render":
                    for p in curve.keyframe_points:
                        p.interpolation = "CONSTANT"
        elif mask[r][c] == 1:
            ring = bpy.data.objects.new("Mask inlay " + tag, ring_data)
            bpy.context.collection.objects.link(ring)
            ring.location = (x,y,-0.048)
            bevel(ring, 0.012, 3)
            smooth_keys(ring, "location", [(1,-0.048),(18,-0.048),(39,0.047)], 2)

# Shadow catcher provides a soft, transparent contact shadow on the paper.
bpy.ops.mesh.primitive_plane_add(size=80, location=(0,0,-0.403))
catcher = bpy.context.object
catcher.name = "Studio | transparent shadow catcher"
catcher.is_shadow_catcher = True

def area(name, pos, power, size, hue, aim=(0,0,0)):
    light = bpy.data.lights.new(name, "AREA")
    light.energy = power
    light.shape = "DISK"
    light.size = size
    light.color = hue
    obj = bpy.data.objects.new(name, light)
    bpy.context.collection.objects.link(obj)
    obj.location = pos
    obj.rotation_euler = (Vector(aim) - obj.location).to_track_quat("-Z","Y").to_euler()
    return obj

area("Key | large softbox", (-4,-5,10), 1850, 7, (1.0,0.94,0.87))
area("Fill | cool softbox", (6,-2,7), 900, 6, (0.78,0.88,1.0))
area("Rim | overhead", (0,6,9), 1500, 5, (1.0,0.95,0.88))
area("Front | bounce", (-1,-8,4), 260, 5, (0.86,0.93,1.0))

cam_data = bpy.data.cameras.new("Orthographic studio lens")
cam = bpy.data.objects.new("Camera | gentle orbit", cam_data)
bpy.context.collection.objects.link(cam)
scene.camera = cam
cam_data.type = "ORTHO"
cam_data.clip_end = 150
cam_data.lens = 45

def direction(yaw, elevation):
    y, e = math.radians(yaw), math.radians(elevation)
    return Vector((math.cos(e)*math.cos(y), math.cos(e)*math.sin(y), math.sin(e)))

# Center the projected physical bounds, using all full-height columns.
d = direction(-53, 50)
rot = (-d).to_track_quat("-Z", "Y")
right, up = rot @ Vector((1,0,0)), rot @ Vector((0,1,0))
points = [(x,y,z) for x in (-3.15,3.15) for y in (-3.15,3.15) for z in (-0.4,-0.037)]
for r in range(6):
    for c in range(6):
        x,y = c-2.5, 2.5-r
        h = density[r][c] * HEIGHT_SCALE + BASE_Z
        points.extend((x+dx,y+dy,z) for dx in (-0.245,0.245)
                      for dy in (-0.245,0.245) for z in (BASE_Z,h))
xs = [Vector(p).dot(right) for p in points]
ys = [Vector(p).dot(up) for p in points]
center = right * ((min(xs)+max(xs))/2) + up * ((min(ys)+max(ys))/2)
width, height = max(xs)-min(xs), max(ys)-min(ys)
cam_data.ortho_scale = max(width / 0.88, height * (1000/830) / 0.85)
for frame, yaw, elev in ((1,-54.5,49.5),(39,-53,50),(75,-51.5,50.5)):
    d = direction(yaw,elev)
    cam.location = center + d*22
    cam.rotation_euler = (-d).to_track_quat("-Z","Y").to_euler()
    cam.keyframe_insert(data_path="location", frame=frame)
    cam.keyframe_insert(data_path="rotation_euler", frame=frame)
for curve in cam.animation_data.action.fcurves:
    for point in curve.keyframe_points:
        point.interpolation = "BEZIER"
        point.handle_left_type = "AUTO_CLAMPED"
        point.handle_right_type = "AUTO_CLAMPED"

scene.frame_set(1)
