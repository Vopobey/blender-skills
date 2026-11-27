"""Общая библиотека пайплайна мебели -> лёгкие .glb для планировщика (v4).

КООРДИНАТЫ. Все функции моделей принимают координаты ПЛАНИРОВЩИКА (как в glTF):
    x — ширина (центр 0), y — вверх (пол = 0), z — глубина (центр 0, ПЕРЕД = +z).
Внутри Blender (Z-up) это (x, -z, y); экспорт с +Y up возвращает ровно эти оси.

РАСТЯГИВАНИЕ. Каждая деталь хранит в glTF extras привязки «anchor» = [off, k]:
    координата = off + k * размер_по_оси      (размер: W для x, H для y, D для z)
  ширина/глубина: k=-0.5 левый/задний край, 0 центр, +0.5 правый/передний край;
  высота: k=0 пол, k=1 верх.
  * растягиваемая деталь:  extras.fit = {"x":[A0,A1], "y":[A0,A1], "z":[A0,A1]}
      (границы её габарита). Вершины ближе margin к краю сохраняют отступ от
      края (фаски не растягиваются), середина растягивается линейно.
  * фиксированная деталь (имя fix_*): extras.pos = {"x":A, "y":A, "z":A} — точка
      привязки её начала координат; размер не меняется.
  * детали секции (frame = "slot"): x считается относительно ячейки секции
      (центр ячейки + k * ширина ячейки); variant = "d1"/"d2" — набор для 1/2 дверей.
  * repeat = {"axis":"y","from":A,"to":A,"pitch":м} — деталь повторяется (полки).
Геометрия строится ИЗ ТЕХ ЖЕ привязок при размере по умолчанию, поэтому модель
и json всегда согласованы.

МАТЕРИАЛЫ-СЛОТЫ: mat_body, mat_front, mat_top, mat_edge, mat_metal, mat_fabric,
mat_glass. Прочие (plastic_black, rubber) — не перекрашиваются.
В .glb текстуры НЕ вшиваются (export_image_format="NONE"); в Blender материалы
получают превью-текстуры из textures/ только для рендера.
UV: 1 unit = 1 м; V = вдоль волокон (вертикальные грани — V вверх; столешница —
V вдоль длинной стороны; прочие горизонтальные грани — V вдоль ширины x).
"""
import json
import math
import os
import random
import subprocess
import sys

import bpy  # noqa: E402  (bpy должен импортироваться раньше bmesh)
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
TEX = os.path.join(ROOT, "textures")
MODELS = os.path.join(ROOT, "models")
RENDERS = os.path.join(ROOT, "renders")
GLTF_TRANSFORM = os.environ.get("GLTF_TRANSFORM", "gltf-transform")

# размер изделия по умолчанию (planner W, H, D) — задаётся моделью в begin()
SIZE = {"x": 1.0, "y": 1.0, "z": 1.0}
# planner (x, y_up, z_front) -> blender (x, -z, y)
P2B = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def V(x, y, z):
    return Vector((x, -z, y))


# --------------------------------------------------------------------------- привязки
def A(ref, off=0.0, axis="x"):
    """Привязка: ref = 'min'|'max'|'c' или число-доля k. Возвращает [off, k]."""
    if isinstance(ref, (int, float)):
        k = float(ref)
    elif axis == "y":
        k = {"min": 0.0, "max": 1.0, "c": 0.5}[ref]
    else:
        k = {"min": -0.5, "max": 0.5, "c": 0.0}[ref]
    return [round(off, 5), k]


def ev(anchor, axis, size=None):
    off, k = anchor
    return off + k * (size if size is not None else SIZE[axis])


# ячейка секции по умолчанию (центр, ширина) — задаёт модель с секциями
SLOT = {"c": 0.0, "w": None}


def evp(anchor, axis, props):
    """Как ev, но для деталей секции (frame=slot) x считается от ячейки."""
    if axis == "x" and (props or {}).get("frame") == "slot":
        return SLOT["c"] + ev(anchor, "x", SLOT["w"])
    return ev(anchor, axis)


def ax(axis, r0, o0, r1, o1):
    """Пара привязок [A0, A1] для fit по оси."""
    return [A(r0, o0, axis), A(r1, o1, axis)]


def knots(axis, pts, edge=0.012):
    """Узлы кусочно-линейного растягивания по оси: pts = [(ref, off), ...] по
    возрастанию. Узлы на краях детали автоматически дополняются узлами «край ± edge»
    (фаски не тянутся). Возвращает [[исходная_координата, [off, k]], ...]."""
    out = []
    for i, (ref, off) in enumerate(pts):
        a = A(ref, off, axis)
        out.append([round(ev(a, axis), 5), a])
        if edge and i == 0:
            b = [a[0] + edge, a[1]]
            out.append([round(ev(b, axis), 5), b])
        if edge and i == len(pts) - 2:
            nxt = A(*pts[-1], axis)
            b = [nxt[0] - edge, nxt[1]]
            out.append([round(ev(b, axis), 5), b])
    return sorted(out, key=lambda k: k[0])


def fixed_span(axis, ref, off, length):
    """Деталь фиксированной длины, привязанная одним краем (длина не меняется)."""
    a = A(ref, off, axis)
    return [a, [a[0] + length, a[1]]]


# --------------------------------------------------------------------------- сцена
def reset(W, H, D):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system = "METRIC"
    SIZE.update(x=W, y=H, z=D)
    SLOT.update(c=0.0, w=None)
    _MATS.clear()
    return s


def link(o):
    bpy.context.scene.collection.objects.link(o)
    return o


# --------------------------------------------------------------------------- материалы
_MATS = {}
CATALOG = None


def catalog():
    global CATALOG
    if CATALOG is None:
        CATALOG = {t["id"]: t for t in json.load(open(os.path.join(TEX, "catalog.json"), encoding="utf-8"))["textures"]}
    return CATALOG


def _hex(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, 1.0)


def _img(name, noncolor=False):
    img = bpy.data.images.get(name) or bpy.data.images.load(os.path.join(TEX, name))
    if noncolor:
        img.colorspace_settings.name = "Non-Color"
    return img


def _tex(nt, img, scale, x, y):
    """Image texture with UV mapping scaled by 1000/tileMm (UV in metres)."""
    uvn = nt.nodes.new("ShaderNodeUVMap")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, 1)
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img
    t.location = (x, y)
    nt.links.new(uvn.outputs["UV"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
    return t


def mat(name, color="#808080", tex=None, normal=None, rough=0.55, metal=0.0, alpha=1.0, nstrength=0.5, emit=None):
    """Материал. tex/normal — id из catalog.json (только для превью-рендера)."""
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = _hex(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    cat = catalog()
    if tex:
        e = cat[tex]
        t = _tex(nt, _img(e["base"]), 1000.0 / e["tileMm"], -600, 200)
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    if normal:
        e = cat[normal]
        t = _tex(nt, _img(e["normal"], True), 1000.0 / e["tileMm"], -600, -250)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nstrength
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if emit:
        b.inputs["Emission Color"].default_value = _hex(emit)
        b.inputs["Emission Strength"].default_value = 3.0
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    m["slot"] = name[4:] if name.startswith("mat_") else ""
    _MATS[name] = m
    return m


def ldsp_set(body="oreh_dallas", top="oreh_dallas", front="antracit", metal="#c8c8cc", metal_finish="chrome"):
    """Стандартный набор слотов корпусной мебели (превью = тексты по умолчанию)."""
    cat = catalog()
    return dict(
        body=mat("mat_body", cat[body]["edgeHex"], tex=body, rough=0.5),
        top=mat("mat_top", cat[top]["edgeHex"], tex=top, rough=0.45),
        front=mat("mat_front", cat[front]["edgeHex"], tex=front, rough=0.5),
        edge=mat("mat_edge", cat[body]["edgeHex"], rough=0.45),  # кромка корпуса = средний цвет (оценка)
        metal=(mat("mat_metal", metal, rough=0.3, metal=1.0) if metal_finish == "chrome"
               else mat("mat_metal", metal, rough=0.5, metal=0.4)),      # порошковая окраска
        glass=mat("mat_glass", "#3a2a1e", rough=0.05, alpha=0.45),
        plastic=mat("plastic_black", "#1b1b1c", rough=0.55),
    )


# --------------------------------------------------------------------------- геометрия
def _obj(name, bm_or_mesh, mats, props=None):
    if isinstance(bm_or_mesh, bmesh.types.BMesh):
        me = bpy.data.meshes.new(name)
        bm_or_mesh.to_mesh(me)
        bm_or_mesh.free()
    else:
        me = bm_or_mesh
    o = bpy.data.objects.new(name, me)
    link(o)
    for m in mats:
        if m.name not in [s.name for s in me.materials]:
            me.materials.append(m)
    for k, v in (props or {}).items():
        o[k] = json.dumps(v) if isinstance(v, (dict, list)) else v
    return o


def smooth_by_angle(o, deg=40):
    me = o.data
    for p in me.polygons:
        p.use_smooth = True
    bm = bmesh.new()
    bm.from_mesh(me)
    lim = math.radians(deg)
    vals = [False] * len(me.edges)
    for e in bm.edges:
        if len(e.link_faces) != 2 or e.calc_face_angle(0) > lim:
            vals[e.index] = True
    bm.free()
    a = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    a.data.foreach_set("value", vals)


def _panel_bm(size_b, center_b, bevel, segs):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size_b[0], v.co.y * size_b[1], v.co.z * size_b[2])) + center_b
    if bevel > 0:
        bev = min(bevel, min(size_b) * 0.45)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bev, segments=segs, profile=0.5,
                        affect="EDGES", clamp_overlap=True)
    return bm


def panel(name, fit, face_mat, edge_mat=None, bevel=0.002, segs=2, props=None):
    """Растягиваемая плита по привязкам fit={'x':[A0,A1],'y':..,'z':..}.
    Грани кромки (торцы плиты) получают edge_mat."""
    lo = {a: evp(fit[a][0], a, props) for a in "xyz"}
    hi = {a: evp(fit[a][1], a, props) for a in "xyz"}
    size_p = (hi["x"] - lo["x"], hi["y"] - lo["y"], hi["z"] - lo["z"])
    ctr = V((lo["x"] + hi["x"]) / 2, (lo["y"] + hi["y"]) / 2, (lo["z"] + hi["z"]) / 2)
    size_b = (size_p[0], size_p[2], size_p[1])
    bm = _panel_bm(size_b, ctr, bevel, segs)
    if face_mat.name == "mat_top":      # кромка столешницы — того же декора, что столешница
        edge_mat = None
    mats = [face_mat] + ([edge_mat] if edge_mat else [])
    thin = min(range(3), key=lambda i: size_b[i])
    if edge_mat:
        for f in bm.faces:
            dom = max(range(3), key=lambda i: abs(f.normal[i]))
            f.material_index = 0 if dom == thin else 1
    pr = {"fit": fit}
    pr.update(props or {})
    o = _obj(name, bm, mats, pr)
    smooth_by_angle(o)
    return o


def obj_bbox(o):
    """Габарит объекта в координатах планировщика."""
    cs = [o.matrix_world @ v.co for v in o.data.vertices]
    pts = [(c.x, c.z, -c.y) for c in cs]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def autofit(o, x=("min", "max"), y=("min", "max"), z=("min", "max"), props=None):
    """Записать fit по фактическому габариту: для каждой оси — к каким краям
    изделия (ref) привязаны нижняя и верхняя границы детали."""
    lo, hi = obj_bbox(o)
    fit = {}
    for i, (a, refs) in enumerate((("x", x), ("y", y), ("z", z))):
        r0, r1 = refs
        a0, a1 = A(r0, 0, a), A(r1, 0, a)
        fit[a] = [[round(lo[i] - ev(a0, a), 5), a0[1]], [round(hi[i] - ev(a1, a), 5), a1[1]]]
    o["fit"] = json.dumps(fit)
    return o


def bar(name, fit, material, bevel=0.002, margin=None, props=None):
    """Растягиваемый брусок/труба прямоугольного сечения (ножка, царга)."""
    pr = dict(props or {})
    if margin:
        pr["m"] = margin
    return panel(name, fit, material, None, bevel=bevel, props=pr)


def cyl_fit(name, r, fit, material, segs=24, bevel=0.0, r2=None, props=None):
    """Растягиваемый по высоте цилиндр (стойка); fit по x/z задаёт центр."""
    y0, y1 = ev(fit["y"][0], "y"), ev(fit["y"][1], "y")
    cx = (evp(fit["x"][0], "x", props) + evp(fit["x"][1], "x", props)) / 2
    cz = (ev(fit["z"][0], "z") + ev(fit["z"][1], "z")) / 2
    bm = bm_cyl(r, y1 - y0, (cx, (y0 + y1) / 2, cz), segs=segs, bevel=bevel, r2=r2)
    rr = max(r, r2 or 0)
    fit = dict(fit)
    for a in "xz":   # центр-привязка -> габарит «центр ± радиус»
        c0 = fit[a][0]
        fit[a] = [[round(c0[0] - rr, 5), c0[1]], [round(c0[0] + rr, 5), c0[1]]]
    pr = {"fit": fit}
    pr.update(props or {})
    o = _obj(name, bm, [material], pr)
    smooth_by_angle(o, 50)
    return o


def fixed_mesh(name, verts_or_bm, mats, pos, props=None, smooth=40):
    """Фиксированная деталь fix_*: геометрия задаётся вокруг своей точки привязки
    (в координатах планировщика), объект ставится в pos (привязки)."""
    assert name.startswith("fix_"), name
    p = Vector([evp(pos[a], a, props) for a in "xyz"])
    o = _obj(name, verts_or_bm, mats, dict({"pos": pos}, **(props or {})))
    o.location = V(*p)
    if smooth:
        smooth_by_angle(o, smooth)
    return o


def instance(src, name, pos, rot_y_deg=0.0, props=None):
    """Повтор фиксированной детали с ОБЩЕЙ геометрией (одна mesh в glTF)."""
    o = bpy.data.objects.new(name, src.data)
    link(o)
    o.location = V(*[evp(pos[a], a, props) for a in "xyz"])
    o.rotation_euler = (0, 0, math.radians(rot_y_deg))
    o["pos"] = json.dumps(pos)
    if rot_y_deg:
        o["rotY"] = rot_y_deg
    for k, v in (props or {}).items():
        o[k] = json.dumps(v) if isinstance(v, (dict, list)) else v
    return o


# локальные примитивы (в координатах планировщика, вокруг 0) -> bmesh в Blender-осях
def bm_box(sx, sy, sz, c=(0, 0, 0), bevel=0.002, segs=2):
    return _panel_bm((sx, sz, sy), V(*c), bevel, segs)


def bm_cyl(r, h, c=(0, 0, 0), axis="y", segs=16, bevel=0.0, r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r,
                          radius2=r if r2 is None else r2, depth=h)
    if bevel > 0:
        caps = [e for e in bm.edges if len(e.link_faces) == 2 and
                abs(e.link_faces[0].normal.dot(e.link_faces[1].normal)) < 0.5]
        bmesh.ops.bevel(bm, geom=caps, offset=bevel, segments=2, profile=0.5, affect="EDGES",
                        clamp_overlap=True)
    rot = {"y": Matrix(), "x": Matrix.Rotation(math.pi / 2, 4, "Y"),
           "z": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
    bmesh.ops.transform(bm, matrix=Matrix.Translation(V(*c)) @ rot, verts=bm.verts)
    return bm


def bm_merge(*bms):
    """Слить несколько bmesh (материал каждого — индекс в порядке аргументов (bm, idx))."""
    out = bmesh.new()
    for bm, idx in bms:
        me = bpy.data.meshes.new("_tmp")
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.material_index = idx
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
    return out


def slab(name, outline, y0, y1, fit, face_mat, edge_mat=None, bevel=0.002, segs=2, props=None):
    """Фигурная плита: контур outline [(x, z), ...] в координатах планировщика
    (против часовой стрелки при взгляде сверху), толщина y0..y1. Скругляются
    только верхняя и нижняя кромки. fit — привязки габарита (как у panel)."""
    bm = bmesh.new()
    vs = [bm.verts.new(V(x, y0, z)) for (x, z) in outline]
    f = bm.faces.new(vs)
    bmesh.ops.recalc_face_normals(bm, faces=[f])
    if f.normal.z > 0:
        f.normal_flip()
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    top = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, 0, y1 - y0)), verts=top)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0:
        rims = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-6]
        bmesh.ops.bevel(bm, geom=rims, offset=min(bevel, (y1 - y0) * 0.45), segments=segs, profile=0.5,
                        affect="EDGES", clamp_overlap=True)
    if face_mat.name == "mat_top":
        edge_mat = None
    mats = [face_mat] + ([edge_mat] if edge_mat else [])
    if edge_mat:
        for fc in bm.faces:
            fc.material_index = 0 if abs(fc.normal.z) > 0.7 else 1
    pr = {"fit": fit}
    pr.update(props or {})
    o = _obj(name, bm, mats, pr)
    smooth_by_angle(o, 35)
    return o


def frame_sweep(name, path, profile, material, fit, closed=False, margin=None, props=None):
    """Рама/труба по пути path [(x, y, z) в координатах планировщика]."""
    o = sweep(name, [V(*p) for p in path], profile, material, closed=closed)
    o["fit"] = json.dumps(fit)
    if margin:
        o["m"] = margin
    for k, v in (props or {}).items():
        o[k] = json.dumps(v) if isinstance(v, (dict, list)) else v
    return o


def rounded_outline(x0, z0, x1, z1, r, seg=6):
    """Контур прямоугольника со скруглёнными углами (против часовой сверху)."""
    pts = []
    for cx, cz, a0 in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90), (x0 + r, z0 + r, 180), (x1 - r, z0 + r, 270)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


# --------------------------------------------------------------------------- мягкие формы (кресла)
def grid_box(xs, ys, zs):
    idx, verts, faces = {}, [], []

    def vid(i, j, k):
        if (i, j, k) not in idx:
            idx[(i, j, k)] = len(verts)
            verts.append(Vector((xs[i], ys[j], zs[k])))
        return idx[(i, j, k)]

    nx, ny, nz = len(xs), len(ys), len(zs)
    for i in range(nx - 1):
        for j in range(ny - 1):
            faces.append([vid(i, j, 0), vid(i, j + 1, 0), vid(i + 1, j + 1, 0), vid(i + 1, j, 0)])
            faces.append([vid(i, j, nz - 1), vid(i + 1, j, nz - 1), vid(i + 1, j + 1, nz - 1), vid(i, j + 1, nz - 1)])
    for i in range(nx - 1):
        for k in range(nz - 1):
            faces.append([vid(i, 0, k), vid(i + 1, 0, k), vid(i + 1, 0, k + 1), vid(i, 0, k + 1)])
            faces.append([vid(i, ny - 1, k), vid(i, ny - 1, k + 1), vid(i + 1, ny - 1, k + 1), vid(i + 1, ny - 1, k)])
    for j in range(ny - 1):
        for k in range(nz - 1):
            faces.append([vid(0, j, k), vid(0, j, k + 1), vid(0, j + 1, k + 1), vid(0, j + 1, k)])
            faces.append([vid(nx - 1, j, k), vid(nx - 1, j + 1, k), vid(nx - 1, j + 1, k + 1), vid(nx - 1, j, k + 1)])
    return verts, faces


def soft_lin(n, edge):
    inner = [(-1 + edge) + (2 - 2 * edge) * t / (n - 1) for t in range(n)] if n > 1 else [0.0]
    return [-1.0] + inner + [1.0]


def soft_cushion(name, size, center, material, deform=None, edge=(0.25, 0.25, 0.3), n=(4, 4, 1), levels=2):
    """Мягкий блок (в Blender-осях: size=(x, y, z), center Blender). Возвращает объект."""
    xs, ys, zs = (soft_lin(n[i], edge[i]) for i in range(3))
    verts, faces = grid_box(xs, ys, zs)
    half = Vector(size) * 0.5
    out = []
    for v in verts:
        p = Vector((v.x * half.x, v.y * half.y, v.z * half.z))
        if deform:
            p += deform(v)
        out.append(p + Vector(center))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in out], [], faces)
    o = _obj(name, me, [material])
    for p in me.polygons:
        p.use_smooth = True
    if levels:
        m = o.modifiers.new("subd", "SUBSURF")
        m.levels = m.render_levels = levels
        apply_mods(o)
    return o


def mesh_from(name, verts, faces, material, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate()
    o = _obj(name, me, [material])
    if smooth:
        smooth_by_angle(o, 60)
    return o


def sweep(name, path, profile, material, closed=False):
    verts, faces = [], []
    n, m = len(path), len(profile)
    up = Vector((0, 0, 1))
    prev = None
    for i, p in enumerate(path):
        p = Vector(p)
        if closed:
            t = (Vector(path[(i + 1) % n]) - Vector(path[i - 1])).normalized()
        else:
            t = (Vector(path[min(i + 1, n - 1)]) - Vector(path[max(i - 1, 0)])).normalized()
        if prev is None:
            ref = up if abs(t.dot(up)) < 0.9 else Vector((1, 0, 0))
            side = t.cross(ref).normalized()
        else:
            side = (prev - t * prev.dot(t)).normalized()
        prev = side
        nrm = side.cross(t).normalized()
        for (u, v) in profile:
            verts.append(p + side * u + nrm * v)
    for i in range(n if closed else n - 1):
        a, b = i * m, ((i + 1) % n) * m
        for j in range(m):
            faces.append([a + j, a + (j + 1) % m, b + (j + 1) % m, b + j])
    if not closed:
        faces.append(list(range(m))[::-1])
        faces.append([(n - 1) * m + j for j in range(m)])
    return mesh_from(name, verts, faces, material)


def rounded_rect_profile(w, h, r, seg=3):
    r = min(r, w / 2 - 1e-5, h / 2 - 1e-5)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90),
                       (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for s in range(seg + 1):
            a = math.radians(a0 + 90 * s / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def circle_profile(r, seg=10):
    return [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]


def apply_mods(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    old = o.data
    o.modifiers.clear()
    o.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)


def join(objs, name):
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


# --------------------------------------------------------------------------- UV (1 unit = 1 м)
def uv_object(o):
    """UV в метрах, V вдоль волокон. Координаты берутся в осях планировщика."""
    me = o.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.active.data
    mw = o.matrix_world
    top_long_x = SIZE["x"] >= SIZE["z"]
    for p in me.polygons:
        slot = me.materials[p.material_index].get("slot", "") if me.materials else ""
        nb = mw.to_3x3() @ p.normal
        n = Vector((nb.x, nb.z, -nb.y))          # нормаль в осях планировщика
        dom = max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            cb = mw @ me.vertices[me.loops[li].vertex_index].co
            c = (cb.x, cb.z, -cb.y)              # x, y(up), z(front)
            if dom == 1:                          # горизонтальная грань
                if slot == "top" and not top_long_x:
                    u, v = c[0], c[2]
                else:
                    u, v = c[2], c[0]
            elif dom == 0:                        # торец/бок, нормаль по x
                u, v = c[2], c[1]
            else:                                 # фасад/задник, нормаль по z
                u, v = c[0], c[1]
            uv[li].uv = (u, v)


def uv_all():
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and not o.get("helper"):
            uv_object(o)


# --------------------------------------------------------------------------- экспорт
def finalize(model_id):
    root = bpy.data.objects.new(model_id, None)
    link(root)
    for o in list(bpy.context.scene.objects):
        if o.type == "MESH" and not o.get("helper") and o.parent is None:
            o.parent = root
    uv_all()
    return root


def tri_count(objs=None):
    t = 0
    for o in objs or bpy.context.scene.objects:
        if o.type == "MESH" and not o.get("helper"):
            t += sum(len(p.vertices) - 2 for p in o.data.polygons)
    return t


def bbox():
    mn, mx = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and not o.get("helper") and not o.hide_render:
            for v in o.data.vertices:
                c = o.matrix_world @ v.co
                c = Vector((c.x, c.z, -c.y))
                mn = Vector(map(min, mn, c))
                mx = Vector(map(max, mx, c))
    return mn, mx


def export_glb(name):
    os.makedirs(MODELS, exist_ok=True)
    raw = os.path.join(MODELS, f"_{name}_raw.glb")
    out = os.path.join(MODELS, f"{name}.glb")
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.export_scene.gltf(
        filepath=raw, export_format="GLB", export_yup=True, export_apply=True,
        export_texcoords=True, export_normals=True, export_tangents=False,
        export_vertex_color="NONE", export_attributes=False,
        export_materials="EXPORT", export_image_format="NONE",
        export_cameras=False, export_lights=False, export_extras=True,
        use_visible=False,
    )
    # Draco (геометрия декодируется в float в исходных координатах — удобно растягивать)
    cmd = [GLTF_TRANSFORM, "draco", raw, out, "--quantize-position", "14",
           "--quantize-normal", "10", "--quantize-texcoord", "12"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("gltf-transform failed, exporting uncompressed:", r.stderr[-500:])
        os.replace(raw, out)
    else:
        os.remove(raw)
    return out


# --------------------------------------------------------------------------- секции
def section_layout(rules, W=None):
    """Те же правила, что sectionsFor() в glb_variants.js."""
    W = SIZE["x"] if W is None else W
    secs = rules["sections"]
    n = next((s["n"] for s in secs if W <= s["maxW"]), secs[-1]["n"])
    x0, x1 = ev(rules["slot"]["x0"], "x", W), ev(rules["slot"]["x1"], "x", W)
    t = rules["slot"].get("partitionT", 0)
    w = (x1 - x0 - (n - 1) * t) / n
    cs = [x0 + w / 2 + i * (w + t) for i in range(n)]
    walls = [c - w / 2 - t / 2 for c in cs[1:]]
    var = next((v["variant"] for v in rules.get("doorsPerSection", []) if w <= v["maxSlotW"]), None)
    return dict(n=n, cs=cs, w=w, walls=walls, variant=var)


def cells(r):
    """Раскладка ячеек ящиков по умолчанию: (n, высота ячейки, низ)."""
    a, b = ev(r["from"], "y"), ev(r["to"], "y")
    n = max(r.get("min", 1), round((b - a) / r["pitch"]))
    return n, (b - a) / n, a


def use_first_slot(rules):
    """Детали секции строятся в первой ячейке раскладки по умолчанию."""
    L = section_layout(rules)
    SLOT.update(c=L["cs"][0], w=L["w"])
    return L


def expand_sections(rules):
    """Только для рендера: копии деталей секций и перегородок по раскладке."""
    if not rules.get("sections") or not rules.get("slot"):
        return
    L = section_layout(rules)
    for o in list(bpy.context.scene.objects):
        if o.type != "MESH" or o.hide_render:
            continue
        if o.get("frame") == "slot":
            for c in L["cs"][1:]:
                k = o.copy()
                k["helper"] = True
                link(k)
                k.location.x += c - L["cs"][0]
        elif o.get("role") == "partition":
            if not L["walls"]:
                o.hide_render = True
                continue
            xs = [(o.matrix_world @ v.co).x for v in o.data.vertices]
            bc = (min(xs) + max(xs)) / 2
            o.location.x += L["walls"][0] - bc
            for wx in L["walls"][1:]:
                k = o.copy()
                k["helper"] = True
                link(k)
                k.location.x += wx - L["walls"][0]


# --------------------------------------------------------------------------- рендер
def expand_repeats():
    """Только для рендера: размножить детали с repeat так же, как это сделает
    планировщик (число = round(длина / шаг) - 1, равномерно). Не экспортируется."""
    for o in list(bpy.context.scene.objects):
        if "repeat" not in o.keys() or o.hide_render:
            continue
        r = json.loads(o["repeat"])
        a, b = ev(r["from"], "y"), ev(r["to"], "y")
        if r.get("mode") == "cells":       # ящики: деталь построена в нижней ячейке
            n = max(r.get("min", 1), round((b - a) / r["pitch"]))
            ch = (b - a) / n
            for i in range(1, n):
                c = o.copy()
                c["helper"] = True
                link(c)
                c.location.z += i * ch
            continue
        n = max(0, round((b - a) / r["pitch"]) - 1)
        ys = [a + (b - a) * (i + 1) / (n + 1) for i in range(n)]
        cur = (o.matrix_world @ Vector(o.bound_box[0])).z + r["t"] / 2
        if not ys:
            o.hide_render = True
        for i, y in enumerate(ys[1:], 1):
            c = o.copy()
            c["helper"] = True
            link(c)
            c.location.z += y - ys[0]
        o.location.z += ys[0] - cur if ys else 0


def setup_studio():
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = 64
    s.cycles.use_denoising = True
    s.render.film_transparent = True
    try:
        s.view_settings.view_transform = "Khronos PBR Neutral"
    except TypeError:
        s.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.new("studio")
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    tc, sep, ramp = (nt.nodes.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
    ramp.color_ramp.elements[0].color = (0.35, 0.35, 0.36, 1)
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.55
    s.world = w
    for name, loc, size, e, col in (("key", (-2.6, -3.2, 3.6), 2.5, 420, (1, .97, .93)),
                                    ("fill", (3.4, -2.0, 1.8), 3.0, 140, (.93, .96, 1)),
                                    ("rim", (1.0, 3.5, 3.0), 2.0, 260, (1, 1, 1)),
                                    ("top", (0, 0, 4.0), 3.0, 120, (1, 1, 1))):
        d = bpy.data.lights.new(name, "AREA")
        d.energy, d.size, d.color = e, size, col
        o = bpy.data.objects.new(name, d)
        o.location = loc
        o.rotation_euler = (-Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        o["helper"] = True
        link(o)
    bpy.ops.mesh.primitive_plane_add(size=200)
    f = bpy.context.active_object
    f.is_shadow_catcher = True
    f["helper"] = True


def render_views(name, views=None, res=1000, samples=64):
    from PIL import Image
    s = bpy.context.scene
    s.cycles.samples = samples
    s.render.resolution_x = s.render.resolution_y = res
    views = views or [("34", -35, 18), ("front", 0, 6), ("back34", 145, 22)]
    mn, mx = bbox()
    mnb, mxb = V(mn.x, mn.y, mx.z), V(mx.x, mx.y, mn.z)   # back to blender corners
    ctr = (V(*mn) + V(*mx)) / 2
    coords = []
    for x in (mn.x, mx.x):
        for y in (mn.y, mx.y):
            for z in (mn.z, mx.z):
                coords.extend(V(x, y, z))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 70
    cam["helper"] = True
    link(cam)
    s.camera = cam
    os.makedirs(RENDERS, exist_ok=True)
    out = []
    for tag, az, el in views:
        a, e = math.radians(az), math.radians(el)
        d = Vector((math.sin(a), -math.cos(a), 0)) * math.cos(e) + Vector((0, 0, math.sin(e)))
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        loc, _ = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), coords)
        cam.location = ctr + (Vector(loc) - ctr) * 1.12
        bpy.context.view_layer.update()
        p = os.path.join(RENDERS, f"{name}_{tag}.png")
        s.render.filepath = p
        bpy.ops.render.render(write_still=True)
        im = Image.open(p).convert("RGBA")
        Image.alpha_composite(Image.new("RGBA", im.size, (244, 244, 242, 255)), im).convert("RGB").save(p)
        out.append(p)
    return out
