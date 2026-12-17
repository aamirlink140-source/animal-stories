"""Runs INSIDE Blender:  blender -b --python blender_scene.py -- timeline.json frames_dir
Builds cartoon 3D animals + colorful backgrounds from primitives (no downloads), animates, renders PNG frames."""
import bpy, sys, json, math, random, time, os

args = sys.argv[sys.argv.index("--") + 1:]
TL = json.load(open(args[0]))
OUT = args[1]
FPS = TL["fps"]
STEP = 2          # keyframe every 2 frames, Bezier-smoothed
SPACING = 100     # each scene is built at its own X offset; camera jumps between them
rng = random.Random(TL.get("seed", 1))
PI = math.pi
rad = math.radians


# ---------- helpers ----------
def srgb(h):
    h = h.lstrip("#")
    f = lambda c: ((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92
    return tuple(f(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))


_mats = {}


def mat(color, rough=0.6, emit=0.0):
    key = (color, rough, emit)
    if key in _mats:
        return _mats[key]
    c = srgb(color)
    m = bpy.data.materials.new("M")
    m.use_nodes = True
    n = m.node_tree.nodes
    if emit:
        for x in list(n):
            n.remove(x)
        e = n.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = (*c, 1)
        e.inputs["Strength"].default_value = emit
        o = n.new("ShaderNodeOutputMaterial")
        m.node_tree.links.new(e.outputs[0], o.inputs[0])
    else:
        b = n.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (*c, 1)
        b.inputs["Roughness"].default_value = rough
        for k in ("Specular IOR Level", "Specular"):
            if k in b.inputs:
                b.inputs[k].default_value = 0.2
    m.diffuse_color = (*c, 1)
    _mats[key] = m
    return m


def gradient_mat(bottom, top, p0=0.2, p1=0.7):
    m = bpy.data.materials.new("G")
    m.use_nodes = True
    nt = m.node_tree
    for x in list(nt.nodes):
        nt.nodes.remove(x)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    cr = nt.nodes.new("ShaderNodeValToRGB")
    em = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    cr.color_ramp.elements[0].position = p0
    cr.color_ramp.elements[0].color = (*srgb(bottom), 1)
    cr.color_ramp.elements[1].position = p1
    cr.color_ramp.elements[1].color = (*srgb(top), 1)
    L = nt.links.new
    L(tc.outputs["Generated"], sp.inputs[0]); L(sp.outputs["Y"], cr.inputs[0])
    L(cr.outputs["Color"], em.inputs["Color"]); L(em.outputs[0], out.inputs[0])
    m.diffuse_color = (*srgb(top), 1)
    return m


def prim(kind, loc=(0, 0, 0), scale=(1, 1, 1), color="#ffffff", rot=(0, 0, 0), parent=None, emit=0.0, rough=0.6):
    ops = bpy.ops.mesh
    if kind == "sphere": ops.primitive_uv_sphere_add(radius=1, segments=24, ring_count=12)
    elif kind == "cone": ops.primitive_cone_add(radius1=1, depth=2, vertices=20)
    elif kind == "cyl": ops.primitive_cylinder_add(radius=1, depth=2, vertices=20)
    elif kind == "cube": ops.primitive_cube_add(size=2)
    else: ops.primitive_plane_add(size=2)
    o = bpy.context.active_object
    o.data.materials.append(mat(color, rough, emit))
    if kind in ("sphere", "cone", "cyl"):
        for p in o.data.polygons:
            p.use_smooth = True
    o.scale, o.rotation_euler = scale, rot
    if parent:
        o.parent = parent
    o.location = loc
    return o


def empty(loc, parent=None):
    e = bpy.data.objects.new("E", None)
    bpy.context.collection.objects.link(e)
    e.parent = parent
    e.location = loc
    return e


def darker(h, k=0.75):
    h = h.lstrip("#")
    return "#" + "".join(f"{int(int(h[i:i+2], 16) * k):02x}" for i in (0, 2, 4))


def lerp(a, b, t): return a + (b - a) * t
def smooth(u): u = max(0, min(1, u)); return u * u * (3 - 2 * u)


# ---------- characters ----------
SP = {
    "fox":      dict(body="#F28C28", belly="#FFF1DC", size=1.0, ears="point", snout=1, tail="bushy", tip="#FFFFFF"),
    "bear":     dict(body="#8B5A2B", belly="#D9B38C", size=1.3, ears="round", snout=1, tail="stub"),
    "rabbit":   dict(body="#EDE6DB", belly="#FFFFFF", size=0.9, ears="long", snout=0, tail="stub"),
    "lion":     dict(body="#E8B04A", belly="#F6DFA6", size=1.3, ears="round", snout=1, tail="thin", mane="#A9601F"),
    "elephant": dict(body="#9AA7B8", belly="#B9C4D2", size=1.7, ears="big", snout=0, trunk=1, tail="thin"),
    "penguin":  dict(body="#2B2F3A", belly="#FFFFFF", size=1.0, ears=None, snout=0, beak="#FF9F1C", tail=None, upright=1, feet="#FF9F1C"),
    "frog":     dict(body="#58C75A", belly="#D8F5B0", size=0.8, ears=None, snout=0, tail=None, eyes_top=1),
    "duck":     dict(body="#FFD93B", belly="#FFE98A", size=0.9, ears=None, snout=0, beak="#FF8A1F", tail="stub", feet="#FF8A1F"),
}


def build_character(spec, bx):
    sp = SP.get(spec["species"], SP["fox"])
    s = sp["size"]
    up = sp.get("upright")
    P = lambda x, y, z: (x * s, y * s, z * s)
    S = lambda x, y, z: (x * s, y * s, z * s)
    root = empty((bx + spec["x"], spec.get("y", 0), 0))
    bz, brz = (0.95, 0.9) if up else (0.75, 0.62)
    body_scale = S(0.7, 0.62, brz)
    body = prim("sphere", P(0, 0, bz), body_scale, sp["body"], parent=root)
    belly_scale = S(0.5, 0.4, 0.7 if up else 0.5)
    belly = prim("sphere", P(0, -0.3, bz - 0.03), belly_scale, sp["belly"], parent=root)
    hp = empty(P(0, 0, bz + brz * 0.85), root)
    prim("sphere", P(0, -0.05, 0.3), S(0.5, 0.5, 0.5), sp["body"], parent=hp)
    # face
    if sp.get("eyes_top"):
        for sx in (-1, 1):
            prim("sphere", P(sx * 0.24, -0.25, 0.72), S(0.17, 0.17, 0.17), "#FFFFFF", parent=hp)
            prim("sphere", P(sx * 0.24, -0.4, 0.72), S(0.09, 0.09, 0.09), "#111111", parent=hp)
    else:
        for sx in (-1, 1):
            prim("sphere", P(sx * 0.2, -0.45, 0.38), S(0.13, 0.08, 0.15), "#FFFFFF", parent=hp)
            prim("sphere", P(sx * 0.2, -0.51, 0.38), S(0.07, 0.05, 0.08), "#111111", parent=hp)
    for sx in (-1, 1):
        prim("sphere", P(sx * 0.33, -0.43, 0.2), S(0.09, 0.04, 0.07), "#FF9EB5", parent=hp)
    if sp.get("snout"):
        prim("sphere", P(0, -0.5, 0.2), S(0.22, 0.2, 0.16), sp["belly"], parent=hp)
        prim("sphere", P(0, -0.68, 0.26), S(0.07, 0.06, 0.06), "#1a1a1a", parent=hp)
    elif sp.get("beak"):
        k = 0.2 if spec["species"] == "duck" else 0.14
        prim("cone", P(0, -0.56, 0.2), S(k, 0.14, 0.16), sp["beak"], rot=(PI / 2, 0, 0), parent=hp)
    elif not sp.get("eyes_top"):
        prim("sphere", P(0, -0.53, 0.25), S(0.05, 0.04, 0.04), "#FF7C9C", parent=hp)
    if sp.get("eyes_top"):
        prim("sphere", P(0, -0.5, 0.1), S(0.3, 0.05, 0.03), "#2E8B3A", parent=hp)  # wide smile
    e = sp.get("ears")
    for sx in (-1, 1):
        if e == "point":
            prim("cone", P(sx * 0.28, 0, 0.78), S(0.16, 0.1, 0.28), sp["body"], rot=(0, sx * 0.3, 0), parent=hp)
        elif e == "round":
            prim("sphere", P(sx * 0.33, 0, 0.72), S(0.17, 0.12, 0.17), sp["body"], parent=hp)
        elif e == "long":
            prim("sphere", P(sx * 0.15, 0, 1.0), S(0.1, 0.08, 0.42), sp["body"], rot=(0, sx * 0.15, 0), parent=hp)
            prim("sphere", P(sx * 0.15, -0.04, 1.0), S(0.05, 0.05, 0.32), "#FFB8C8", rot=(0, sx * 0.15, 0), parent=hp)
        elif e == "big":
            prim("sphere", P(sx * 0.62, 0.12, 0.35), S(0.32, 0.07, 0.42), sp["belly"], rot=(0, 0, sx * 0.35), parent=hp)
    if sp.get("trunk"):
        for i, (y, z, r) in enumerate([(-0.5, 0.1, 0.16), (-0.62, -0.12, 0.14), (-0.66, -0.32, 0.12), (-0.62, -0.5, 0.11)]):
            prim("sphere", P(0, y, z), S(r, r, r), sp["body"], parent=hp)
    if sp.get("mane"):
        prim("sphere", P(0, 0.1, 0.3), S(0.8, 0.45, 0.8), sp["mane"], parent=hp)
    # tail
    tp = empty(P(0, 0.55, 0.75), root)
    t = sp.get("tail")
    if t == "bushy":
        prim("sphere", P(0, 0.35, 0.1), S(0.2, 0.4, 0.2), sp["body"], parent=tp)
        prim("sphere", P(0, 0.72, 0.1), S(0.17, 0.2, 0.17), sp["tip"], parent=tp)
    elif t == "stub":
        prim("sphere", P(0, 0.1, 0), S(0.14, 0.14, 0.14), "#FFFFFF" if spec["species"] == "rabbit" else sp["body"], parent=tp)
    elif t == "thin":
        prim("cyl", P(0, 0.3, -0.1), S(0.05, 0.05, 0.3), sp["body"], rot=(PI / 2, 0, 0), parent=tp)
        prim("sphere", P(0, 0.62, -0.1), S(0.1, 0.1, 0.1), sp.get("mane", darker(sp["body"])), parent=tp)
    # feet
    fcol = sp.get("feet", darker(sp["body"], 0.8))
    fpos = [(-0.25, -0.2), (0.25, -0.2)] if up else [(-0.3, -0.2), (0.3, -0.2), (-0.3, 0.25), (0.3, 0.25)]
    feet = []
    for fx, fy in fpos:
        base = P(fx, fy, 0.1)
        feet.append((prim("sphere", base, S(0.2, 0.28, 0.11 if up else 0.13), fcol, parent=root), base))
    # arms
    arms = []
    for sx in (-1, 1):
        ap = empty(P(sx * 0.66, -0.1, bz + (0.3 if up else 0.15)), root)
        prim("sphere", P(sx * 0.08, 0, -0.25), S(0.14, 0.14, 0.28), sp["body"], parent=ap)
        arms.append(ap)
    return dict(root=root, body=body, belly=belly, hp=hp, tp=tp, feet=feet, arms=arms,
                bs=(body_scale, belly_scale), sp=sp)


def pose(act, t, dur, x0, x1, default_yaw):
    p = dict(x=x0, z=0.0, yaw=default_yaw, roll=0.0, bs=1.0, hx=0.0, hz=0.0, tail=0.0, al=0.0, ar=0.0,
             feet=None, swim=False)
    sin = math.sin
    w2 = 2 * PI
    d = 0 if x1 == x0 else (1 if x1 > x0 else -1)
    u = smooth(t / max(0.1, dur * 0.8))
    if act in ("walk", "hop", "swim"):
        p["x"] = lerp(x0, x1, u)
    w = min(1.0, 4 * u * (1 - u) * 1.3) if d else 0.0
    if act == "walk":
        ph = abs(p["x"] - x0) * w2 / 1.0
        yaw_t = d * rad(65) if d else default_yaw
        p["yaw"] = lerp(default_yaw, yaw_t, min(1, w * 2.5))
        p["z"] = abs(sin(ph)) * 0.12 * w + 0.02 * sin(w2 * 0.7 * t) * (1 - w)
        p["roll"] = rad(4) * sin(ph) * w
        p["hz"] = rad(6) * sin(ph) * w + rad(10) * sin(w2 * 0.35 * t) * (1 - w)
        p["hx"] = rad(4) * sin(w2 * 0.5 * t)
        p["tail"] = rad(25) * sin(w2 * 2 * t) * (0.4 + 0.6 * w)
        p["bs"] = 1 + 0.025 * sin(w2 * 0.7 * t) * (1 - w)
        p["feet"] = [(math.cos(ph + (0 if i in (0, 3) else PI)) * 0.15 * w,
                      max(0, sin(ph + (0 if i in (0, 3) else PI))) * 0.18 * w) for i in range(4)]
    elif act == "hop":
        ph = w2 * 1.1 * t
        p["z"] = max(0, sin(ph)) * 0.9
        p["bs"] = 1 + 0.1 * sin(ph)
        p["hx"] = -rad(8) * math.cos(ph)
        p["tail"] = rad(20) * sin(w2 * 2 * t)
        p["yaw"] = lerp(default_yaw, d * rad(60), min(1, w * 2.5)) if d else default_yaw
        p["al"], p["ar"] = 0.4 * max(0, sin(ph)), 0.4 * max(0, sin(ph))
    elif act == "dance":
        f = w2 * 1.0 * t
        p["yaw"] = default_yaw + rad(25) * sin(f)
        p["z"] = abs(sin(f)) * 0.15
        p["roll"] = rad(8) * sin(f)
        p["al"], p["ar"] = 1.0 + 0.9 * sin(f), 1.0 + 0.9 * sin(f + PI)
        p["hz"] = rad(12) * sin(f + 1)
        p["tail"] = rad(35) * sin(w2 * 3 * t)
        p["bs"] = 1 + 0.04 * sin(2 * f)
    elif act == "wave":
        p["z"] = 0.02 * sin(w2 * 0.7 * t)
        p["ar"] = 2.4 + 0.35 * sin(w2 * 2.2 * t)
        p["hz"] = rad(8) * sin(w2 * 0.8 * t)
        p["tail"] = rad(20) * sin(w2 * 1.5 * t)
        p["yaw"] = default_yaw * 0.4
    elif act == "swim":
        p["x"] = lerp(x0, x1, u) + 0.4 * sin(w2 * 0.25 * t)
        p["z"] = 0.6 + 0.25 * sin(w2 * 0.4 * t)
        p["yaw"] = d * rad(50) if d else default_yaw
        p["roll"] = rad(10) * sin(w2 * 0.4 * t + 1)
        p["al"] = p["ar"] = 0.9 + 0.5 * sin(w2 * 1.2 * t)
        p["tail"] = rad(30) * sin(w2 * 1.8 * t)
        p["feet"] = [(0.2 * sin(w2 * 1.5 * t + i * PI / 2), 0) for i in range(4)]
    else:  # idle
        p["z"] = 0.02 * sin(w2 * 0.7 * t)
        p["bs"] = 1 + 0.025 * sin(w2 * 0.7 * t)
        p["hz"] = rad(10) * sin(w2 * 0.35 * t)
        p["hx"] = rad(4) * sin(w2 * 0.5 * t)
        p["tail"] = rad(15) * sin(w2 * 1.1 * t)
    return p


def animate(ch, spec, bx, f0, f1):
    x0, x1 = bx + spec["x"], bx + spec.get("to", spec["x"])
    face = spec.get("facing")
    dyaw = {"left": -rad(35), "right": rad(35), "camera": 0}.get(face, max(-1, min(1, -spec["x"] / 8)) * rad(30))
    dur = (f1 - f0) / FPS
    frames = list(range(f0, f1, STEP)) + [f1]
    sy = spec.get("y", 0)
    for f in frames:
        t = (f - f0) / FPS
        p = pose(spec.get("action", "idle"), t, dur, x0, x1, dyaw)
        r = ch["root"]
        r.location = (p["x"], sy, p["z"]); r.rotation_euler = (0, p["roll"], p["yaw"])
        r.keyframe_insert("location", frame=f); r.keyframe_insert("rotation_euler", frame=f)
        ch["hp"].rotation_euler = (p["hx"], 0, p["hz"]); ch["hp"].keyframe_insert("rotation_euler", frame=f)
        ch["tp"].rotation_euler = (0, 0, p["tail"]); ch["tp"].keyframe_insert("rotation_euler", frame=f)
        ch["arms"][0].rotation_euler = (0, p["al"], 0); ch["arms"][1].rotation_euler = (0, -p["ar"], 0)
        for a in ch["arms"]:
            a.keyframe_insert("rotation_euler", frame=f)
        k = 1 / math.sqrt(p["bs"])
        for obj, bsc in zip((ch["body"], ch["belly"]), ch["bs"]):
            obj.scale = (bsc[0] * k, bsc[1] * k, bsc[2] * p["bs"]); obj.keyframe_insert("scale", frame=f)
        offs = p["feet"] or [(0, 0)] * len(ch["feet"])
        for (fo, base), (dy, dz) in zip(ch["feet"], offs):
            fo.location = (base[0], base[1] + dy, base[2] + dz); fo.keyframe_insert("location", frame=f)


# ---------- backgrounds ----------
def R(a, b): return rng.uniform(a, b)


def sky_ground(bx, sky_bottom, sky_top, ground, gz=0.0, sun="#FFF3A0", show_sun=True):
    sky = prim("plane", (bx, 50, 14), (50, 30, 1), "#ffffff", rot=(PI / 2, 0, 0))
    sky.data.materials.clear(); sky.data.materials.append(gradient_mat(sky_bottom, sky_top))
    prim("plane", (bx, 10, gz), (48, 42, 1), ground)
    if show_sun:
        prim("sphere", (bx + R(6, 12), 48, 12.5), (3.5, 3.5, 3.5), sun, emit=1.0)
    for _ in range(4):
        cx, cz = bx + R(-22, 22), R(9, 15)
        for dx, dz, r in [(0, 0, 2.2), (2.2, -0.3, 1.7), (-2.2, -0.4, 1.6)]:
            prim("sphere", (cx + dx, 46, cz + dz), (r * 1.4, r * 0.6, r * 0.8), "#FFFFFF", emit=1.0)


def hills(bx, cols):
    for _ in range(7):
        prim("sphere", (bx + R(-34, 34), R(22, 32), R(-1.5, -0.5)), (R(7, 13), 5, R(3, 5)), rng.choice(cols))


def tree(bx, x, y, h=1.0, col="#2E9E48"):
    prim("cyl", (bx + x, y, h), (0.28 * h, 0.28 * h, h), "#7B4B26")
    prim("cone", (bx + x, y, 2.9 * h), (1.3 * h, 1.3 * h, 1.5 * h), col)
    prim("cone", (bx + x, y, 3.9 * h), (1.0 * h, 1.0 * h, 1.2 * h), "#43B45B")


def flowers(bx, n=40, cols=("#FF6B9D", "#FFD93B", "#FFFFFF", "#B388FF")):
    for _ in range(n):
        x, y = bx + R(-16, 16), R(-6, 14)
        prim("cyl", (x, y, 0.2), (0.02, 0.02, 0.2), "#2E9E48")
        prim("sphere", (x, y, 0.45), (0.12, 0.12, 0.12), rng.choice(cols))


def bg_forest(bx):
    sky_ground(bx, "#CDEEFF", "#4FB0F5", "#6BCB5B"); hills(bx, ["#4CAF50", "#7BCF63", "#3E9B48"])
    for i in range(10):
        tree(bx, R(-18, 18), R(5, 18), R(0.8, 1.3), rng.choice(["#2E9E48", "#238A3C", "#3AAE55"]))
    flowers(bx)


def bg_savanna(bx):
    sky_ground(bx, "#FFE3A8", "#FF9E5E", "#E3C16F", sun="#FFD27A"); hills(bx, ["#D9A94E", "#C98F3F", "#E8C26A"])
    for i in range(6):
        x, y, h = bx + R(-18, 18), R(6, 18), R(0.9, 1.3)
        prim("cyl", (x, y, 1.2 * h), (0.2 * h, 0.2 * h, 1.2 * h), "#6B4A2B")
        prim("sphere", (x, y, 2.7 * h), (2.2 * h, 1.4 * h, 0.5 * h), "#5FA847")
    for _ in range(8):
        prim("sphere", (bx + R(-14, 14), R(3, 12), 0.2), (R(0.5, 1), 0.6, 0.4), "#A89F91")
    for _ in range(25):
        prim("cone", (bx + R(-16, 16), R(-4, 12), 0.3), (0.12, 0.12, 0.3), "#B5A33A")


def bg_ocean(bx):
    sky_ground(bx, "#5FD3F3", "#0B4F9C", "#F2D7A0", gz=-0.3, show_sun=False)
    for _ in range(20):
        prim("sphere", (bx + R(-16, 16), R(-4, 18), R(1, 9)), (0.15, 0.15, 0.15), "#E6F7FF", emit=0.8)
    for _ in range(9):
        x, y = bx + R(-16, 16), R(3, 16)
        prim("cyl", (x, y, 1.3), (0.12, 0.12, R(1, 2.2)), "#2FBF71")
    for _ in range(9):
        x, y = bx + R(-16, 16), R(2, 15)
        c = rng.choice(["#FF7BAC", "#FF9F43", "#B388FF"])
        prim("sphere", (x, y, 0.4), (0.5, 0.5, 0.7), c); prim("sphere", (x + 0.3, y, 0.8), (0.3, 0.3, 0.5), c)


def bg_arctic(bx):
    sky_ground(bx, "#D9EEFF", "#7FB5E8", "#F4FAFF", sun="#FFFFFF"); hills(bx, ["#E3F2FD", "#BBDEFB", "#CFE9FF"])
    for _ in range(7):
        prim("cone", (bx + R(-18, 18), R(6, 20), 1.8), (R(1, 2), R(1, 2), R(1.5, 3)), "#A5D8FF")
    for _ in range(40):
        prim("sphere", (bx + R(-14, 14), R(-5, 12), R(0.5, 6)), (0.06, 0.06, 0.06), "#FFFFFF", emit=1.0)


def bg_jungle(bx):
    sky_ground(bx, "#A8EBC0", "#2E8B57", "#3FA34D", sun="#FFF8B0"); hills(bx, ["#2E7D32", "#388E3C", "#1B5E20"])
    for _ in range(9):
        x, y = bx + R(-18, 18), R(5, 18)
        prim("cyl", (x, y, 3), (0.45, 0.45, 3), "#6D4C2E")
        for k in range(4):
            prim("sphere", (x + R(-1.5, 1.5), y + R(-1, 1), 6 + R(0, 1)), (2, 0.5, 0.35), rng.choice(["#2FBF4A", "#1E9E3A"]), rot=(0, R(-.4, .4), R(0, PI)))
    flowers(bx, 30, ("#FF3D3D", "#FFB300", "#FF6B9D"))


def bg_farm(bx):
    sky_ground(bx, "#CDEEFF", "#4FB0F5", "#8ED081"); hills(bx, ["#7CCB6B", "#6BBF5B"])
    prim("cube", (bx + 9, 12, 2.2), (3.2, 2.5, 2.2), "#D93B3B")
    prim("cube", (bx + 9, 9.4, 1.3), (1.0, 0.1, 1.3), "#FFFFFF")
    prim("cube", (bx + 9, 12, 4.6), (3.4, 2.7, 0.35), "#7A2B2B")
    for i in range(14):
        prim("cube", (bx - 14 + i * 2, 7, 0.6), (0.1, 0.1, 0.6), "#C9A66B")
    prim("cube", (bx, 7, 0.9), (14, 0.06, 0.1), "#C9A66B"); prim("cube", (bx, 7, 0.4), (14, 0.06, 0.1), "#C9A66B")
    for x in (-8, 6):
        prim("cyl", (bx + x, 9, 0.8), (1.1, 1.1, 0.8), "#F2C94C")
    flowers(bx, 25)


BG = dict(forest=bg_forest, savanna=bg_savanna, ocean=bg_ocean, arctic=bg_arctic, jungle=bg_jungle, farm=bg_farm)


# ---------- scene setup ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 1, TL["total_frames"]
sc.render.resolution_x, sc.render.resolution_y = TL["width"], TL["height"]
sc.render.resolution_percentage = TL.get("scale", 100)
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
sc.render.filepath = os.path.join(OUT, "frame_#####")
sc.render.use_overwrite = False  # lets an interrupted render resume
sc.view_settings.view_transform = "Standard"  # keep cartoon colors vivid

eng, samples = TL.get("engine", "eevee"), TL.get("samples", 16)
if eng == "cycles":
    sc.render.engine = "CYCLES"; sc.cycles.samples = samples; sc.cycles.use_denoising = True
elif eng == "workbench":
    sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "MATERIAL"; sc.display.render_aa = "8"
else:
    for name in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = name; break
        except TypeError:
            continue
    try: sc.eevee.taa_render_samples = samples
    except Exception: pass

w = bpy.data.worlds.new("W"); w.use_nodes = True
bgn = w.node_tree.nodes["Background"]
bgn.inputs[0].default_value = (0.75, 0.85, 1.0, 1); bgn.inputs[1].default_value = 0.9
sc.world = w
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 3.0; sun.data.angle = rad(8)
sun.rotation_euler = (rad(40), 0, rad(-25))
bpy.context.collection.objects.link(sun)

cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
cam.data.lens = 35
bpy.context.collection.objects.link(cam); sc.camera = cam
CAM_Y0, CAM_Y1, CAM_Z = -13.0, -11.8, 2.6
cam.rotation_euler = (rad(90) - math.atan2(CAM_Z - 1.5, 13), 0, 0)

t0 = time.time()
ends = []
for s in TL["scenes"]:
    bx = s["index"] * SPACING
    BG.get(s["background"], bg_forest)(bx)
    for c in s["characters"]:
        animate(build_character(c, bx), c, bx, s["start_frame"], s["end_frame"])
    cam.location = (bx, CAM_Y0, CAM_Z); cam.keyframe_insert("location", frame=s["start_frame"])
    cam.location = (bx, CAM_Y1, CAM_Z); cam.keyframe_insert("location", frame=s["end_frame"])
    ends.append(s["end_frame"])
for fc in cam.animation_data.action.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = "CONSTANT" if int(kp.co.x) in ends else "LINEAR"
print(f"[scene] built in {time.time() - t0:.1f}s, objects={len(bpy.data.objects)}")

only = os.environ.get("RENDER_ONLY_FRAMES")  # quick test: "1,40,90"
t1 = time.time()
if only:
    for fr in [int(x) for x in only.split(",")]:
        sc.frame_set(fr); bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)
json.dump(dict(objects=len(bpy.data.objects), build_sec=round(t1 - t0, 1), render_sec=round(time.time() - t1, 1),
               blender=bpy.app.version_string, engine=sc.render.engine),
          open(os.path.join(OUT, "..", "blender_stats.json"), "w"))