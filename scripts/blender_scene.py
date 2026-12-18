
"""Animal Stories - Animal Village 3D Scene Builder
Runs inside Blender:
blender -b --python blender_scene.py -- timeline.json frames_dir

Creates original cartoon animal characters and detailed village environments.
No external models, downloads, paid APIs, or background music.
"""

import bpy
import sys
import json
import math
import random
import time
import os

# --------------------------------------------------
# INPUTS AND SETTINGS
# --------------------------------------------------

args = sys.argv[sys.argv.index("--") + 1:]
TL = json.load(open(args[0], encoding="utf-8"))
OUT = args[1]
os.makedirs(OUT, exist_ok=True)

FPS = int(TL["fps"])
STEP = 2
SPACING = 100
PI = math.pi
rad = math.radians
rng = random.Random(TL.get("seed", 1))

_mats = {}


# --------------------------------------------------
# MATERIALS AND OBJECT HELPERS
# --------------------------------------------------

def srgb(h):
    h = h.lstrip("#")
    def convert(v):
        v = int(v, 16) / 255
        return ((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92
    return tuple(convert(h[i:i + 2]) for i in (0, 2, 4))


def mat(color, rough=0.7, emit=0):
    key = (color, rough, emit)
    if key in _mats:
        return _mats[key]

    m = bpy.data.materials.new("VillageMaterial_" + str(len(_mats)))
    m.diffuse_color = (*srgb(color), 1)
    m.use_nodes = True
    nodes = m.node_tree.nodes

    if emit:
        nodes.clear()
        emission = nodes.new("ShaderNodeEmission")
        emission.inputs["Color"].default_value = (*srgb(color), 1)
        emission.inputs["Strength"].default_value = emit
        output = nodes.new("ShaderNodeOutputMaterial")
        m.node_tree.links.new(emission.outputs[0], output.inputs["Surface"])
    else:
        shader = nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = (*srgb(color), 1)
        shader.inputs["Roughness"].default_value = rough

    _mats[key] = m
    return m


def prim(kind, loc=(0, 0, 0), scale=(1, 1, 1),
         color="#FFFFFF", rot=(0, 0, 0), parent=None,
         emit=0, rough=0.7):

    if kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=20, ring_count=12, radius=1, location=loc)
    elif kind == "cube":
        bpy.ops.mesh.primitive_cube_add(size=2, location=loc)
    elif kind == "cyl":
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=16, radius=1, depth=2, location=loc)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(
            vertices=16, radius1=1, depth=2, location=loc)
    elif kind == "plane":
        bpy.ops.mesh.primitive_plane_add(size=2, location=loc)
    else:
        raise ValueError("Unknown primitive: " + kind)

    obj = bpy.context.object
    obj.name = kind.capitalize()
    obj.data.materials.append(mat(color, rough, emit))
    obj.scale = scale
    obj.rotation_euler = rot

    if kind in ("sphere", "cyl", "cone"):
        for polygon in obj.data.polygons:
            polygon.use_smooth = True

    if parent:
        obj.parent = parent
        obj.location = loc

    return obj


def empty(loc=(0, 0, 0), parent=None):
    obj = bpy.data.objects.new("AnimationRoot", None)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    if parent:
        obj.parent = parent
    return obj


def darker(h, factor=0.75):
    h = h.lstrip("#")
    return "#" + "".join(
        f"{int(int(h[i:i + 2], 16) * factor):02x}"
        for i in (0, 2, 4)
    )


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = max(0, min(1, t))
    return t * t * (3 - 2 * t)


def box(bx, x, y, z, sx, sy, sz, color, rot=0):
    return prim(
        "cube",
        (bx + x, y, z),
        (sx, sy, sz),
        color,
        (0, 0, rot)
    )


# --------------------------------------------------
# ANIMAL SPECIES
# --------------------------------------------------

SP = {
    "fox": dict(body="#F28C28", belly="#FFF1DC", size=1.0,
                ears="point", snout=1, tail="bushy", tip="#FFFFFF"),
    "bear": dict(body="#8B5A2B", belly="#D9B38C", size=1.3,
                 ears="round", snout=1, tail="stub"),
    "rabbit": dict(body="#EDE6DB", belly="#FFFFFF", size=0.9,
                   ears="long", snout=0, tail="stub"),
    "lion": dict(body="#E8B04A", belly="#F6DFA6", size=1.3,
                 ears="round", snout=1, tail="thin", mane="#A9601F"),
    "elephant": dict(body="#9AA7B8", belly="#B9C4D2", size=1.7,
                     ears="big", snout=0, trunk=1, tail="thin"),
    "penguin": dict(body="#2B2F3A", belly="#FFFFFF", size=1.0,
                    ears=None, snout=0, beak="#FF9F1C",
                    tail=None, upright=1, feet="#FF9F1C"),
    "frog": dict(body="#58C75A", belly="#D8F5B0", size=0.8,
                 ears=None, snout=0, tail=None, eyes_top=1),
    "duck": dict(body="#FFD93B", belly="#FFE98A", size=0.9,
                 ears=None, snout=0, beak="#FF8A1F",
                 tail="stub", feet="#FF8A1F")
}


# --------------------------------------------------
# CHARACTER MODEL BUILDER
# --------------------------------------------------

def build_character(spec, bx):
    species = spec.get("species", "fox")
    sp = SP.get(species, SP["fox"])
    size = sp["size"]

    P = lambda x, y, z: (x * size, y * size, z * size)
    root = empty((bx + spec["x"], spec.get("y", -1.5), 0))

    upright = sp.get("upright")
    body_z = 0.95 if upright else 0.75
    body_height = 0.9 if upright else 0.62

    body_scale = P(0.7, 0.62, body_height)
    belly_scale = P(0.5, 0.4, 0.55)

    body = prim("sphere", P(0, 0, body_z), body_scale,
                sp["body"], parent=root)

    belly = prim("sphere", P(0, -0.3, body_z),
                 belly_scale, sp["belly"], parent=root)

    head = empty(P(0, 0, body_z + body_height * 0.85), root)

    prim("sphere", P(0, -0.05, 0.3),
         P(0.5, 0.5, 0.5), sp["body"], parent=head)

    # Eyes
    for sx in (-1, 1):
        eye_z = 0.72 if sp.get("eyes_top") else 0.38
        eye_y = -0.25 if sp.get("eyes_top") else -0.45

        prim("sphere", P(sx * 0.2, eye_y, eye_z),
             P(0.13, 0.08, 0.15), "#FFFFFF", parent=head)

        prim("sphere", P(sx * 0.2, eye_y - 0.06, eye_z),
             P(0.07, 0.05, 0.08), "#171717", parent=head)

        prim("sphere", P(sx * 0.33, -0.43, 0.2),
             P(0.09, 0.04, 0.07), "#FF9EB5", parent=head)

    # Muzzle and beak
    if sp.get("snout"):
        prim("sphere", P(0, -0.5, 0.2),
             P(0.22, 0.2, 0.16), sp["belly"], parent=head)
        prim("sphere", P(0, -0.68, 0.26),
             P(0.07, 0.06, 0.06), "#222222", parent=head)

    elif sp.get("beak"):
        k = 0.2 if species == "duck" else 0.14
        prim("cone", P(0, -0.56, 0.2),
             P(k, 0.14, 0.16), sp["beak"],
             rot=(PI / 2, 0, 0), parent=head)

    elif not sp.get("eyes_top"):
        prim("sphere", P(0, -0.53, 0.25),
             P(0.05, 0.04, 0.04), "#FF7C9C", parent=head)

    # Ears
    ear = sp.get("ears")

    for sx in (-1, 1):
        if ear == "point":
            prim("cone", P(sx * 0.28, 0, 0.78),
                 P(0.16, 0.1, 0.28), sp["body"],
                 rot=(0, sx * 0.3, 0), parent=head)

        elif ear == "round":
            prim("sphere", P(sx * 0.33, 0, 0.72),
                 P(0.17, 0.12, 0.17), sp["body"], parent=head)

        elif ear == "long":
            prim("sphere", P(sx * 0.15, 0, 1.0),
                 P(0.1, 0.08, 0.42), sp["body"], parent=head)

            prim("sphere", P(sx * 0.15, -0.04, 1.0),
                 P(0.05, 0.05, 0.32), "#FFB8C8", parent=head)

        elif ear == "big":
            prim("sphere", P(sx * 0.62, 0.12, 0.35),
                 P(0.32, 0.07, 0.42),
                 sp["belly"], rot=(0, 0, sx * 0.35), parent=head)

    # Elephant trunk
    if sp.get("trunk"):
        for y, z, r in [
            (-0.5, 0.1, 0.16),
            (-0.62, -0.12, 0.14),
            (-0.66, -0.32, 0.12),
            (-0.62, -0.5, 0.11)
        ]:
            prim("sphere", P(0, y, z), P(r, r, r),
                 sp["body"], parent=head)

    # Lion mane
    if sp.get("mane"):
        prim("sphere", P(0, 0.1, 0.3),
             P(0.8, 0.45, 0.8), sp["mane"], parent=head)

    # Tail
    tail_root = empty(P(0, 0.55, 0.75), root)
    tail_type = sp.get("tail")

    if tail_type == "bushy":
        prim("sphere", P(0, 0.35, 0.1),
             P(0.2, 0.4, 0.2), sp["body"], parent=tail_root)
        prim("sphere", P(0, 0.72, 0.1),
             P(0.17, 0.2, 0.17), sp["tip"], parent=tail_root)

    elif tail_type == "stub":
        prim("sphere", P(0, 0.1, 0),
             P(0.14, 0.14, 0.14),
             "#FFFFFF" if species == "rabbit" else sp["body"],
             parent=tail_root)

    elif tail_type == "thin":
        prim("cyl", P(0, 0.3, -0.1),
             P(0.05, 0.05, 0.3), sp["body"],
             rot=(PI / 2, 0, 0), parent=tail_root)

    # Feet
    foot_color = sp.get("feet", darker(sp["body"]))
    foot_positions = (
        [(-0.25, -0.2), (0.25, -0.2)]
        if upright else
        [(-0.3, -0.2), (0.3, -0.2),
         (-0.3, 0.25), (0.3, 0.25)]
    )

    feet = []

    for fx, fy in foot_positions:
        base = P(fx, fy, 0.1)
        foot = prim("sphere", base,
                    P(0.2, 0.28, 0.11 if upright else 0.13),
                    foot_color, parent=root)
        feet.append((foot, base))

    # Arms
    arms = []

    for sx in (-1, 1):
        arm = empty(P(sx * 0.66, -0.1,
                      body_z + (0.3 if upright else 0.15)), root)
        prim("sphere", P(sx * 0.08, 0, -0.25),
             P(0.14, 0.14, 0.28), sp["body"], parent=arm)
        arms.append(arm)

    return {
        "root": root,
        "body": body,
        "belly": belly,
        "head": head,
        "tail": tail_root,
        "feet": feet,
        "arms": arms,
        "body_scale": body_scale,
        "belly_scale": belly_scale
    }


# --------------------------------------------------
# ANIMATION
# --------------------------------------------------

def pose(action, t, duration, x0, x1, default_yaw):
    p = {
        "x": x0, "z": 0, "yaw": default_yaw,
        "roll": 0, "bs": 1, "hx": 0, "hz": 0,
        "tail": 0, "al": 0, "ar": 0,
        "feet": None
    }

    w2 = 2 * PI
    direction = 0 if x1 == x0 else (1 if x1 > x0 else -1)
    u = smooth(t / max(0.1, duration * 0.8))

    if action in ("walk", "hop", "swim"):
        p["x"] = lerp(x0, x1, u)

    movement = min(1, 4 * u * (1 - u) * 1.3) if direction else 0

    if action == "walk":
        phase = abs(p["x"] - x0) * w2
        p["yaw"] = lerp(default_yaw, direction * rad(65),
                        min(1, movement * 2.5))
        p["z"] = abs(math.sin(phase)) * 0.12 * movement
        p["roll"] = rad(4) * math.sin(phase) * movement
        p["hz"] = rad(6) * math.sin(phase) * movement
        p["tail"] = rad(25) * math.sin(w2 * 2 * t)
        p["bs"] = 1 + 0.025 * math.sin(w2 * 0.7 * t)

        p["feet"] = [
            (math.cos(phase + (0 if i in (0, 3) else PI))
             * 0.15 * movement,
             max(0, math.sin(phase + (0 if i in (0, 3) else PI)))
             * 0.18 * movement)
            for i in range(4)
        ]

    elif action == "hop":
        phase = w2 * 1.1 * t
        p["z"] = max(0, math.sin(phase)) * 0.9
        p["bs"] = 1 + 0.1 * math.sin(phase)
        p["hx"] = -rad(8) * math.cos(phase)
        p["tail"] = rad(20) * math.sin(w2 * 2 * t)
        p["al"] = p["ar"] = 0.4 * max(0, math.sin(phase))

    elif action == "dance":
        phase = w2 * t
        p["yaw"] = default_yaw + rad(25) * math.sin(phase)
        p["z"] = abs(math.sin(phase)) * 0.15
        p["roll"] = rad(8) * math.sin(phase)
        p["al"] = 1 + 0.9 * math.sin(phase)
        p["ar"] = 1 + 0.9 * math.sin(phase + PI)
        p["tail"] = rad(35) * math.sin(w2 * 3 * t)

    elif action == "wave":
        p["ar"] = 2.4 + 0.35 * math.sin(w2 * 2.2 * t)
        p["hz"] = rad(8) * math.sin(w2 * 0.8 * t)

    elif action == "swim":
        p["x"] += 0.4 * math.sin(w2 * 0.25 * t)
        p["z"] = 0.6 + 0.25 * math.sin(w2 * 0.4 * t)
        p["yaw"] = direction * rad(50) if direction else default_yaw
        p["roll"] = rad(10) * math.sin(w2 * 0.4 * t)
        p["al"] = p["ar"] = 0.9 + 0.5 * math.sin(w2 * 1.2 * t)
        p["tail"] = rad(30) * math.sin(w2 * 1.8 * t)

    else:
        p["z"] = 0.02 * math.sin(w2 * 0.7 * t)
        p["bs"] = 1 + 0.025 * math.sin(w2 * 0.7 * t)
        p["hz"] = rad(10) * math.sin(w2 * 0.35 * t)
        p["hx"] = rad(4) * math.sin(w2 * 0.5 * t)
        p["tail"] = rad(15) * math.sin(w2 * 1.1 * t)

    return p


def animate(character, spec, bx, frame_start, frame_end):
    x0 = bx + spec["x"]
    x1 = bx + spec.get("to", spec["x"])

    facing = spec.get("facing")
    default_yaw = {
        "left": -rad(35),
        "right": rad(35),
        "camera": 0
    }.get(facing, 0)

    duration = (frame_end - frame_start) / FPS
    frames = list(range(frame_start, frame_end, STEP)) + [frame_end]

    for frame in frames:
        t = (frame - frame_start) / FPS
        p = pose(spec.get("action", "idle"),
                 t, duration, x0, x1, default_yaw)

        root = character["root"]
        root.location = (
            p["x"],
            spec.get("y", -1.5),
            p["z"]
        )
        root.rotation_euler = (0, p["roll"], p["yaw"])
        root.keyframe_insert("location", frame=frame)
        root.keyframe_insert("rotation_euler", frame=frame)

        head = character["head"]
        head.rotation_euler = (p["hx"], 0, p["hz"])
        head.keyframe_insert("rotation_euler", frame=frame)

        tail = character["tail"]
        tail.rotation_euler = (0, 0, p["tail"])
        tail.keyframe_insert("rotation_euler", frame=frame)

        character["arms"][0].rotation_euler = (0, p["al"], 0)
        character["arms"][1].rotation_euler = (0, -p["ar"], 0)

        for arm in character["arms"]:
            arm.keyframe_insert("rotation_euler", frame=frame)

        factor = 1 / math.sqrt(p["bs"])

        for obj, base_scale in zip(
            (character["body"], character["belly"]),
            (character["body_scale"], character["belly_scale"])
        ):
            obj.scale = (
                base_scale[0] * factor,
                base_scale[1] * factor,
                base_scale[2] * p["bs"]
            )
            obj.keyframe_insert("scale", frame=frame)

        offsets = p["feet"] or [(0, 0)] * len(character["feet"])

        for (foot, base), (dy, dz) in zip(character["feet"], offsets):
            foot.location = (
                base[0],
                base[1] + dy,
                base[2] + dz
            )
            foot.keyframe_insert("location", frame=frame)


# --------------------------------------------------
# VILLAGE ENVIRONMENT
# --------------------------------------------------

def R(a, b):
    return rng.uniform(a, b)


def tree(bx, x, y, height=1, color="#319B4B"):
    prim("cyl", (bx + x, y, height),
         (0.22 * height, 0.22 * height, height),
         "#80502D")

    prim("sphere", (bx + x, y, height * 2.5),
         (height * 1.3, height * 1.1, height * 1.1),
         color)

    prim("sphere", (bx + x + 0.5 * height, y,
                    height * 3),
         (height * 0.8, height * 0.8, height * 0.8),
         "#43B65B")


def flower(bx, x, y, color):
    prim("cyl", (bx + x, y, 0.18),
         (0.025, 0.025, 0.18), "#319447")
    prim("sphere", (bx + x, y, 0.4),
         (0.13, 0.13, 0.13), color)


def build_house(bx, x, y, wall_color, roof_color,
                width=2.6, height=2.4, label=None):
    # Main walls
    box(bx, x, y, height, width, 1.1, height, wall_color)

    # Roof
    box(bx, x, y, height * 2 + 0.25,
        width + 0.35, 1.35, 0.25, roof_color)

    # Front door
    box(bx, x, y - 1.12, 0.95,
        0.42, 0.08, 0.95, "#70452D")

    # Door handle
    prim("sphere", (bx + x + 0.25, y - 1.22, 0.95),
         (0.055, 0.04, 0.055), "#FFD45C")

    # Windows
    for wx in (-0.75, 0.75):
        box(bx, x + wx, y - 1.15, height + 0.15,
            0.42, 0.08, 0.48, "#A9E7FF")
        box(bx, x + wx, y - 1.23, height + 0.15,
            0.045, 0.04, 0.55, "#FFFFFF")
        box(bx, x + wx, y - 1.23, height + 0.15,
            0.48, 0.04, 0.045, "#FFFFFF")

    # Chimney
    box(bx, x + width * 0.55, y + 0.2,
        height * 2 + 0.8, 0.28, 0.3, 0.55, "#9B5942")

    if label:
        box(bx, x, y - 1.3, height * 2 + 0.95,
            0.85, 0.06, 0.22, "#FFF1C6")


def build_shop(bx, x, y, wall, roof, sign):
    build_house(bx, x, y, wall, roof, 2.2, 2.1)

    # Awning
    box(bx, x, y - 1.5, 2.5, 2.5, 0.45, 0.15, "#F5D66B")

    # Shop counter
    box(bx, x, y - 1.65, 0.65, 1.8, 0.35, 0.35, "#98623C")

    # Display items
    for i, color in enumerate(
        ("#E84B3C", "#F6BD45", "#63B86A", "#68B9E8")
    ):
        prim("sphere", (bx + x - 0.6 + i * 0.4,
                        y - 1.9, 1.1),
             (0.15, 0.15, 0.15), color)

    box(bx, x, y - 1.5, 3.05, 1.1, 0.08, 0.22, "#FFF0C0")


def lamp(bx, x, y):
    prim("cyl", (bx + x, y, 1.7),
         (0.07, 0.07, 1.7), "#494949")
    prim("sphere", (bx + x, y, 3.5),
         (0.25, 0.25, 0.25), "#FFEBA1", emit=0.4)


def bench(bx, x, y):
    box(bx, x, y, 0.65, 1.0, 0.25, 0.12, "#955C32")
    box(bx, x, y, 0.95, 1.0, 0.1, 0.35, "#955C32")


def fence(bx, x1, x2, y):
    count = int((x2 - x1) / 1.0)

    for i in range(count + 1):
        x = x1 + i
        box(bx, x, y, 0.55, 0.06, 0.08, 0.55, "#B88B58")

    box(bx, (x1 + x2) / 2, y, 0.8,
        (x2 - x1) / 2, 0.07, 0.07, "#B88B58")


def village_background(bx, seed=1):
    # Grass and distant scenery
    prim("plane", (bx, 8, -0.2), (48, 35, 1), "#79C86B")

    for i in range(8):
        x = -23 + i * 6.5
        prim("sphere", (bx + x, 22, 1.0),
             (5, 3, 2.5), rng.choice(
                 ["#78B968", "#8BCB72", "#5FA65C"]
             ))

    # Sky backdrop
    sky = prim("plane", (bx, 40, 13),
               (45, 24, 1), "#77C8F4",
               rot=(PI / 2, 0, 0))

    # Sun
    prim("sphere", (bx + 17, 24, 13),
         (2, 2, 2), "#FFE99A", emit=0.7)

    # Clouds
    for x, y, z in [(-15, 28, 12), (0, 31, 14), (12, 30, 11)]:
        for dx, dz, size in [
            (0, 0, 1.2), (1.3, 0.2, 0.9), (-1.2, 0.1, 0.8)
        ]:
            prim("sphere", (bx + x + dx, y, z + dz),
                 (size * 1.5, 0.55, size * 0.65),
                 "#FFFFFF")

    # Main village road
    box(bx, 0, 1.0, 0.015, 24, 3.2, 0.04, "#B6A18A")

    # Pavements
    box(bx, 0, -1.0, 0.07, 24, 0.5, 0.07, "#D8C6A9")

    # Village square
    box(bx, 0, 5, 0.05, 8, 3, 0.08, "#C9B89A")

    # Decorative central fountain
    prim("cyl", (bx, 5, 0.35),
         (1.2, 1.2, 0.35), "#9BBBC8")

    prim("cyl", (bx, 5, 0.75),
         (0.55, 0.55, 0.45), "#72BBD1")

    prim("sphere", (bx, 5, 1.25),
         (0.22, 0.22, 0.22), "#8FE4F4")

    # Homes
    build_house(bx, -15, 8, "#F3C58D", "#A94C42", 2.5, 2.2)
    build_house(bx, -9, 9, "#A8D9F2", "#3F719D", 2.5, 2.2)
    build_house(bx, 10, 9, "#F0B5BD", "#9E4B56", 2.5, 2.2)
    build_house(bx, 16, 8, "#E5D18B", "#80573E", 2.5, 2.2)

    # Village shops
    build_shop(bx, -5, 10, "#F6D28A", "#B85C43", "BAKERY")
    build_shop(bx, 5, 10, "#B9DFA4", "#51875A", "MARKET")

    # School
    build_house(bx, -18, 16, "#E8C0A0", "#B65B43", 3.0, 2.4)
    box(bx, -18, 14.7, 5.5, 1.4, 0.08, 0.25, "#FFF1C5")

    # Hospital
    build_house(bx, 19, 16, "#D6E8ED", "#5D8795", 3.0, 2.4)
    box(bx, 19, 14.7, 5.5, 0.3, 0.08, 0.9, "#FFFFFF")
    box(bx, 19, 14.7, 5.5, 0.9, 0.08, 0.3, "#FFFFFF")

    # Trees and gardens
    for x, y in [
        (-22, 4), (-19, 1), (-13, 14), (-7, 18),
        (8, 18), (13, 4), (21, 5), (23, 15)
    ]:
        tree(bx, x, y, R(0.8, 1.3))

    flower_colors = ["#FF6B9D", "#FFD93B", "#FFFFFF", "#B388FF"]

    for _ in range(45):
        x = R(-22, 22)
        y = R(1, 17)
        flower(bx, x, y, rng.choice(flower_colors))

    # Street lamps
    for x in (-11, -2, 8, 15):
        lamp(bx, x, 0.1)

    # Benches
    bench(bx, -4, 5)
    bench(bx, 4, 5)

    # Small garden fences
    fence(bx, -22, -17, 2)
    fence(bx, 17, 22, 2)

    # Background forest trees
    for x in range(-25, 27, 5):
        tree(bx, x, 24, R(1.0, 1.6),
             rng.choice(["#258747", "#379A50", "#4BAA58"]))


# --------------------------------------------------
# OTHER LOCATIONS
# --------------------------------------------------

def bg_forest(bx):
    village_background(bx)
    for x in (-18, -12, 12, 18):
        tree(bx, x, 5, 1.5)


def bg_farm(bx):
    village_background(bx)

    # Farm fields
    for i in range(5):
        box(bx, -18 + i * 1.5, 19, 0.05,
            0.3, 5, 0.06, "#9DAD43")

    # Hay bales
    for x in (-16, -12, 14):
        prim("cyl", (bx + x, 19, 0.55),
             (0.6, 0.6, 0.55), "#E6BD4C")


def bg_savanna(bx):
    village_background(bx)
    for x in (-20, -12, 14, 21):
        tree(bx, x, 18, 1.8, "#75A943")


def bg_jungle(bx):
    village_background(bx)
    for x in range(-23, 25, 5):
        tree(bx, x, 19, 2.0, "#268744")


def bg_ocean(bx):
    village_background(bx)

    # River at the edge of the village
    box(bx, 0, 21, 0.02, 22, 3, 0.03, "#43BCE4")

    for x in range(-18, 20, 4):
        prim("sphere", (bx + x, 21, 0.3),
             (0.35, 0.12, 0.12), "#D8F7FF")


def bg_arctic(bx):
    village_background(bx)

    for x in (-18, -10, 10, 18):
        prim("cone", (bx + x, 20, 2),
             (2, 2, 3), "#D9F0FF")


BG = {
    "village": village_background,
    "animal_village": village_background,
    "forest": bg_forest,
    "farm": bg_farm,
    "savanna": bg_savanna,
    "jungle": bg_jungle,
    "ocean": bg_ocean,
    "arctic": bg_arctic
}


# --------------------------------------------------
# BLENDER SCENE SETUP
# --------------------------------------------------

bpy.ops.wm.read_factory_settings(use_empty=True)

scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start = 1
scene.frame_end = TL["total_frames"]

scene.render.resolution_x = TL["width"]
scene.render.resolution_y = TL["height"]
scene.render.resolution_percentage = TL.get("scale", 100)

scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.filepath = os.path.join(OUT, "frame_#####")
scene.render.use_overwrite = True

scene.view_settings.view_transform = "Standard"

engine = TL.get("engine", "eevee")
samples = TL.get("samples", 8)

if engine == "cycles":
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True

elif engine == "workbench":
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"

else:
    for name in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = name
            break
        except Exception:
            continue

    try:
        scene.eevee.taa_render_samples = samples
    except Exception:
        pass


# --------------------------------------------------
# LIGHTING AND WORLD
# --------------------------------------------------

world = bpy.data.worlds.new("AnimalVillageWorld")
world.use_nodes = True

background = world.node_tree.nodes.get("Background")
background.inputs[0].default_value = (0.65, 0.82, 1.0, 1)
background.inputs[1].default_value = 0.8

scene.world = world

sun_data = bpy.data.lights.new("VillageSun", "SUN")
sun = bpy.data.objects.new("VillageSun", sun_data)
scene.collection.objects.link(sun)

sun_data.energy = 2.0
sun_data.angle = rad(12)
sun.rotation_euler = (rad(35), 0, rad(-25))


# --------------------------------------------------
# CAMERA
# --------------------------------------------------

camera_data = bpy.data.cameras.new("VillageCamera")
camera = bpy.data.objects.new("VillageCamera", camera_data)
scene.collection.objects.link(camera)

camera.data.lens = 42
scene.camera = camera

CAM_Y = -14
CAM_Z = 3.0

camera.rotation_euler = (
    rad(90) - math.atan2(CAM_Z - 1.5, 14),
    0,
    0
)


# --------------------------------------------------
# BUILD ALL TIMELINE SCENES
# --------------------------------------------------

build_start = time.time()
scene_ends = []

for timeline_scene in TL["scenes"]:
    bx = timeline_scene["index"] * SPACING

    background_name = timeline_scene.get("background", "village")
    background_builder = BG.get(background_name, village_background)

    background_builder(bx)

    for character_spec in timeline_scene["characters"]:
        character = build_character(character_spec, bx)

        animate(
            character,
            character_spec,
            bx,
            timeline_scene["start_frame"],
            timeline_scene["end_frame"]
        )

    camera.location = (bx, CAM_Y, CAM_Z)
    camera.keyframe_insert(
        data_path="location",
        frame=timeline_scene["start_frame"]
    )

    camera.location = (bx, CAM_Y + 0.5, CAM_Z)
    camera.keyframe_insert(
        data_path="location",
        frame=timeline_scene["end_frame"]
    )

    scene_ends.append(timeline_scene["end_frame"])


# --------------------------------------------------
# KEYFRAME COMPATIBILITY
# --------------------------------------------------

def set_action_interpolation(obj, constant_frames=None):
    constant_frames = constant_frames or []

    animation_data = obj.animation_data
    if not animation_data or not animation_data.action:
        return

    action = animation_data.action

    # Blender versions with legacy F-curves
    if hasattr(action, "fcurves"):
        for curve in action.fcurves:
            for point in curve.keyframe_points:
                frame = int(point.co.x)
                point.interpolation = (
                    "CONSTANT" if frame in constant_frames else "BEZIER"
                )

    # Blender versions with layered actions
    elif hasattr(action, "layers"):
        for layer in action.layers:
            for strip in layer.strips:
                if hasattr(strip, "channelbag"):
                    bag = strip.channelbag(obj)
                    if bag:
                        for curve in bag.fcurves:
                            for point in curve.keyframe_points:
                                point.interpolation = "BEZIER"


set_action_interpolation(camera, scene_ends)

build_seconds = time.time() - build_start

print(
    "[AnimalVillage] Scene built:",
    "objects =", len(bpy.data.objects),
    "build seconds =", round(build_seconds, 2),
    "Blender =", bpy.app.version_string
)


# --------------------------------------------------
# RENDER
# --------------------------------------------------

render_start = time.time()

only = os.environ.get("RENDER_ONLY_FRAMES")

if only:
    for frame_text in only.split(","):
        frame = int(frame_text.strip())
        scene.frame_set(frame)
        bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)


render_seconds = time.time() - render_start

# --------------------------------------------------
# RENDER STATISTICS
# --------------------------------------------------

stats = {
    "objects": len(bpy.data.objects),
    "build_sec": round(build_seconds, 2),
    "render_sec": round(render_seconds, 2),
    "blender": bpy.app.version_string,
    "engine": scene.render.engine,
    "environment": "animal_village",
    "background_music": False
}

stats_path = os.path.join(OUT, "..", "blender_stats.json")

with open(stats_path, "w", encoding="utf-8") as file:
    json.dump(stats, file, indent=2)

print("[AnimalVillage] Rendering complete.")
print("[AnimalVillage] Statistics saved:", stats_path)
