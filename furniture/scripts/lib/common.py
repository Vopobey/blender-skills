"""Shared helpers for the office-furniture GLB pipeline.

Conventions (Blender side, Z-up):
  * 1 unit = 1 m, origin = centre of the footprint on the floor (z = 0)
  * width -> X, depth -> Y, height -> Z, FRONT faces -Y
    (glTF export with +Y up maps Blender -Y to glTF +Z, i.e. front = +Z)
  * static parts are joined into one mesh  "<id>_body"
  * doors / drawers are separate objects  "door_*" / "drawer_*",
    origin on the hinge axis (doors) or at the back-centre (drawers)
  * materials are split for recolouring:
      mat_body (корпус), mat_front (фасад), mat_top (столешница),
      mat_metal, mat_plastic, mat_glass, mat_upholstery ...
"""
import math
import os

import bpy  # must precede bmesh when running as a pip module
import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
TEX = os.path.join(ROOT, "textures")
OUT = os.path.join(ROOT, "out")
RENDERS = os.path.join(ROOT, "renders")

import sys
sys.path.insert(0, HERE)
from textures import TILE  # noqa: E402

# --------------------------------------------------------------------------- scene
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system = "METRIC"
    s.unit_settings.scale_length = 1.0
    return s


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


# --------------------------------------------------------------------------- materials
_MATS = {}


def _img(name, noncolor=False):
    path = os.path.join(TEX, name)
    img = bpy.data.images.get(name) or bpy.data.images.load(path)
    if noncolor:
        img.colorspace_settings.name = "Non-Color"
    return img


def _principled(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    return m, nt, bsdf


def _tex_node(nt, img, x, y):
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = img
    n.location = (x, y)
    return n


def _normal(nt, bsdf, file, strength):
    t = _tex_node(nt, _img(file, True), -700, -300)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.location = (-350, -300)
    nm.inputs["Strength"].default_value = strength
    nt.links.new(t.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])


def mat(name, kind, **kw):
    """kind: wood | board | metal | plastic | glass | leather | fabric | rubber.

    Each material carries a 'tile' custom property (metres per UV unit) that the
    UV projector reads, so textures land at real-world scale.
    """
    if name in _MATS:
        return _MATS[name]
    m, nt, bsdf = _principled(name)
    tile = (1.0, 1.0)
    if kind == "wood":
        species = kw.get("species", "walnut")
        t = _tex_node(nt, _img(f"wood_{species}_albedo.jpg"), -700, 200)
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
        _normal(nt, bsdf, "wood_normal.jpg", kw.get("normal", 0.35))
        bsdf.inputs["Roughness"].default_value = kw.get("rough", 0.48)
        tile = TILE["wood"]
    elif kind == "board":  # plain coloured ЛДСП / laminate
        bsdf.inputs["Base Color"].default_value = (*kw["color"], 1)
        _normal(nt, bsdf, "board_normal.jpg", 0.25)
        bsdf.inputs["Roughness"].default_value = kw.get("rough", 0.55)
        tile = TILE["board"]
    elif kind == "metal":
        bsdf.inputs["Base Color"].default_value = (*kw.get("color", (0.8, 0.8, 0.8)), 1)
        bsdf.inputs["Metallic"].default_value = 1.0
        bsdf.inputs["Roughness"].default_value = kw.get("rough", 0.25)
    elif kind == "powder":  # powder-coated steel (matte black frames)
        bsdf.inputs["Base Color"].default_value = (*kw.get("color", (0.02, 0.02, 0.022)), 1)
        bsdf.inputs["Metallic"].default_value = 0.6
        bsdf.inputs["Roughness"].default_value = kw.get("rough", 0.55)
        _normal(nt, bsdf, "plastic_normal.jpg", 0.15)
        tile = TILE["plastic"]
    elif kind == "plastic":
        bsdf.inputs["Base Color"].default_value = (*kw.get("color", (0.018, 0.018, 0.02)), 1)
        bsdf.inputs["Roughness"].default_value = kw.get("rough", 0.5)
        _normal(nt, bsdf, "plastic_normal.jpg", 0.3)
        tile = TILE["plastic"]
    elif kind == "rubber":
        bsdf.inputs["Base Color"].default_value = (*kw.get("color", (0.015, 0.015, 0.015)), 1)
        bsdf.inputs["Roughness"].default_value = 0.8
    elif kind == "glass":
        bsdf.inputs["Base Color"].default_value = (*kw.get("color", (0.55, 0.42, 0.32)), 1)
        bsdf.inputs["Roughness"].default_value = 0.03
        bsdf.inputs["Transmission Weight"].default_value = 1.0
        bsdf.inputs["IOR"].default_value = 1.5
    elif kind == "leather":
        color = kw.get("color", "brown")
        t = _tex_node(nt, _img(f"leather_{color}_albedo.jpg"), -700, 200)
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
        _normal(nt, bsdf, "leather_normal.jpg", kw.get("normal", 0.3))
        bsdf.inputs["Roughness"].default_value = kw.get("rough", 0.38)
        tile = TILE["leather"]
    elif kind == "fabric":
        bsdf.inputs["Base Color"].default_value = (*kw["color"], 1)
        _normal(nt, bsdf, "fabric_normal.jpg", 0.8)
        bsdf.inputs["Roughness"].default_value = 0.9
        bsdf.inputs["Sheen Weight"].default_value = 0.4
        tile = TILE["fabric"]
    else:
        raise ValueError(kind)
    m["tile"] = list(tile)
    _MATS[name] = m
    return m


def walnut_set():
    """Standard 'орех + графит' set used by exec/combo/etc."""
    return dict(
        body=mat("mat_body", "wood", species="walnut"),
        top=mat("mat_top", "wood", species="walnut"),
        front=mat("mat_front", "board", color=(0.045, 0.047, 0.05)),
        metal=mat("mat_metal", "metal", color=(0.78, 0.78, 0.8), rough=0.28),
        plastic=mat("mat_plastic", "plastic"),
        glass=mat("mat_glass", "glass"),
    )


# --------------------------------------------------------------------------- mesh building
def mesh_obj(name, verts, faces, material=None, smooth=False, tag="body"):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate()
    o = bpy.data.objects.new(name, me)
    link(o)
    if material:
        o.data.materials.append(material)
    o["tag"] = tag
    o["grain"] = "auto"
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return o


def _bm_to_obj(bm, name, material, tag, smooth_angle=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    link(o)
    if material:
        o.data.materials.append(material)
    o["tag"] = tag
    o["grain"] = "auto"
    if smooth_angle is not None:
        smooth_by_angle(o, smooth_angle)
    return o


def smooth_by_angle(o, deg=35):
    me = o.data
    for p in me.polygons:
        p.use_smooth = True
    bm = bmesh.new()
    bm.from_mesh(me)
    lim = math.radians(deg)
    sharp = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    vals = [False] * len(me.edges)
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0) > lim:
            vals[e.index] = True
        elif len(e.link_faces) != 2:
            vals[e.index] = True
    bm.free()
    sharp.data.foreach_set("value", vals)


def box(name, size, center, material, bevel=0.002, segments=2, tag="body", grain="auto"):
    """Board / panel with real rounded edges (bevel radius in metres)."""
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz)) + Vector(center)
    if bevel > 0:
        bev = min(bevel, min(size) * 0.45)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bev, segments=segments,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    o = _bm_to_obj(bm, name, material, tag, smooth_angle=40)
    o["grain"] = grain
    return o


def cylinder(name, r, h, center, material, axis="Z", segs=24, bevel=0.0, tag="body", r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=r, radius2=r if r2 is None else r2, depth=h)
    if bevel > 0:
        caps = [e for e in bm.edges if len(e.link_faces) == 2 and
                abs(e.link_faces[0].normal.dot(e.link_faces[1].normal)) < 0.5]
        bmesh.ops.bevel(bm, geom=caps, offset=bevel, segments=2, profile=0.5,
                        affect="EDGES", clamp_overlap=True)
    rot = {"Z": Matrix(), "X": Matrix.Rotation(math.pi / 2, 4, "Y"),
           "Y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rot, verts=bm.verts)
    return _bm_to_obj(bm, name, material, tag, smooth_angle=50)


def grid_box(xs, ys, zs):
    """Surface of a box with arbitrary loop positions per axis.
    Returns (verts, faces). Good subdivision cage for soft upholstery."""
    nx, ny, nz = len(xs), len(ys), len(zs)
    idx = {}
    verts = []

    def vid(i, j, k):
        key = (i, j, k)
        if key not in idx:
            idx[key] = len(verts)
            verts.append(Vector((xs[i], ys[j], zs[k])))
        return idx[key]

    faces = []
    for i in range(nx - 1):
        for j in range(ny - 1):
            faces.append([vid(i, j, 0), vid(i, j + 1, 0), vid(i + 1, j + 1, 0), vid(i + 1, j, 0)])
            k = nz - 1
            faces.append([vid(i, j, k), vid(i + 1, j, k), vid(i + 1, j + 1, k), vid(i, j + 1, k)])
    for i in range(nx - 1):
        for k in range(nz - 1):
            faces.append([vid(i, 0, k), vid(i + 1, 0, k), vid(i + 1, 0, k + 1), vid(i, 0, k + 1)])
            j = ny - 1
            faces.append([vid(i, j, k), vid(i, j, k + 1), vid(i + 1, j, k + 1), vid(i + 1, j, k)])
    for j in range(ny - 1):
        for k in range(nz - 1):
            faces.append([vid(0, j, k), vid(0, j, k + 1), vid(0, j + 1, k + 1), vid(0, j + 1, k)])
            i = nx - 1
            faces.append([vid(i, j, k), vid(i, j + 1, k), vid(i, j + 1, k + 1), vid(i, j, k + 1)])
    return verts, faces


def soft_lin(n, edge):
    """Loop positions on [-1,1] with holding loops at +-(1-edge)."""
    inner = [(-1 + edge) + (2 - 2 * edge) * t / (n - 1) for t in range(n)] if n > 1 else [0.0]
    return [-1.0] + inner + [1.0]


def soft_cushion(name, size, center, material, deform=None, edge=(0.25, 0.25, 0.3),
                 n=(5, 5, 2), levels=2, tag="body"):
    """Rounded upholstery block: grid cage -> optional deform(v_local_norm) -> subsurf.
    deform receives the normalised coord (-1..1 each axis) and returns an offset in
    metres (Vector) – used for puff, recline, lumbar bulge etc."""
    xs, ys, zs = (soft_lin(n[i], edge[i]) for i in range(3))
    verts, faces = grid_box(xs, ys, zs)
    half = Vector(size) * 0.5
    out = []
    for v in verts:
        p = Vector((v.x * half.x, v.y * half.y, v.z * half.z))
        if deform:
            p += deform(v)
        out.append(p + Vector(center))
    o = mesh_obj(name, out, faces, material, smooth=True, tag=tag)
    m = o.modifiers.new("subd", "SUBSURF")
    m.levels = m.render_levels = levels
    apply_mods(o)
    return o


def sweep(name, path, profile, material, closed=False, tag="body", cap=True):
    """Sweep a 2-D profile (list of (u,v) in metres) along a 3-D polyline.
    The profile frame uses a parallel-transport style frame."""
    verts, faces = [], []
    n = len(path)
    m = len(profile)
    up = Vector((0, 0, 1))
    prev_side = None
    for i, p in enumerate(path):
        p = Vector(p)
        if closed:
            t = (Vector(path[(i + 1) % n]) - Vector(path[i - 1])).normalized()
        else:
            t = (Vector(path[min(i + 1, n - 1)]) - Vector(path[max(i - 1, 0)])).normalized()
        if prev_side is None:
            ref = up if abs(t.dot(up)) < 0.9 else Vector((1, 0, 0))
            side = t.cross(ref).normalized()
        else:
            side = (prev_side - t * prev_side.dot(t)).normalized()
        prev_side = side
        nrm = side.cross(t).normalized()
        for (u, v) in profile:
            verts.append(p + side * u + nrm * v)
    rings = n if closed else n - 1
    for i in range(rings):
        a, b = i * m, ((i + 1) % n) * m
        for j in range(m):
            faces.append([a + j, a + (j + 1) % m, b + (j + 1) % m, b + j])
    if cap and not closed:
        faces.append(list(range(m))[::-1])
        faces.append([(n - 1) * m + j for j in range(m)])
    o = mesh_obj(name, verts, faces, material, smooth=True, tag=tag)
    return o


def rounded_rect_profile(w, h, r, seg=3):
    """Closed 2-D profile (counter-clockwise) of a rounded rectangle."""
    r = min(r, w / 2 - 1e-5, h / 2 - 1e-5)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90),
                       (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for s in range(seg + 1):
            a = math.radians(a0 + 90 * s / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def circle_profile(r, seg=12):
    return [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]


def apply_mods(o):
    dg = bpy.context.evaluated_depsgraph_get()
    oe = o.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(oe)
    old = o.data
    o.modifiers.clear()
    o.data = me
    bpy.data.meshes.remove(old)


def set_origin(o, point):
    """Move object origin to world 'point' without moving the geometry."""
    point = Vector(point)
    o.data.transform(Matrix.Translation(-(point - o.location)))
    o.location = point


def transform(o, mat4):
    o.data.transform(mat4)


def dup(o, name, mat4=Matrix()):
    n = o.copy()
    n.data = o.data.copy()
    n.name = name
    link(n)
    n.data.transform(mat4)
    return n


# --------------------------------------------------------------------------- UV
def uv_box(o):
    """World-scale box projection. Grain (texture U) follows the longest
    in-plane dimension of the object unless o['grain'] is 'x'|'y'|'z'."""
    me = o.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.active.data
    dims = [max(v.co[i] for v in me.vertices) - min(v.co[i] for v in me.vertices) for i in range(3)] \
        if me.vertices else [1, 1, 1]
    g = o.get("grain", "auto")
    grain_axis = {"x": 0, "y": 1, "z": 2}.get(g, dims.index(max(dims)))
    # per-object random offset so neighbouring panels don't repeat the same figure
    import random
    rnd = random.Random(hash(o.name) & 0xFFFF)
    off = (rnd.random() * 7.0, rnd.random() * 7.0)
    mw = o.matrix_world
    for p in me.polygons:
        mt = o.material_slots[p.material_index].material if o.material_slots else None
        tu, tv = (mt.get("tile", [1, 1]) if mt else [1, 1])
        n = p.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        plane = [i for i in range(3) if i != ax]
        if grain_axis in plane:
            ua, va = grain_axis, [i for i in plane if i != grain_axis][0]
        else:  # end grain face: use the longer of the two
            ua, va = plane
        for li in p.loop_indices:
            co = mw @ me.vertices[me.loops[li].vertex_index].co
            uv[li].uv = (co[ua] / tu + off[0], co[va] / tv + off[1])


def uv_all():
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and not o.get("uv_done"):
            uv_box(o)


# --------------------------------------------------------------------------- assembly / export
def finalize(model_id):
    """UV everything, join static parts into <id>_body, keep door_/drawer_ objects,
    parent all under an empty named <id>."""
    uv_all()
    scene_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    body = [o for o in scene_objs if o.get("tag", "body") == "body"]
    movers = [o for o in scene_objs if o.get("tag", "body") != "body"]

    def join(objs, name):
        if not objs:
            return None
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1:
            bpy.ops.object.join()
        j = bpy.context.view_layer.objects.active
        j.name = name
        j.data.name = name
        return j

    b = join(body, f"{model_id}_body")
    # group movable parts by tag (a door may be built from several pieces)
    groups = {}
    for o in movers:
        groups.setdefault(o["tag"], []).append(o)
    parts = []
    for tag, objs in groups.items():
        piv = [o["pivot"] for o in objs if "pivot" in o]
        pivot = Vector(piv[0]) if piv else Vector(objs[0].location)
        for o in objs:  # bake transforms then re-pivot after join
            o.data.transform(o.matrix_world)
            o.matrix_world = Matrix()
        j = join(objs, tag)
        set_origin(j, pivot)
        parts.append(j)
    root = bpy.data.objects.new(model_id, None)
    link(root)
    for o in [b] + parts:
        if o:
            o.parent = root
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            o.data.update()
    return root


def tri_count():
    t = 0
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            for p in o.data.polygons:
                t += len(p.vertices) - 2
    return t


def bbox_world():
    mn = Vector((1e9,) * 3)
    mx = Vector((-1e9,) * 3)
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and not o.get("helper"):
            for v in o.data.vertices:
                c = o.matrix_world @ v.co
                mn = Vector(map(min, mn, c))
                mx = Vector(map(max, mx, c))
    return mn, mx


def export_glb(model_id, jpeg_quality=85):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f"{model_id}.glb")
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="JPEG",
        export_image_quality=jpeg_quality,
        export_cameras=False,
        export_lights=False,
        export_extras=True,
    )
    return path


# --------------------------------------------------------------------------- render
def setup_studio(floor=True):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = 96
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 8
    s.cycles.transmission_bounces = 8
    s.render.film_transparent = True
    try:
        s.view_settings.view_transform = "Khronos PBR Neutral"
    except TypeError:
        s.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.new("studio")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    # simple gradient sky: brighter from above
    tc = w.node_tree.nodes.new("ShaderNodeTexCoord")
    sep = w.node_tree.nodes.new("ShaderNodeSeparateXYZ")
    ramp = w.node_tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.35, 0.35, 0.36, 1)
    ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1)
    w.node_tree.links.new(tc.outputs["Generated"], sep.inputs[0])
    w.node_tree.links.new(sep.outputs["Z"], ramp.inputs[0])
    w.node_tree.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.55
    s.world = w

    def area(name, loc, size, energy, color=(1, 1, 1)):
        d = bpy.data.lights.new(name, "AREA")
        d.energy = energy
        d.size = size
        d.color = color
        o = bpy.data.objects.new(name, d)
        o.location = loc
        o["helper"] = True
        link(o)
        direction = -Vector(loc)
        o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return o

    area("key", (-2.6, -3.2, 3.6), 2.5, 420, (1.0, 0.97, 0.93))
    area("fill", (3.4, -2.0, 1.8), 3.0, 140, (0.93, 0.96, 1.0))
    area("rim", (1.0, 3.5, 3.0), 2.0, 260)
    area("top", (0, 0, 4.0), 3.0, 120)
    if floor:
        bpy.ops.mesh.primitive_plane_add(size=30)
        f = bpy.context.active_object
        f.name = "shadow_catcher"
        f.is_shadow_catcher = True
        f["helper"] = True


def render_views(model_id, views=None, res=1100, samples=None, suffix=""):
    """Render a set of views (azimuth deg from front, elevation deg) to renders/."""
    from PIL import Image  # available in Blender's python via our venv / bundled
    s = bpy.context.scene
    if samples:
        s.cycles.samples = samples
    s.render.resolution_x = res
    s.render.resolution_y = res
    views = views or [("34", -35, 18), ("front", 0, 6), ("back34", 145, 22)]
    mn, mx = bbox_world()
    ctr = (mn + mx) / 2
    coords = []
    for x in (mn.x, mx.x):
        for y in (mn.y, mx.y):
            for z in (mn.z, mx.z):
                coords.extend((x, y, z))
    camd = bpy.data.cameras.new("cam")
    camd.lens = 70
    camd.sensor_width = 36
    cam = bpy.data.objects.new("cam", camd)
    cam["helper"] = True
    link(cam)
    s.camera = cam
    os.makedirs(RENDERS, exist_ok=True)
    out = []
    for tag, az, el in views:
        a, e = math.radians(az), math.radians(el)
        # front is -Y: azimuth 0 looks from -Y, positive = from the model's right (-X)?
        d = Vector((math.sin(a), -math.cos(a), 0)) * math.cos(e) + Vector((0, 0, math.sin(e)))
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        loc, _ = cam.camera_fit_coords(dg, coords)
        # pull back 12 % for margin
        cam.location = ctr + (Vector(loc) - ctr) * 1.12
        bpy.context.view_layer.update()
        p = os.path.join(RENDERS, f"{model_id}_{tag}{suffix}.png")
        s.render.filepath = p
        bpy.ops.render.render(write_still=True)
        im = Image.open(p).convert("RGBA")
        bgc = Image.new("RGBA", im.size, (244, 244, 242, 255))
        Image.alpha_composite(bgc, im).convert("RGB").save(p)
        out.append(p)
    return out


def report(model_id, root=None):
    mn, mx = bbox_world()
    size = mx - mn
    info = {
        "id": model_id,
        "tris": tri_count(),
        "size_m": [round(size.x, 3), round(size.y, 3), round(size.z, 3)],
        "min_z": round(mn.z, 4),
        "center_xy": [round((mn.x + mx.x) / 2, 3), round((mn.y + mx.y) / 2, 3)],
        "objects": sorted(o.name for o in bpy.context.scene.objects if o.type == "MESH"),
        "materials": sorted(m.name for m in bpy.data.materials if m.users),
    }
    print("REPORT", info)
    return info
