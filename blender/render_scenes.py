"""
Secrets of the Sea — modèles et rendus Blender (EEVEE).

    blender --background --python blender/render_scenes.py -- [--preview] [shot ...]

Produit des PNG dans renders/raw/ ; scripts/optimize_images.py les convertit
ensuite en WebP dans renders/ (ce sont ces fichiers qu'on envoie sur Supabase Storage).
"""
import bpy
import bmesh
import math
import os
import random
import sys
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "renders", "raw")
os.makedirs(OUT, exist_ok=True)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PREVIEW = "--preview" in ARGS
ONLY = [a for a in ARGS if not a.startswith("--")]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def tryset(obj, **kw):
    for k, v in kw.items():
        try:
            setattr(obj, k, v)
        except Exception:
            pass


# ======================================================================= matériaux
def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


def _bsdf(m):
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    if b is None:
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(b.outputs[0], out.inputs[0])
    return nt, b


def mat(name, color, rough=0.5, metal=0.0, emit=None, strength=0.0, c2=None, nscale=6.0, alpha=1.0, transmission=0.0):
    """Matériau PBR ; c2 = seconde couleur mélangée par un bruit (bois, rouille, sable)."""
    m = bpy.data.materials.new(name)
    nt, b = _bsdf(m)
    b.inputs["Base Color"].default_value = (*srgb(color), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if c2:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = nscale
        nz.inputs["Detail"].default_value = 8
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.35
        ramp.color_ramp.elements[1].position = 0.7
        ramp.color_ramp.elements[0].color = (*srgb(color), 1)
        ramp.color_ramp.elements[1].color = (*srgb(c2), 1)
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        rr = nt.nodes.new("ShaderNodeMapRange")
        rr.inputs["To Min"].default_value = rough * 0.75
        rr.inputs["To Max"].default_value = min(1, rough * 1.25)
        nt.links.new(nz.outputs["Fac"], rr.inputs["Value"])
        nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
    if emit:
        b.inputs["Emission Color"].default_value = (*srgb(emit), 1)
        b.inputs["Emission Strength"].default_value = strength
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        tryset(m, surface_render_method="BLENDED", blend_method="BLEND")
    if transmission:
        for key in ("Transmission Weight", "Transmission"):
            if key in b.inputs:
                b.inputs[key].default_value = transmission
    return m


def emission_mat(name, color, strength):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*srgb(color), 1)
    e.inputs["Strength"].default_value = strength
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


def volume_mat(name, color, density, anisotropy=0.4, absorb=None):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = (*srgb(color), 1)
    v.inputs["Density"].default_value = density
    v.inputs["Anisotropy"].default_value = anisotropy
    if absorb:
        v.inputs["Absorption Color"].default_value = (*srgb(absorb), 1)
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(v.outputs[0], o.inputs["Volume"])
    return m


def swirl_mat(name):
    """Tourbillon : eau sombre + spirales d'écume lues dans l'attribut 'swirl'."""
    m = bpy.data.materials.new(name)
    nt, b = _bsdf(m)
    b.inputs["Base Color"].default_value = (*srgb("#06202a"), 1)
    b.inputs["Roughness"].default_value = 0.08
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "swirl"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*srgb("#041218"), 1)
    ramp.color_ramp.elements[1].color = (*srgb("#9fe9f2"), 1)
    ramp.color_ramp.elements[0].position = 0.55
    nt.links.new(at.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Emission Color"].default_value = (*srgb("#3fd0e0"), 1)
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.7
    mr.inputs["To Max"].default_value = 3.0
    nt.links.new(at.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], b.inputs["Emission Strength"])
    return m


M = {
    "wood": mat("wood", "#2c1c12", 0.7, c2="#4a3220", nscale=14),
    "deck": mat("deck", "#6e5238", 0.75, c2="#8d6c48", nscale=20),
    "sail": mat("sail", "#cfc5ae", 0.9, c2="#a99d84", nscale=3),
    "rope": mat("rope", "#1e1812", 0.9),
    "lantern": emission_mat("lantern", "#9dffcf", 40),
    "buoy_red": mat("buoy_red", "#9e1d16", 0.35, c2="#6b1510", nscale=9),
    "buoy_white": mat("buoy_white", "#d8d2c8", 0.4),
    "beacon": emission_mat("beacon", "#ff3b2f", 60),
    "plane": mat("plane", "#3d4a57", 0.35, 0.7, c2="#2c3640", nscale=5),
    "plane_dark": mat("plane_dark", "#14191f", 0.4, 0.5),
    "glass": mat("glass", "#9fd8ff", 0.05, emit="#4fb7ff", strength=1.5),
    "orange": mat("hydro_orange", "#e85a12", 0.35),
    "steel": mat("steel", "#8d969e", 0.25, 0.95),
    "sonar": emission_mat("sonar", "#53e6ff", 4),
    "sonar_core": emission_mat("sonar_core", "#d9fdff", 22),
    "hull": mat("hull", "#151211", 0.6, 0.3, c2="#3a2418", nscale=4),
    "hull_red": mat("hull_red", "#5a1d12", 0.8, 0.2, c2="#7a3a1d", nscale=6),
    "rust": mat("rust", "#5e2c15", 0.9, 0.3, c2="#a0552a", nscale=8),
    "super": mat("super", "#8e8371", 0.8, c2="#5e4a37", nscale=7),
    "funnel": mat("funnel", "#9a6a2e", 0.7, 0.2, c2="#5e3a1a", nscale=6),
    "black": mat("black", "#0c0c0c", 0.6),
    "sand": mat("sand", "#3d382e", 1.0, c2="#57503f", nscale=2.5),
    "rock": mat("rock", "#1e2226", 0.9, c2="#363c42", nscale=1.5),
    "alu": mat("alu", "#c9ccd1", 0.25, 0.9),
    "foil": mat("foil", "#c79a3a", 0.2, 1.0, c2="#8a6420", nscale=10),
    "panel": mat("panel", "#0e1c40", 0.15, 0.7, emit="#2346ff", strength=0.4),
    "scorch": mat("scorch", "#221d19", 0.85, 0.4, c2="#4a3a2c", nscale=6),
    "trieste": mat("trieste", "#a7aaa3", 0.5, 0.2, c2="#979a93", nscale=4),
    "gondola": mat("gondola", "#30353a", 0.4, 0.8),
    "porthole": emission_mat("porthole", "#ffc45a", 45),
    "jelly": emission_mat("jelly", "#ff5fd0", 9),
    "jelly_blue": emission_mat("jelly_blue", "#5fa8ff", 9),
    "ice": mat("ice", "#bfe3f2", 0.15, transmission=0.4),
    "swirl": swirl_mat("swirl"),
    "foam": emission_mat("foam", "#c8fbff", 5),
    "heat": emission_mat("heat", "#ff6a1f", 16),
    "ember": emission_mat("ember", "#ffb05a", 22),
    "lifeboat": mat("lifeboat", "#d9d4c8", 0.6),
    "rusticle": mat("rusticle", "#9a4519", 0.95, c2="#c06a2c", nscale=10),
    "water": mat("water", "#03090e", 0.04, 0.0),
    "mirror": mat("mirror", "#03070b", 0.12, 0.5),
    "floor": mat("floor", "#070b10", 0.3, 0.3),
    "pedestal": mat("pedestal", "#2a323b", 0.35, 0.7),
    "pedestal_top": mat("pedestal_top", "#12171d", 0.22, 0.5),
    "moon": emission_mat("moon", "#ffe2b8", 9),
    "column": emission_mat("column", "#8fe6ff", 3),
    "thread": emission_mat("thread", "#5fd6ea", 2),
    "island": mat("island", "#05080b", 0.9),
}
ACCENT = {
    "mary": emission_mat("ring_mary", "#9dffcf", 12),
    "bermuda": emission_mat("ring_bermuda", "#ff4a3a", 12),
    "bloop": emission_mat("ring_bloop", "#53e6ff", 12),
    "titanic": emission_mat("ring_titanic", "#ffb36a", 12),
    "nemo": emission_mat("ring_nemo", "#6f8bff", 12),
    "mariana": emission_mat("ring_mariana", "#ff6fd6", 12),
}

# ======================================================================= helpers
def reset():
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.lights, bpy.data.cameras, bpy.data.curves):
        for x in list(coll):
            coll.remove(x)
    for w in list(bpy.data.worlds):
        bpy.data.worlds.remove(w)
    random.seed(7)


def group(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    scene.collection.objects.link(e)
    e.location = loc
    e.parent = parent
    return e


def prim(kind, parent, name, m, bevel=0.0, **kw):
    getattr(bpy.ops.mesh, "primitive_%s_add" % kind)(**kw)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(m)
    o.parent = parent
    if bevel:
        bv = o.modifiers.new("bevel", "BEVEL")
        bv.width = bevel
        bv.segments = 2
        tryset(bv, limit_method="ANGLE")
    return o


def smooth(o):
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def mesh_obj(name, verts, faces, parent, mats, smooth_=False, mat_idx=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    o.parent = parent
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]):
        me.materials.append(m)
    if mat_idx:
        for p in me.polygons:
            p.material_index = mat_idx(p)
    if smooth_:
        smooth(o)
    return o


def grid_faces(nu, nv):
    f = []
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            f.append((a, a + 1, a + nu + 2, a + nu + 1))
    return f


def cyl_between(parent, name, m, p1, p2, r, verts=12):
    p1, p2 = Vector(p1), Vector(p2)
    d = p2 - p1
    o = prim("cylinder", parent, name, m, vertices=verts, radius=r, depth=d.length, location=(p1 + p2) / 2)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    return o


def hull(name, parent, mats, L, W, H, nx=40, nr=16, stern=0.6, sheer=0.18, mat_idx=None):
    verts, faces = [], []
    for i in range(nx + 1):
        t = i / nx
        x = (t - 0.5) * L
        if t > 0.62:
            w = W * max(math.cos((t - 0.62) / 0.38 * math.pi / 2), 0.0) ** 0.75
        else:
            w = W * (stern + (1 - stern) * math.sin(t / 0.62 * math.pi / 2))
        w = max(w, 0.015 * W)
        h = H * (0.75 + 0.25 * math.sin(math.pi * t))
        s = sheer * H * (2 * t - 1) ** 2 + 0.06 * H * t
        for j in range(nr + 1):
            a = math.pi * j / nr
            verts.append((x, -math.cos(a) * w, -math.sin(a) ** 0.55 * h + s))
    for i in range(nx):
        for j in range(nr):
            a = i * (nr + 1) + j
            faces.append((a, a + 1, a + nr + 2, a + nr + 1))
    port = [i * (nr + 1) for i in range(nx + 1)]
    star = [i * (nr + 1) + nr for i in range(nx + 1)]
    faces.append(port + star[::-1])
    faces.append(list(range(nr + 1)))
    return mesh_obj(name, verts, faces, parent, mats, smooth_=True, mat_idx=mat_idx)


def quad_sail(name, parent, m, c00, c10, c01, c11, bulge, n=(0, 1, 0), nu=14, nv=14, tear=0.0):
    c00, c10, c01, c11, n = map(Vector, (c00, c10, c01, c11, n))
    verts = []
    for j in range(nv + 1):
        v = j / nv
        for i in range(nu + 1):
            u = i / nu
            p = c00.lerp(c10, u).lerp(c01.lerp(c11, u), v)
            p += n * bulge * math.sin(math.pi * u) * math.sin(math.pi * (0.1 + 0.9 * v))
            p += n * 0.05 * noise.noise(Vector((u * 4, v * 4, 0.5)))
            verts.append(tuple(p))
    faces = grid_faces(nu, nv)
    if tear:
        random.seed(len(name))
        faces = [f for k, f in enumerate(faces) if not (k // nu < nv * tear and random.random() < 0.35)]
    o = mesh_obj(name, verts, faces, parent, m, smooth_=True)
    sol = o.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.01
    return o


def terrain(name, parent, m, size, n, amp, scale, falloff=True, z_fn=None, seed=0.3):
    verts = []
    for j in range(n + 1):
        for i in range(n + 1):
            x = (i / n - 0.5) * size
            y = (j / n - 0.5) * size
            z = amp * noise.noise(Vector((x * scale, y * scale, seed))) \
                + amp * 0.35 * noise.noise(Vector((x * scale * 3.1, y * scale * 3.1, 1.7))) \
                + amp * 0.1 * noise.noise(Vector((x * scale * 11, y * scale * 11, 3.3)))
            if falloff:
                r = math.hypot(x, y) / (size / 2)
                z -= max(0, r - 0.7) * amp * 3
            if z_fn:
                z += z_fn(x, y)
            verts.append((x, y, z))
    return mesh_obj(name, verts, grid_faces(n, n), parent, m, smooth_=True)


def jelly(name, parent, m, loc, s=0.35):
    g = group(name, loc, parent)
    bell = smooth(prim("uv_sphere", g, name + "_bell", m, segments=24, ring_count=12, radius=s))
    bell.scale = (1, 1, 0.6)
    for k in range(8):
        a = k / 8 * math.tau
        pts = []
        for t in range(6):
            pts.append((math.cos(a) * s * (0.6 - t * 0.05) + 0.05 * math.sin(t + k),
                        math.sin(a) * s * (0.6 - t * 0.05), -t * s * 0.7))
        for t in range(5):
            cyl_between(g, "%s_t%d_%d" % (name, k, t), m, pts[t], pts[t + 1], 0.012, 5)
    return g


def look(cam, target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def camera(loc, target, lens=40, dof=None):
    c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(c)
    c.location = loc
    c.data.lens = lens
    c.data.clip_end = 2000
    look(c, target)
    scene.camera = c
    if dof:
        c.data.dof.use_dof = True
        c.data.dof.focus_distance = dof[0]
        c.data.dof.aperture_fstop = dof[1]
    return c


def light(kind, loc, energy, color="#ffffff", target=None, size=1.0, spot=None, name="light", spec=1.0):
    ld = bpy.data.lights.new(name, kind)
    tryset(ld, specular_factor=spec)
    ld.energy = energy
    ld.color = srgb(color)
    tryset(ld, shadow_soft_size=size)
    if kind == "AREA":
        ld.size = size
    if spot:
        ld.spot_size = spot[0]
        ld.spot_blend = spot[1]
    tryset(ld, volume_factor=1.0)
    o = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(o)
    o.location = loc
    if target is not None:
        look(o, target)
    return o


def world_sky(horizon="#c46a3c", mid="#2a2f45", zenith="#05080f", stars=True, strength=1.0, below="#04070b"):
    """Ciel de nuit dégradé avec bande chaude à l'horizon et étoiles."""
    w = bpy.data.worlds.new("sky")
    scene.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (*srgb(below), 1)
    cr.elements[1].position = 1.0
    cr.elements[1].color = (*srgb(zenith), 1)
    hz = Vector(srgb(horizon))
    md = Vector(srgb(mid))
    blend = tuple(hz.lerp(md, 0.55))
    for pos, col in ((0.495, below), (0.5, horizon), (0.512, None), (0.545, mid), (0.72, zenith)):
        e = cr.elements.new(pos)
        e.color = (*(blend if col is None else srgb(col)), 1)
    for _ in ():
        e = cr.elements.new(pos)
        e.color = (*srgb(col), 1)
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -1
    mr.inputs["From Max"].default_value = 1
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    col_out = ramp.outputs["Color"]
    if stars:
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 420
        nt.links.new(tc.outputs["Generated"], vor.inputs["Vector"])
        st = nt.nodes.new("ShaderNodeMapRange")
        st.inputs["From Min"].default_value = 0.0
        st.inputs["From Max"].default_value = 0.035
        st.inputs["To Min"].default_value = 3.0
        st.inputs["To Max"].default_value = 0.0
        nt.links.new(vor.outputs["Distance"], st.inputs["Value"])
        hz = nt.nodes.new("ShaderNodeMapRange")  # pas d'étoiles près de l'horizon
        hz.inputs["From Min"].default_value = 0.06
        hz.inputs["From Max"].default_value = 0.35
        nt.links.new(sep.outputs["Z"], hz.inputs["Value"])
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        nt.links.new(st.outputs["Result"], mul.inputs[0])
        nt.links.new(hz.outputs["Result"], mul.inputs[1])
        add = nt.nodes.new("ShaderNodeVectorMath")
        add.operation = "ADD"
        nt.links.new(col_out, add.inputs[0])
        nt.links.new(mul.outputs[0], add.inputs[1])
        col_out = add.outputs[0]
    nt.links.new(col_out, bg.inputs["Color"])
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    return w


def world_flat(color, strength=1.0):
    w = bpy.data.worlds.new("flat")
    scene.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (*srgb(color), 1)
    bg.inputs["Strength"].default_value = strength
    return w


def ocean(size=400, loc=(0, 0, 0), hole=None, calm=False):
    bpy.ops.mesh.primitive_plane_add(size=2, location=loc)
    o = bpy.context.active_object
    o.name = "ocean"
    md = o.modifiers.new("ocean", "OCEAN")
    tryset(md, geometry_mode="GENERATE", resolution=16 if not PREVIEW else 8, viewport_resolution=8,
           spatial_size=60 if not calm else 120, size=1.0, repeat_x=7, repeat_y=7,
           wave_scale=0.35 if calm else 0.8, choppiness=0.9, wind_velocity=6 if calm else 11,
           wave_scale_min=0.01, random_seed=3, time=3.0)
    o.data.materials.append(M["water"])
    smooth(o)
    if hole is not None:
        c = prim("cylinder", None, "hole_cutter", M["black"], vertices=64, radius=hole[1], depth=20, location=hole[0])
        bo = o.modifiers.new("hole", "BOOLEAN")
        bo.operation = "DIFFERENCE"
        bo.object = c
        tryset(bo, solver="EXACT")
        c.hide_render = True
        c.hide_viewport = True
    return o


def water_volume(color, density, size=300, loc=(0, 0, -100), absorb=None, aniso=0.5):
    c = prim("cube", None, "water_volume", volume_mat("vol", color, density, aniso, absorb), size=size, location=loc)
    return c


def moon(loc, r=6):
    return smooth(prim("uv_sphere", None, "moon", M["moon"], segments=48, ring_count=24, radius=r, location=loc))


def islands(radius=600, z=0, count=6):
    random.seed(11)
    for k in range(count):
        a = math.radians(60 + k * 12 + random.uniform(-4, 4))
        x, y = math.cos(a) * radius, math.sin(a) * radius
        s = random.uniform(30, 70)
        o = prim("ico_sphere", None, "island%d" % k, M["island"], subdivisions=3, radius=s, location=(x, y, z - s * 0.75))
        for v in o.data.vertices:
            v.co *= 1 + 0.4 * noise.noise(v.co * 0.08 + Vector((k, 0, 0)))
        o.scale = (2.2, 1, 0.55)


# ======================================================================= modèles
def make_mary(parent):
    ship = group("mc_ship", (0, 0, 0.45), parent)
    deck_idx = lambda p: 1 if abs(p.normal.z) > 0.9 and p.center.z > -0.05 else 0
    hull("mc_hull", ship, [M["wood"], M["deck"]], 9.0, 1.25, 1.35, mat_idx=deck_idx)
    # bordé : listons le long de la coque
    for z, w in ((-0.25, 1.22), (-0.55, 1.16)):
        cyl_between(ship, "mc_wale", M["wood"], (-4.4, -w, z + 0.05), (3.2, -w * 0.92, z + 0.12), 0.03, 6)
        cyl_between(ship, "mc_wale", M["wood"], (-4.4, w, z + 0.05), (3.2, w * 0.92, z + 0.12), 0.03, 6)
    for x in [i * 0.55 - 4.2 for i in range(15)]:  # chandeliers de bastingage
        for side in (-1, 1):
            cyl_between(ship, "mc_stanchion", M["wood"], (x, side * 1.18, 0.05), (x, side * 1.18, 0.45), 0.02, 5)
    cyl_between(ship, "mc_rail_p", M["wood"], (-4.3, -1.18, 0.45), (3.6, -0.95, 0.55), 0.03, 6)
    cyl_between(ship, "mc_rail_s", M["wood"], (-4.3, 1.18, 0.45), (3.6, 0.95, 0.55), 0.03, 6)
    prim("cube", ship, "mc_cabin", M["wood"], bevel=0.04, size=1, location=(-2.6, 0, 0.45)).scale = (1.6, 1.3, 0.6)
    prim("cube", ship, "mc_cabin_roof", M["deck"], bevel=0.03, size=1, location=(-2.6, 0, 0.8)).scale = (1.75, 1.42, 0.08)
    prim("cube", ship, "mc_hatch", M["deck"], bevel=0.03, size=1, location=(0.6, 0, 0.3)).scale = (1.1, 0.9, 0.35)
    for k in range(3):
        prim("cylinder", ship, "mc_barrel%d" % k, M["wood"], bevel=0.02, vertices=16, radius=0.18, depth=0.45,
             location=(-0.6 + k * 0.38, 0.55, 0.25))
    cyl_between(ship, "mc_bowsprit", M["wood"], (4.2, 0, 0.5), (7.2, 0, 1.5), 0.07)
    fore_x, main_x = 2.1, -1.2
    cyl_between(ship, "mc_foremast", M["wood"], (fore_x, 0, 0), (fore_x, 0, 8.2), 0.11)
    cyl_between(ship, "mc_mainmast", M["wood"], (main_x, 0, 0), (main_x, 0, 8.8), 0.12)
    for mx, z in ((fore_x, 5.1), (main_x, 5.6)):
        prim("cube", ship, "mc_top", M["wood"], bevel=0.02, size=1, location=(mx, 0, z)).scale = (0.6, 0.9, 0.06)
    yards = [(1.9, 3.6), (4.0, 3.0), (5.9, 2.4), (7.5, 1.8)]
    for k, (z, w) in enumerate(yards):
        cyl_between(ship, "mc_yard%d" % k, M["wood"], (fore_x, -w / 2 - 0.2, z), (fore_x, w / 2 + 0.2, z), 0.05, 8)
    for k in range(3):
        z0, w0 = yards[k]
        z1, w1 = yards[k + 1]
        quad_sail("mc_sail_sq%d" % k, ship, M["sail"],
                  (fore_x + 0.05, -w0 / 2, z0 + 0.15), (fore_x + 0.05, w0 / 2, z0 + 0.15),
                  (fore_x + 0.05, -w1 / 2, z1 - 0.1), (fore_x + 0.05, w1 / 2, z1 - 0.1),
                  0.45, n=(1, 0, 0))
    cyl_between(ship, "mc_boom", M["wood"], (main_x, 0, 1.4), (-4.6, 0, 1.6), 0.06, 8)
    cyl_between(ship, "mc_gaff", M["wood"], (main_x, 0, 6.2), (-4.0, 0, 7.4), 0.05, 8)
    quad_sail("mc_sail_gaff", ship, M["sail"], (main_x - 0.1, 0, 1.55), (-4.4, 0, 1.7), (main_x - 0.1, 0, 6.1), (-3.9, 0, 7.25), 0.35)
    quad_sail("mc_jib1", ship, M["sail"], (fore_x + 0.2, 0, 1.2), (6.6, 0, 1.3), (fore_x + 0.2, 0, 6.8), (fore_x + 0.25, 0, 6.9), 0.25)
    quad_sail("mc_jib2", ship, M["sail"], (fore_x + 1.5, 0, 1.0), (4.4, 0, 0.9), (fore_x + 0.3, 0, 7.8), (fore_x + 0.32, 0, 7.85), 0.2)
    for side in (-1, 1):
        for mx, top in ((fore_x, 7.6), (main_x, 8.2)):
            for dx in (-0.5, -0.15, 0.2):
                cyl_between(ship, "mc_shroud", M["rope"], (mx + dx, side * 1.2, 0.3), (mx, side * 0.1, top), 0.012, 4)
    cyl_between(ship, "mc_stay", M["rope"], (fore_x, 0, 8.1), (7.1, 0, 1.5), 0.014, 4)
    cyl_between(ship, "mc_stay2", M["rope"], (main_x, 0, 8.7), (fore_x, 0, 8.0), 0.014, 4)
    cyl_between(ship, "mc_backstay", M["rope"], (main_x, 0, 8.7), (-4.4, 0, 0.6), 0.012, 4)
    cyl_between(ship, "mc_lantern_post", M["wood"], (-4.1, 0, 0.6), (-4.1, 0, 1.6), 0.04, 6)
    prim("uv_sphere", ship, "mc_lantern", M["lantern"], segments=16, ring_count=8, radius=0.13, location=(-4.1, 0, 1.75))
    for dx in (-3.2, -2.0):  # bossoirs vides : le canot a disparu
        cyl_between(ship, "mc_davit", M["steel"], (dx, 1.05, 0.2), (dx, 1.6, 1.3), 0.04, 6)
    ship.rotation_euler = (math.radians(3), 0, math.radians(-8))
    return ship


def make_vortex(parent, top_r=6.5, depth=18):
    verts, cols = [], []
    NA, ND = 96, 70
    for j in range(ND + 1):
        d = j / ND * depth
        r = top_r * math.exp(-d / 3.2) + 0.25
        twist = d * 0.55
        for i in range(NA + 1):
            a = i / NA * math.tau + twist
            wob = 0.1 * math.sin(i / NA * math.tau * 7 + d)
            verts.append((math.cos(a) * (r + wob), math.sin(a) * (r + wob), -d + 0.02))
            s = 0.5 + 0.5 * math.sin(i / NA * math.tau * 6 + d * 1.2)
            cols.append(s ** 6 * math.exp(-d / 6))
    o = mesh_obj("bermuda_vortex", verts, grid_faces(NA, ND), parent, M["swirl"], smooth_=True)
    attr = o.data.color_attributes.new("swirl", "FLOAT_COLOR", "POINT")
    for i, c in enumerate(cols):
        attr.data[i].color = (c, c, c, 1)
    # rubans d'écume : gardent leur lumière dans le modèle 3D du site (les textures procédurales, elles, sont perdues)
    for k in range(7):
        a0 = k / 7 * math.tau
        fv, ff, steps = [], [], 60
        for j in range(steps + 1):
            u = j / steps
            d = u * depth * 0.62
            r = top_r * math.exp(-d / 3.2) + 0.25 - 0.04
            a = a0 + d * 0.55 + u * 1.4
            w = 0.16 * (1 - u) ** 1.5 + 0.015
            for side in (-1, 1):
                rr = r + side * w
                fv.append((math.cos(a) * rr, math.sin(a) * rr, -d + 0.05))
            if j:
                b = 2 * (j - 1)
                ff.append((b, b + 1, b + 3, b + 2))
        mesh_obj("bermuda_foam%d" % k, fv, ff, o, M["foam"])
    return o


def make_plane(parent, loc=(0, 0, 0), rot=(0, 0, 0)):
    plane = group("bermuda_plane", loc, parent)
    smooth(prim("cylinder", plane, "plane_fuselage", M["plane"], vertices=24, radius=0.32, depth=3.2, rotation=(0, math.pi / 2, 0)))
    smooth(prim("uv_sphere", plane, "plane_nose", M["plane_dark"], segments=24, ring_count=12, radius=0.32, location=(1.6, 0, 0))).scale = (0.6, 1, 1)
    smooth(prim("cone", plane, "plane_tail", M["plane"], vertices=24, radius1=0.32, radius2=0.08, depth=1.4, location=(-2.3, 0, 0.05), rotation=(0, -math.pi / 2, 0)))
    prim("cube", plane, "plane_wing", M["plane"], bevel=0.03, size=1, location=(0.2, 0, -0.12)).scale = (0.9, 4.6, 0.08)
    prim("cube", plane, "plane_hstab", M["plane"], bevel=0.02, size=1, location=(-2.75, 0, 0.05)).scale = (0.45, 1.6, 0.05)
    prim("cube", plane, "plane_fin", M["plane"], bevel=0.02, size=1, location=(-2.75, 0, 0.45)).scale = (0.55, 0.05, 0.75)
    smooth(prim("uv_sphere", plane, "plane_cockpit", M["glass"], segments=16, ring_count=8, radius=0.28, location=(0.3, 0, 0.3))).scale = (1.8, 0.8, 0.7)
    for k in range(3):
        b = prim("cube", plane, "plane_blade%d" % k, M["plane_dark"], size=1, location=(1.85, 0, 0))
        b.scale = (0.03, 0.12, 0.75)
        b.rotation_euler = (k * math.tau / 3, 0, 0)
    for side in (-1, 1):
        prim("uv_sphere", plane, "plane_navlight", emission_mat("nav%d" % side, "#ff3030" if side < 0 else "#30ff6a", 30),
             segments=8, ring_count=4, radius=0.05, location=(0.2, side * 2.3, -0.1))
    plane.rotation_euler = rot
    return plane


def make_buoy(parent, loc, k):
    b = group("buoy%d" % k, loc, parent)
    smooth(prim("cylinder", b, "buoy_body", M["buoy_red"], vertices=32, radius=0.45, depth=1.4, location=(0, 0, 0.2)))
    smooth(prim("cylinder", b, "buoy_band", M["buoy_white"], vertices=32, radius=0.47, depth=0.3, location=(0, 0, 0.45)))
    smooth(prim("cone", b, "buoy_top", M["buoy_red"], vertices=24, radius1=0.35, radius2=0.08, depth=1.0, location=(0, 0, 1.4)))
    prim("uv_sphere", b, "buoy_light", M["beacon"], segments=12, ring_count=8, radius=0.12, location=(0, 0, 2.0))
    return b


def make_hydrophone(parent, loc, cable=10):
    hyd = group("bloop_hydro", loc, parent)
    smooth(prim("uv_sphere", hyd, "hydro_float", M["orange"], segments=32, ring_count=16, radius=0.55, location=(0, 0, 3.2)))
    cyl_between(hyd, "hydro_cable", M["rope"], (0, 0, 2.7), (0, 0, -cable), 0.02, 6)
    smooth(prim("cylinder", hyd, "hydro_sensor", M["steel"], vertices=24, radius=0.22, depth=1.3, location=(0, 0, 0.6)))
    for k in range(3):
        smooth(prim("torus", hyd, "hydro_ring%d" % k, M["black"], major_radius=0.26, minor_radius=0.04, location=(0, 0, 0.15 + k * 0.45)))
    prim("uv_sphere", hyd, "hydro_led", M["sonar_core"], segments=8, ring_count=6, radius=0.05, location=(0.23, 0, 1.1))
    return hyd


def make_sound(parent, loc, rings=8, rmax=14, rot=(math.radians(90), 0, math.radians(20))):
    g = group("bloop_sound", loc, parent)
    prim("ico_sphere", g, "bloop_core", M["sonar_core"], subdivisions=3, radius=0.5)
    for k in range(rings):
        r = 1.0 + (rmax - 1) * (k / (rings - 1)) ** 1.3
        t = prim("torus", g, "bloop_ring%d" % k, M["sonar"], major_radius=r, minor_radius=0.025 + 0.01 * (1 - k / rings),
                 major_segments=160, minor_segments=8)
        t.rotation_euler = rot
    return g


def make_wave(parent, loc, n=72):
    wave = group("bloop_wave", loc, parent)
    for k in range(n):
        x = (k - n / 2) * 0.2
        env = math.exp(-((k - n * 0.47) / (n * 0.25)) ** 2)
        h = 0.12 + 2.6 * env * abs(math.sin(k * 0.22 * (1 + k / 40)))
        prim("cube", wave, "wave_bar%d" % k, M["sonar"], size=1, location=(x, 0, 0)).scale = (0.06, 0.06, h)
    return wave


def make_titanic(parent, debris=True):
    tit_idx = lambda p: 1 if p.center.z < -1.15 else 0
    bow = group("titanic_bow", (1.5, 0, 0.9), parent)
    hull("titanic_bow_hull", bow, [M["hull"], M["hull_red"]], 16, 1.5, 2.2, nx=48, nr=16, stern=0.95, sheer=0.12, mat_idx=tit_idx)
    for k in range(18):  # hublots
        for side in (-1, 1):
            prim("cylinder", bow, "porthole", M["black"], vertices=10, radius=0.06, depth=0.05,
                 location=(-6.5 + k * 0.62, side * (1.5 - max(0, k - 12) * 0.12), -0.35), rotation=(math.pi / 2, 0, 0))
    for k, (x, l, h) in enumerate(((-3.5, 7.5, 0.55), (-3.0, 6.0, 0.5), (-2.6, 4.6, 0.45))):
        d = prim("cube", bow, "tit_deck%d" % k, M["super"], bevel=0.03, size=1, location=(x, 0, 0.3 + k * 0.5 + h / 2))
        d.scale = (l, 2.4 - k * 0.3, h)
        for w in range(int(l / 0.35)):  # fenêtres
            for side in (-1, 1):
                prim("cube", bow, "win", M["black"], size=1,
                     location=(x - l / 2 + 0.2 + w * 0.35, side * (1.2 - k * 0.15 + 0.005), 0.3 + k * 0.5 + h / 2)).scale = (0.14, 0.02, h * 0.45)
    prim("cube", bow, "tit_bridge", M["super"], bevel=0.03, size=1, location=(0.6, 0, 1.0)).scale = (0.8, 2.3, 0.7)
    for k, fx in enumerate((-0.8, -4.4)):
        f = smooth(prim("cylinder", bow, "tit_funnel%d" % k, M["funnel"], vertices=32, radius=0.42, depth=2.6, location=(fx, 0, 2.9)))
        f.scale = (1.25, 0.85, 1)
        f.rotation_euler = (0, math.radians(-10), 0)
        t = smooth(prim("cylinder", bow, "tit_funnel_top%d" % k, M["black"], vertices=32, radius=0.43, depth=0.5, location=(fx + 0.22, 0, 4.05)))
        t.scale = (1.25, 0.85, 1)
        t.rotation_euler = (0, math.radians(-10), 0)
    cyl_between(bow, "tit_foremast", M["rust"], (3.6, 0, 0.2), (2.2, 0, 4.4), 0.07)
    cyl_between(bow, "tit_mainmast", M["rust"], (-6.4, 0, 1.0), (-6.9, 0, 4.6), 0.06)
    cyl_between(bow, "tit_stay", M["rope"], (2.2, 0, 4.4), (-6.9, 0, 4.6), 0.012, 4)
    for side in (-1, 1):  # canots de sauvetage le long du pont supérieur
        for x in (-1.6, -2.3, -3.0, -3.7):
            b = smooth(prim("uv_sphere", bow, "tit_lifeboat", M["lifeboat"], segments=16, ring_count=8, radius=1,
                            location=(x, side * 0.98, 1.88)))
            b.scale = (0.3, 0.1, 0.08)
    random.seed(21)
    for k in range(26):  # « rusticles » : stalactites de rouille sous le bastingage
        x = random.uniform(-5.5, 6.8)
        side = random.choice((-1, 1))
        half = 1.5 - max(0, (x + 6.5) / 0.62 - 12) * 0.12
        ln = random.uniform(0.25, 0.8)
        c = smooth(prim("cone", bow, "tit_rusticle", M["rusticle"], vertices=8, radius1=random.uniform(0.04, 0.09), radius2=0.0,
                        depth=ln, location=(x, side * (half + 0.03), 0.2 - ln / 2), rotation=(math.pi, 0, 0)))
    for side in (-1, 1):
        cyl_between(bow, "tit_rail", M["rust"], (-7.6, side * 1.45, 0.25), (7.4, side * 0.05, 0.6), 0.025, 6)
    bow.rotation_euler = (math.radians(4), math.radians(-3), math.radians(12))
    if not debris:
        return bow
    stern = group("titanic_stern", (-15, 9, 0.5), parent)
    sh = hull("titanic_stern_hull", stern, [M["rust"], M["hull_red"]], 8, 1.6, 2.0, nx=20, nr=12, stern=0.75, sheer=0.05, mat_idx=tit_idx)
    sh.scale = (1, 1, 0.7)
    prim("cube", stern, "tit_stern_deck", M["rust"], bevel=0.05, size=1, location=(0.5, 0, 0.6)).scale = (5, 2.6, 0.7)
    stern.rotation_euler = (math.radians(-9), math.radians(6), math.radians(200))
    f = smooth(prim("cylinder", parent, "tit_funnel_fallen", M["funnel"], vertices=32, radius=0.42, depth=2.8, location=(-7, 4, 0.5)))
    f.scale = (1.25, 0.85, 1)
    f.rotation_euler = (math.radians(88), 0, math.radians(40))
    random.seed(5)
    for k in range(50):
        x, y = random.uniform(-14, 4), random.uniform(-3, 12)
        kind = random.choice(("cube", "cube", "cylinder"))
        o = prim(kind, parent, "tit_debris%d" % k, random.choice((M["rust"], M["hull"], M["scorch"])), bevel=0.02,
                 location=(x, y, 0.15), **({"size": 1} if kind == "cube" else {"vertices": 10, "radius": 0.5, "depth": 1}))
        s = random.uniform(0.12, 0.55)
        o.scale = (s * random.uniform(0.6, 2.5), s, s * random.uniform(0.3, 1))
        o.rotation_euler = (random.random() * 3, random.random() * 3, random.random() * 3)
    return bow


def make_station(parent, loc=(0, 0, 0.6), rot=(8, -6, 25)):
    stn = group("nemo_station", loc, parent)
    smooth(prim("cylinder", stn, "mir_core", M["alu"], vertices=32, radius=0.75, depth=6.5, rotation=(0, math.pi / 2, 0)))
    for x in (-2.8, -1.6, 0.2, 1.8):
        smooth(prim("cylinder", stn, "mir_band", M["foil"], vertices=32, radius=0.78, depth=0.5 if x != -1.6 else 1.4,
                    location=(x, 0, 0), rotation=(0, math.pi / 2, 0)))
    smooth(prim("uv_sphere", stn, "mir_node", M["alu"], segments=32, ring_count=16, radius=0.95, location=(3.6, 0, 0)))
    for k, (r, l) in enumerate(((0.3, 5.0), (-1.9, 4.2), (2.6, 3.0))):
        d = Vector((0, math.cos(r), math.sin(r) * 0.4)).normalized()
        p1 = Vector((3.6, 0, 0)) + d * 0.9
        smooth(cyl_between(stn, "mir_module%d" % k, M["alu"] if k != 1 else M["foil"], p1, p1 + d * l, 0.55, 32))
    for k, (x, ang) in enumerate(((-0.5, 15), (1.6, -25), (-2.8, 70))):
        arm = group("mir_arm%d" % k, (x, 0, 0.75), stn)
        cyl_between(arm, "mir_mast", M["alu"], (0, 0, 0), (0, 0, 1.2), 0.04, 6)
        for side in (-1, 1):
            p = prim("cube", arm, "mir_panel", M["panel"], bevel=0.01, size=1, location=(0, side * 1.9, 1.2))
            p.scale = (1.0, 3.4, 0.03)
            for g in range(6):  # nervures des panneaux
                prim("cube", arm, "mir_rib", M["alu"], size=1, location=(0, side * (0.35 + g * 0.6), 1.22)).scale = (1.02, 0.02, 0.035)
        arm.rotation_euler = (math.radians(ang), math.radians(random.uniform(-20, 20)), 0)
    stn.rotation_euler = tuple(math.radians(a) for a in rot)
    return stn


def make_capsule(parent, loc, rot=(25, 40, 0)):
    cap = group("nemo_capsule", loc, parent)
    smooth(prim("cone", cap, "capsule_bell", M["scorch"], vertices=32, radius1=1.0, radius2=0.45, depth=1.4))
    smooth(prim("cylinder", cap, "capsule_service", M["alu"], vertices=32, radius=0.95, depth=1.6, location=(0, 0, -1.5)))
    smooth(prim("cone", cap, "capsule_nozzle", M["black"], vertices=24, radius1=0.25, radius2=0.45, depth=0.6, location=(0, 0, -2.6)))
    # rentrée atmosphérique : bord du bouclier chauffé au rouge et braises qui s'en détachent
    prim("torus", cap, "capsule_heat", M["heat"], major_radius=1.0, minor_radius=0.06, major_segments=64, minor_segments=8, location=(0, 0, -0.7))
    random.seed(33)
    for k in range(16):
        t = k / 15
        a = random.uniform(0, math.tau)
        rr = 0.6 + t * 0.9
        prim("ico_sphere", cap, "capsule_ember", M["ember"], subdivisions=1, radius=0.07 * (1 - t) + 0.02,
             location=(math.cos(a) * rr, math.sin(a) * rr, 0.9 + t * 1.7))
    cap.rotation_euler = tuple(math.radians(a) for a in rot)
    return cap


def make_nemo(parent):
    terrain("nemo_seabed", parent, M["sand"], 64, 140, 1.1, 0.1, seed=1.3)
    make_station(parent)
    smooth(prim("cylinder", parent, "nemo_tank", M["scorch"], vertices=32, radius=0.7, depth=4, location=(-7, 4, 0.5),
                rotation=(math.radians(85), 0, math.radians(30))))
    sat = group("nemo_satellite", (6, 6, 0.6), parent)
    prim("cube", sat, "sat_body", M["foil"], bevel=0.04, size=1.3)
    dish = smooth(prim("uv_sphere", sat, "sat_dish", M["alu"], segments=32, ring_count=16, radius=0.9, location=(0, 0, 0.9)))
    dish.scale = (1, 1, 0.3)
    for side in (-1, 1):
        prim("cube", sat, "sat_panel", M["panel"], bevel=0.01, size=1, location=(side * 2, 0, 0)).scale = (2.4, 0.9, 0.03)
    sat.rotation_euler = (math.radians(30), math.radians(-15), math.radians(10))
    make_capsule(parent, (-3, -4, 8))
    random.seed(9)
    for k in range(34):
        o = prim("cube", parent, "nemo_debris%d" % k, random.choice((M["alu"], M["foil"], M["scorch"], M["panel"])), bevel=0.01, size=1,
                 location=(random.uniform(-12, 12), random.uniform(-10, 10), 0.2))
        s = random.uniform(0.15, 0.7)
        o.scale = (s * 2, s, s * 0.2)
        o.rotation_euler = (random.random(), random.random(), random.random() * 3)


def make_trieste(parent, loc=(0, 0, 0), rot=(0, 4, -20), lamp=True):
    tr = group("mariana_trieste", loc, parent)
    flt = smooth(prim("uv_sphere", tr, "trieste_float", M["trieste"], segments=48, ring_count=24, radius=1))
    flt.scale = (3.2, 1.0, 1.0)
    prim("cube", tr, "trieste_tower", M["trieste"], bevel=0.05, size=1, location=(0.3, 0, 1.0)).scale = (0.8, 0.5, 0.8)
    prim("cube", tr, "trieste_deck", M["trieste"], bevel=0.02, size=1, location=(0, 0, 0.98)).scale = (4.6, 0.6, 0.06)
    smooth(prim("uv_sphere", tr, "trieste_gondola", M["gondola"], segments=32, ring_count=16, radius=0.75, location=(0.2, 0, -1.55)))
    cyl_between(tr, "trieste_neck", M["gondola"], (0.2, 0, -0.9), (0.2, 0, -0.6), 0.3, 16)
    prim("uv_sphere", tr, "trieste_porthole", M["porthole"], segments=12, ring_count=8, radius=0.12, location=(0.9, 0, -1.55))
    prim("uv_sphere", tr, "trieste_lamp", M["porthole"], segments=12, ring_count=8, radius=0.1, location=(2.6, 0, -0.75))
    for k in range(4):
        cyl_between(tr, "trieste_ballast%d" % k, M["gondola"], ((k - 1.5) * 1.3, -0.95, -0.5), ((k - 1.5) * 1.3, -0.95, -1.1), 0.12, 12)
    tr.rotation_euler = tuple(math.radians(a) for a in rot)
    if lamp:
        bpy.context.view_layer.update()
        p = tr.matrix_world @ Vector((2.7, 0, -0.8))
        d = tr.matrix_world.to_3x3() @ Vector((0.65, 0, -0.75))
        light("SPOT", p, 20000, "#ffe2a8", target=p + d * 5, size=0.05, spot=(math.radians(32), 0.4), name="trieste_spot")
    return tr


def make_icebergs(parent, spots):
    for k, (pos, s) in enumerate(spots):
        ice = prim("ico_sphere", parent, "ice%d" % k, M["ice"], subdivisions=4, radius=s, location=pos)
        for v in ice.data.vertices:
            v.co *= 1 + 0.3 * noise.noise(v.co * 0.9 + Vector((k, 0, 0)))
        ice.scale = (1.3, 1, 1.6)


def pedestal(parent, accent, r=3.4):
    g = group("pedestal", (0, 0, 0), parent)
    prim("cylinder", g, "ped_base", M["pedestal"], bevel=0.04, vertices=96, radius=r, depth=0.45, location=(0, 0, -0.225))
    prim("cylinder", g, "ped_top", M["pedestal_top"], bevel=0.02, vertices=96, radius=r * 0.92, depth=0.06, location=(0, 0, 0.02))
    t = prim("torus", g, "ped_ring", accent, major_radius=r * 0.82, minor_radius=0.025, major_segments=128, minor_segments=8, location=(0, 0, 0.06))
    t2 = prim("torus", g, "ped_ring_low", accent, major_radius=r + 0.02, minor_radius=0.012, major_segments=128, minor_segments=6, location=(0, 0, -0.12))
    for k in range(24):  # graduations comme sur les socles de la référence
        a = k / 24 * math.tau
        prim("cube", g, "ped_tick", accent if k % 6 == 0 else M["steel"], size=1,
             location=(math.cos(a) * r * 0.9, math.sin(a) * r * 0.9, 0.06)).scale = (0.18 if k % 6 == 0 else 0.08, 0.02, 0.01)
        bpy.context.active_object.rotation_euler = (0, 0, a)
    return g


def fit(g, size):
    """Met le groupe à l'échelle pour que sa plus grande dimension horizontale vaille 'size'."""
    bpy.context.view_layer.update()
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in bpy.data.objects:
        p = o
        inside = False
        while p:
            if p == g:
                inside = True
                break
            p = p.parent
        if inside and o.type == "MESH":
            for c in o.bound_box:
                w = o.matrix_world @ Vector(c)
                lo = Vector(map(min, lo, w))
                hi = Vector(map(max, hi, w))
    span = max(hi.x - lo.x, hi.y - lo.y, (hi.z - lo.z) * 1.4)
    s = size / span
    g.scale = (s, s, s)
    bpy.context.view_layer.update()
    g.location.z += -lo.z * s
    return s


# ======================================================================= rendu
def setup_render(w, h, samples=64):
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    scene.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
    scale = 0.4 if PREVIEW else 1.0
    scene.render.resolution_x = int(w * scale)
    scene.render.resolution_y = int(h * scale)
    scene.render.resolution_percentage = 100
    ee = scene.eevee
    tryset(ee, taa_render_samples=16 if PREVIEW else samples, use_raytracing=True, use_shadows=True,
           use_volumetric_shadows=True, volumetric_tile_size="4", volumetric_samples=64, volumetric_end=400,
           volumetric_light_clamp=0, use_gtao=True, ray_tracing_method="SCREEN", use_bloom=True, bloom_intensity=0.06)
    try:
        ee.ray_tracing_options.resolution_scale = "1"
    except Exception:
        pass
    vs = scene.view_settings
    tryset(vs, view_transform="AgX")
    for look_name in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            vs.look = look_name
            break
        except Exception:
            pass
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    add_glare()


def add_glare():
    """Halo lumineux (bloom) via le compositeur, compatible Blender 4 et 5."""
    try:
        ng = bpy.data.node_groups.new("glow", "CompositorNodeTree")
        scene.compositing_node_group = ng
        rl = ng.nodes.new("CompositorNodeRLayers")
        gl = ng.nodes.new("CompositorNodeGlare")
        out = ng.nodes.new("NodeGroupOutput")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        tryset(gl, glare_type="FOG_GLOW", quality="HIGH", threshold=1.2, size=8, mix=-0.75)
        for key, val in (("Type", "Fog Glow"), ("Threshold", 1.2), ("Strength", 0.35), ("Size", 0.6)):
            if key in gl.inputs:
                try:
                    gl.inputs[key].default_value = val
                except Exception:
                    pass
        ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
        ng.links.new(gl.outputs["Image"], out.inputs[0])
        return
    except Exception as e:
        print("glare (5.x) skipped:", e)
    try:
        scene.use_nodes = True
        nt = scene.node_tree
        rl = nt.nodes.get("Render Layers")
        comp = nt.nodes.get("Composite")
        gl = nt.nodes.new("CompositorNodeGlare")
        tryset(gl, glare_type="FOG_GLOW", quality="HIGH", threshold=1.2, size=8, mix=-0.75)
        nt.links.new(rl.outputs["Image"], gl.inputs["Image"])
        nt.links.new(gl.outputs["Image"], comp.inputs["Image"])
    except Exception as e:
        print("glare skipped:", e)


def render(name):
    scene.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", name)


# ======================================================================= plans
SHOTS = {}


def shot(fn):
    SHOTS[fn.__name__] = fn
    return fn


NIGHT = dict(horizon="#b35a33", mid="#1c2236", zenith="#04070d", below="#03060a")


@shot
def hero():
    world_sky(**NIGHT)
    ocean()
    islands()
    moon((110, 520, 36), 14)   # à droite : le texte d'accueil est en bas à gauche
    make_mary(group("g"))
    light("SUN", (0, 0, 10), 1.6, "#ffb98a", target=(-110, -520, -30), size=2)
    light("AREA", (6, -10, 6), 120, "#6aa8ff", target=(0, 0, 3), size=6, spec=0)       # contre-jour froid
    light("POINT", (-4.3, 0.6, 2.4), 25, "#9dffcf", size=0.1)                   # lanterne
    # titre sur une ligne en haut, textes en bas : le bateau reste dans la bande du milieu, ciel dégagé au-dessus
    camera((-1.5, -36, 2.2), (0.6, 0, 6.4), lens=45)
    setup_render(1920, 1080)
    render("hero")


@shot
def ch_mary():
    world_sky(**NIGHT)
    ocean()
    islands()
    moon((-260, 420, 50), 14)
    make_mary(group("g"))
    light("SUN", (0, 0, 10), 1.8, "#ffb98a", target=(260, -420, -40), size=2)
    light("AREA", (-8, 8, 7), 900, "#5f9cff", target=(0, 0, 3), size=8, spec=0)
    light("AREA", (10, -6, 9), 260, "#ffcf9f", target=(0, 0, 2), size=6, spec=0)
    light("POINT", (-4.3, 0.6, 2.4), 40, "#9dffcf", size=0.1)
    camera((14, -14.5, 2.6), (0.4, 0, 3.9), lens=32)
    setup_render(1920, 1080)
    render("ch_mary")


@shot
def ch_bermuda():
    world_sky(horizon="#7a3a2a", mid="#141a2a", zenith="#030508", below="#02040a")
    ocean(hole=((0, 0, 0), 6.55))
    make_vortex(group("v"))
    for k in range(3):
        a = k / 3 * math.tau + math.pi / 2
        make_buoy(None, (math.cos(a) * 9, math.sin(a) * 9, 0), k)
        light("POINT", (math.cos(a) * 9, math.sin(a) * 9, 2.4), 60, "#ff3b2f", size=0.1)
    make_plane(None, (3.6, -1.0, -1.0), (math.radians(35), math.radians(18), math.radians(70)))
    light("SUN", (0, 0, 10), 1.2, "#9fb6ff", target=(-30, 60, -40), size=2)
    light("POINT", (0, 0, -4), 500, "#3fd0e0", size=1)
    light("AREA", (-30, 40, 25), 30000, "#9fb6ff", target=(0, 0, 0), size=40, spec=0)
    moon((-160, 420, 30), 10)
    camera((-10, -25, 6.5), (0.5, 0, -0.2), lens=30)
    setup_render(1920, 1080)
    render("ch_bermuda")


def underwater(color="#0b4a63", density=0.02, absorb="#02121c", sun=8.0, size=200):
    world_flat("#020b12", 0.4)
    water_volume(color, density, size=size, loc=(0, 0, 0), absorb=absorb, aniso=0.7)
    if sun:
        light("SUN", (0, 0, 50), sun, "#bfe8ff", target=(8, 14, 0), size=1.5)


@shot
def ch_bloop():
    underwater("#0d5470", 0.025, "#03202c", sun=4.0)
    g = group("g")
    make_hydrophone(g, (-5, 2, 0))
    make_sound(g, (4, -1, -1))
    make_wave(g, (0, 4, -3.5))
    make_icebergs(g, (((22, 30, 12), 4.0),))
    random.seed(3)
    for k in range(7):
        jelly("jelly%d" % k, g, M["jelly"] if k % 2 else M["jelly_blue"],
              (random.uniform(-8, 8), random.uniform(-4, 8), random.uniform(-3, 4)), random.uniform(0.25, 0.45))
    light("POINT", (4, -1, -1), 400, "#53e6ff", size=0.4)
    camera((-4, -15, 1.0), (1.5, 0, 0), lens=30)
    setup_render(1920, 1080)
    render("ch_bloop")


@shot
def ch_titanic():
    underwater("#06283a", 0.03, "#010a12", sun=0.6)
    g = group("g")
    terrain("seabed", g, M["sand"], 80, 160, 0.9, 0.12)
    make_titanic(g)
    # projecteurs d'un robot sous-marin hors champ
    light("SPOT", (9, -14, 7), 22000, "#d8ecff", target=(1, 0, 1), size=0.2, spot=(math.radians(40), 0.6))
    light("SPOT", (14, -8, 6), 12000, "#ffd9a8", target=(-4, 2, 1), size=0.2, spot=(math.radians(35), 0.6))
    light("AREA", (0, 0, 14), 1500, "#6fa0c8", target=(0, 0, 0), size=20, spec=0.3)
    camera((11, -17, 4.5), (-2.2, 0, 1.4), lens=32)
    setup_render(1920, 1080)
    render("ch_titanic")


@shot
def ch_nemo():
    underwater("#071f33", 0.028, "#010812", sun=0.8)
    g = group("g")
    make_nemo(g)
    light("POINT", (-3, -4, 6.5), 600, "#ff8a3a", size=0.5)   # chaleur de rentrée
    light("SPOT", (6, -15, 9), 20000, "#d8e6ff", target=(0, 0, 1), size=0.2, spot=(math.radians(42), 0.6))
    light("AREA", (0, 0, 14), 1200, "#6f90c8", target=(0, 0, 0), size=20, spec=0.3)
    camera((5.5, -16, 6.0), (0, 0, 1.8), lens=30)
    setup_render(1920, 1080)
    render("ch_nemo")


def canyon(x, y):
    return 26 * min(abs(x) / 16, 1.0) ** 1.3 - 26


@shot
def ch_mariana():
    underwater("#06263a", 0.03, "#000812", sun=0)
    g = group("g")
    terrain("walls", g, M["rock"], 90, 180, 2.4, 0.09, falloff=False, z_fn=canyon)
    make_trieste(g, (0, 0, -16))
    random.seed(4)
    for k in range(12):
        jelly("jm%d" % k, g, M["jelly"] if k % 3 else M["jelly_blue"],
              (random.uniform(-6, 6), random.uniform(-10, 16), random.uniform(-22, -6)), random.uniform(0.2, 0.4))
    light("POINT", (0, -6, -10), 150, "#ff6fd6", size=2)
    light("AREA", (5, -11, -11), 900, "#7aa8d8", target=(0, 0, -16), size=4, spec=0.4)
    for k in range(4):
        light("POINT", ((-1) ** k * 7, -6 + k * 7, -11), 2500, "#2f7fb0", size=3, spec=0.2)
    camera((4.5, -12.5, -13.2), (0.3, 0, -16.6), lens=30)
    setup_render(1920, 1080)
    render("ch_mariana")


@shot
def centre():
    """La vue d'ensemble : l'abîme au centre, chaque cas sur son socle autour."""
    world_sky(horizon="#8a4a2e", mid="#161c2c", zenith="#03060b", below="#020409")
    bpy.ops.mesh.primitive_plane_add(size=800)
    bpy.context.active_object.data.materials.append(M["mirror"])
    islands(radius=500)
    # colonne de l'abîme
    prim("cylinder", None, "abyss_column", M["column"], vertices=32, radius=0.06, depth=40, location=(0, 0, 8))
    for k, r in enumerate((1.4, 2.2, 3.2)):
        prim("torus", None, "abyss_ring%d" % k, M["column"], major_radius=r, minor_radius=0.02 + 0.01 * k,
             major_segments=160, minor_segments=8, location=(0, 0, 0.05 + k * 0.6))
    smooth(prim("uv_sphere", None, "abyss_core", M["sonar_core"], segments=32, ring_count=16, radius=0.45, location=(0, 0, 2.2)))
    builders = [
        ("mary", lambda g: make_mary(g)),
        ("bermuda", lambda g: (make_vortex(g, 3.0, 2.5), make_plane(g, (1.6, 0, 0.4), (0.4, 0.2, 1.2)))),
        ("bloop", lambda g: (make_hydrophone(g, (-1, 0, 0), 0.2), make_sound(g, (1.2, 0, 1), 5, 2.4, (math.radians(90), 0, 0.3)))),
        ("titanic", lambda g: make_titanic(g, debris=False)),
        ("nemo", lambda g: make_station(g, (0, 0, 1), (0, 0, 20))),
        ("mariana", lambda g: make_trieste(g, (0, 0, 1.6), (0, 0, 10), lamp=False)),
    ]
    for k, (key, build) in enumerate(builders):
        a = math.radians(90 + 360 / 6 * k + 30)
        pos = Vector((math.cos(a) * 10, math.sin(a) * 10, 0.45))
        ped = group("ped_" + key, pos)
        pedestal(ped, ACCENT[key], r=2.1)
        obj = group("obj_" + key, (0, 0, 0.1), ped)
        build(obj)
        fit(obj, 3.6)
        light("AREA", pos + Vector((0, -2.5, 4)), 160, "#fff0dc", target=pos, size=2.5, spec=0)
        cyl_between(None, "thread", M["thread"], (0, 0, 0.03), (pos.x, pos.y, 0.03), 0.01, 6)
    light("SUN", (0, 0, 10), 1.0, "#ffb98a", target=(40, -300, -40), size=2, spec=0)
    light("AREA", (0, -14, 10), 500, "#7fb2ff", target=(0, 0, 0), size=14, spec=0)
    light("POINT", (0, 0, 3), 300, "#8fe6ff", size=0.5)
    camera((0, -27, 12), (0, 0, 0.2), lens=33)
    setup_render(1920, 1080)
    render("centre")


def surface_mat():
    """Surface vue d'en dessous : ondulations douces, plus claire au-dessus, qui se perd dans le bleu au loin."""
    m = bpy.data.materials.new("surface_below")
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 2.2, 1.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.25
    nz.inputs["Detail"].default_value = 6
    nz.inputs["Roughness"].default_value = 0.55
    nz.inputs["Distortion"].default_value = 1.5
    nt.links.new(mp.outputs[0], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.35
    cr.elements[0].color = (*srgb("#06384c"), 1)
    cr.elements[1].position = 0.7
    cr.elements[1].color = (*srgb("#bdf1ff"), 1)
    e = cr.elements.new(0.55)
    e.color = (*srgb("#2a8fae"), 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    cam = nt.nodes.new("ShaderNodeCameraData")
    dist = nt.nodes.new("ShaderNodeMapRange")
    dist.inputs["From Min"].default_value = 12
    dist.inputs["From Max"].default_value = 70
    dist.inputs["To Min"].default_value = 3.0
    dist.inputs["To Max"].default_value = 0.0
    nt.links.new(cam.outputs["View Distance"], dist.inputs["Value"])
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(dist.outputs["Result"], em.inputs["Strength"])
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs[0], o.inputs[0])
    return m


@shot
def ending():
    """Fin : on regarde vers la surface depuis les profondeurs, la coque du Mary Celeste en ombre chinoise."""
    world_flat("#02121a", 0.3)
    water_volume("#0f5f7c", 0.07, size=200, loc=(0, 0, -100), absorb="#011822", aniso=0.85)
    bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(surface_mat())
    make_mary(group("g", (3, 14, -0.15)))
    light("SUN", (0, 0, 30), 9.0, "#cdf3ff", target=(-2, 6, -10), size=1)
    random.seed(8)
    for k in range(5):
        jelly("je%d" % k, None, M["jelly_blue"] if k % 2 else M["jelly"],
              (random.uniform(-9, 9), random.uniform(4, 16), random.uniform(-11, -5)), random.uniform(0.25, 0.4))
    camera((0, -6, -13), (1.5, 14, -2), lens=24)
    setup_render(1920, 1080)
    render("ending")


def thumb(key, build, cam=((0, -12.5, 3.4), (0, 0, 1.5)), lens=42, extra=None, size=5.2):
    world_sky(horizon="#3a4a62", mid="#121a26", zenith="#060a10", below="#05080c", stars=False, strength=0.9)
    bpy.ops.mesh.primitive_plane_add(size=200)
    bpy.context.active_object.data.materials.append(M["floor"])
    ped = group("ped")
    pedestal(ped, ACCENT[key])
    obj = group("obj", (0, 0, 0.1))
    build(obj)
    fit(obj, size)
    if extra:
        extra()
    light("AREA", (-5, -6, 7), 1400, "#fff1e0", target=(0, 0, 1), size=5, spec=0.5)
    light("AREA", (6, 7, 6), 900, "#6aa8ff", target=(0, 0, 1.5), size=4, spec=0)
    light("AREA", (0, 0, 9), 300, "#ffffff", target=(0, 0, 0), size=6, spec=0)
    camera(cam[0], cam[1], lens=lens)
    setup_render(1280, 800, samples=48)   # 16:10, même format que les cartes du site
    render("thumb_" + key)


@shot
def thumbs():
    # même caméra, même taille d'objet pour les six : la grille de cartes du site reste alignée
    same = dict(cam=((6.2, -11.5, 5.4), (0, 0, 1.2)), lens=40, size=4.6)
    builds = {
        "mary": lambda g: make_mary(g),
        "bermuda": lambda g: (make_vortex(g, 3.6, 3.0), make_plane(g, (1.2, -0.8, 1.4), (0.5, 0.25, 1.1)),
                              [make_buoy(g, (math.cos(a) * 4.2, math.sin(a) * 4.2, -3.0), k) for k, a in enumerate((1.6, 3.7, 5.8))]),
        "bloop": lambda g: (make_hydrophone(g, (-2.5, 0, 0), 0.3), make_sound(g, (1.5, 0, 1.2), 7, 4.5, (math.radians(90), 0, 0.35))),
        "titanic": lambda g: make_titanic(g, debris=False),
        "nemo": lambda g: (make_station(g, (0, 0, 1), (5, 0, 20)), make_capsule(g, (-2.5, -2, 3.2), (20, 30, 0))),
        "mariana": lambda g: make_trieste(g, (0, 0, 1.6), (0, 0, 15), lamp=False),
    }
    for i, (key, build) in enumerate(builds.items()):
        if i:
            reset()
        # le Titanic est long et fin : un peu plus grand pour occuper le socle comme les autres
        thumb(key, build, **{**same, "size": 6.0} if key == "titanic" else same)


# ======================================================================= export GLB (site temps réel)
def export_dive():
    """Un calque par événement, sur son socle, pour la scène Three.js du site."""
    reset()
    layers = {
        "mary": (lambda g: make_mary(g), None),
        "bermuda": (lambda g: (make_vortex(g, 3.6, 3.0), make_plane(g, (1.2, -0.8, 1.4), (0.5, 0.25, 1.1)),
                               [make_buoy(g, (math.cos(a) * 4.2, math.sin(a) * 4.2, -3.0), k) for k, a in enumerate((1.6, 3.7, 5.8))]), 4.2),
        "bloop": (lambda g: (make_hydrophone(g, (-2.5, 0, 0), 0.3), make_sound(g, (1.5, 0, 1.2), 7, 4.5, (math.radians(90), 0, 0.35))), 5.2),
        "titanic": (lambda g: make_titanic(g, debris=False), 5.6),
        "nemo": (lambda g: (make_station(g, (0, 0, 1), (5, 0, 20)), make_capsule(g, (-2.5, -2, 3.2), (20, 30, 0))), 4.4),
        "mariana": (lambda g: make_trieste(g, (0, 0, 1.6), (0, 0, 15), lamp=False), 5.0),
    }
    for key, (build, size) in layers.items():
        root = group("layer_" + key)
        if size:
            pedestal(root, ACCENT[key], r=3.6)
        obj = group("obj_" + key, (0, 0, 0.1) if size else (0, 0, 0), root)
        build(obj)
        if size:
            fit(obj, size)
    jelly("jelly_tpl", None, M["jelly"], (0, 0, 0), 0.4)
    # glTF ne garde pas les textures procédurales : on revient aux couleurs de base
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                for sock in ("Base Color", "Roughness"):
                    for l in list(n.inputs[sock].links):
                        m.node_tree.links.remove(l)
    path = os.path.join(ROOT, "models", "dive.glb")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_apply=True, export_yup=True)
    print("EXPORTED", path)


# ======================================================================= main
if "--export" in ARGS:
    export_dive()
else:
    for name, fn in SHOTS.items():
        if ONLY and name not in ONLY:
            continue
        reset()
        fn()
print("ALL DONE")
