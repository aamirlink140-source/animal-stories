
#!/usr/bin/env python3
"""
Animal Stories - Animated Animal Village Scene Builder
Compatible with Blender 4.2.3.

Supports:
- Original procedural animal characters
- Character dialogue mouth animation using speech_events
- Blinking, head movement and reactions
- Walking, running, hopping, waving and dancing
- Detailed village, marketplace, bakery, park and nature scenes
- Cinematic camera movement
- 16:9 PNG frame rendering
- No background music or external assets

CLI:
blender -b --python scripts/blender_scene.py -- timeline.json frames_dir
"""

import bpy
import sys
import os
import json
import math
import random
import time
from mathutils import Vector

# ------------------------------------------------------------
# INPUT
# ------------------------------------------------------------

def get_args():
    args = sys.argv
    args = args[args.index("--") + 1:] if "--" in args else []
    if len(args) < 2:
        raise SystemExit(
            "Usage: blender -b --python blender_scene.py -- timeline.json frames_dir"
        )
    return args[0], args[1]


TIMELINE_PATH, OUTPUT_DIR = get_args()

with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
    TL = json.load(f)

FPS = max(1, int(TL.get("fps", 12)))
TOTAL_FRAMES = max(1, int(TL.get("total_frames", FPS * 10)))
WIDTH = int(TL.get("width", 1280))
HEIGHT = int(TL.get("height", 720))
SCALE = int(TL.get("scale", 100))
SAMPLES = int(TL.get("samples", 16))
SEED = int(TL.get("seed", 42))
ENGINE = str(TL.get("engine", "BLENDER_EEVEE_NEXT"))
SCENES = TL.get("scenes", [])

if not SCENES:
    raise SystemExit("ERROR: Timeline contains no scenes.")

os.makedirs(OUTPUT_DIR, exist_ok=True)
random.seed(SEED)

MATERIALS = {}


# ------------------------------------------------------------
# MATERIALS AND OBJECT HELPERS
# ------------------------------------------------------------

COLORS = {
    "grass": (0.19, 0.43, 0.16),
    "grass_light": (0.36, 0.62, 0.23),
    "sky": (0.38, 0.68, 0.91),
    "blue": (0.10, 0.34, 0.75),
    "dark_blue": (0.035, 0.12, 0.30),
    "red": (0.75, 0.10, 0.10),
    "orange": (0.95, 0.36, 0.055),
    "yellow": (0.98, 0.72, 0.08),
    "cream": (0.93, 0.82, 0.62),
    "white": (0.96, 0.96, 0.92),
    "brown": (0.27, 0.13, 0.065),
    "wood": (0.43, 0.23, 0.10),
    "stone": (0.38, 0.41, 0.43),
    "road": (0.18, 0.20, 0.22),
    "water": (0.035, 0.35, 0.68),
    "leaf": (0.075, 0.30, 0.10),
    "pink": (0.90, 0.32, 0.50),
    "purple": (0.38, 0.16, 0.60),
    "grey": (0.46, 0.49, 0.52),
    "black": (0.018, 0.018, 0.025),
    "green": (0.08, 0.38, 0.14),
}


def get_material(name, color, roughness=0.78):
    key = (name, tuple(color), roughness)
    if key in MATERIALS:
        return MATERIALS[key]

    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1)
        bsdf.inputs["Roughness"].default_value = roughness
    MATERIALS[key] = m
    return m


def mat(name):
    return get_material(name, COLORS.get(name, (0.5, 0.5, 0.5)))


def make_object(kind, name, location, dimensions, color, parent=None):
    if kind == "cube":
        bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    elif kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=24, ring_count=16, radius=1, location=location
        )
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=24, radius=1, depth=1, location=location
        )
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(
            vertices=24, radius1=1, radius2=0, depth=1, location=location
        )
    elif kind == "torus":
        bpy.ops.mesh.primitive_torus_add(
            major_segments=32, minor_segments=12, location=location
        )
    else:
        raise ValueError("Unknown object type: " + kind)

    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(
        location=False, rotation=False, scale=True
    )
    obj.data.materials.append(mat(color))

    if kind in ("sphere", "cylinder", "torus"):
        for face in obj.data.polygons:
            face.use_smooth = True

    if kind == "cube":
        bevel = obj.modifiers.new("Soft rounded edges", "BEVEL")
        bevel.width = min(0.12, min(dimensions) * 0.12)
        bevel.segments = 3
        obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")

    if parent:
        obj.parent = parent
        obj.location = location

    return obj


def part(kind, name, location, dimensions, color, parent):
    return make_object(kind, name, location, dimensions, color, parent)


def empty(name, location):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    return obj


def add_text(body, location, size=0.6, color="white"):
    bpy.ops.object.text_add(location=location)
    obj = bpy.context.object
    obj.name = "Sign " + body
    obj.data.body = body.replace("_", " ").title()
    obj.data.size = size
    obj.data.extrude = 0.008
    obj.data.materials.append(mat(color))
    return obj


def animate_value(obj, path, frames_values, index=None):
    for frame, value in frames_values:
        if index is None:
            setattr(obj, path, value)
        else:
            getattr(obj, path)[index] = value
        obj.keyframe_insert(
            data_path=path,
            index=index if index is not None else -1,
            frame=frame
        )


# ------------------------------------------------------------
# LIGHTING, WORLD AND CAMERA
# ------------------------------------------------------------

def setup_world():
    scene = bpy.context.scene

    world = bpy.data.worlds.new("Animal Village World")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (0.32, 0.48, 0.68, 1)
        background.inputs["Strength"].default_value = 0.55

    bpy.ops.object.light_add(type="AREA", location=(0, -12, 18))
    key = bpy.context.object
    key.name = "Large soft daylight"
    key.data.energy = 1800
    key.data.shape = "DISK"
    key.data.size = 12
    key.rotation_euler = (
        math.radians(25), 0, math.radians(-5)
    )

    bpy.ops.object.light_add(type="AREA", location=(0, 8, 12))
    fill = bpy.context.object
    fill.name = "Village fill light"
    fill.data.energy = 850
    fill.data.size = 10
    fill.rotation_euler = (
        math.radians(35), 0, math.radians(180)
    )

    bpy.ops.object.light_add(type="AREA", location=(-12, -5, 8))
    rim = bpy.context.object
    rim.name = "Character rim light"
    rim.data.energy = 500
    rim.data.size = 8
    rim.rotation_euler = (
        math.radians(35), 0, math.radians(-35)
    )

    bpy.ops.object.camera_add(location=(0, -24, 10))
    camera = bpy.context.object
    camera.name = "Cinematic village camera"
    camera.data.lens = 42
    scene.camera = camera
    return camera


def point_camera(camera, target):
    direction = Vector(target) - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def key_camera(camera, frame, center_x):
    camera.location = (center_x, -24, 9.5)
    point_camera(camera, (center_x, 0, 2.5))
    camera.keyframe_insert(data_path="location", frame=frame)
    camera.keyframe_insert(data_path="rotation_euler", frame=frame)


# ------------------------------------------------------------
# VILLAGE ENVIRONMENTS
# ------------------------------------------------------------

def ground(cx):
    make_object(
        "cube", "Village green ground",
        (cx, 2, -0.55), (62, 48, 1), "grass"
    )
    make_object(
        "cube", "Blue sky backdrop",
        (cx, 22, 14), (62, 1, 30), "sky"
    )

    for i in range(7):
        x = cx - 25 + i * 8
        make_object(
            "sphere", "Distant green hill",
            (x, 11, 1), (12, 7, 5), "grass_light"
        )


def tree(cx, x, y, height=5):
    make_object(
        "cylinder", "Tree trunk",
        (cx + x, y, height * 0.36),
        (0.65, 0.65, height * 0.72), "wood"
    )
    make_object(
        "sphere", "Tree canopy",
        (cx + x, y, height * 0.86),
        (3, 2.6, 3), "leaf"
    )
    make_object(
        "sphere", "Tree canopy highlight",
        (cx + x - 0.65, y - 0.2, height),
        (1.8, 1.7, 1.8), "grass_light"
    )


def flower(cx, x, y):
    make_object(
        "cylinder", "Flower stem",
        (cx + x, y, 0.35), (0.08, 0.08, 0.7), "leaf"
    )
    for angle in range(0, 360, 90):
        a = math.radians(angle)
        make_object(
            "sphere", "Flower petal",
            (cx + x + math.cos(a) * 0.22,
             y + math.sin(a) * 0.22, 0.8),
            (0.23, 0.23, 0.16), "pink"
        )
    make_object(
        "sphere", "Flower centre",
        (cx + x, y, 0.8), (0.18, 0.18, 0.18), "yellow"
    )


def house(cx, x, y, name, wall="cream", roof="red",
          width=6, height=4):
    make_object(
        "cube", name + " walls",
        (cx + x, y, height), (width, 3.6, height * 2), wall
    )
    make_object(
        "cube", name + " roof",
        (cx + x, y, height * 2 + 0.35),
        (width + 0.7, 4.2, 0.7), roof
    )
    make_object(
        "cube", name + " door",
        (cx + x, y - 1.86, 1.4), (1.1, 0.16, 2.8), "wood"
    )
    for dx in (-1.65, 1.65):
        make_object(
            "cube", name + " window frame",
            (cx + x + dx, y - 1.9, 3),
            (1.15, 0.16, 1.15), "white"
        )
        make_object(
            "cube", name + " window glass",
            (cx + x + dx, y - 2.0, 3),
            (0.86, 0.08, 0.86), "blue"
        )
    add_text(name, (cx + x - width * 0.35, y - 2.12,
                    height * 2 + 0.8), 0.42)


def shop(cx, x, y, name, wall, roof):
    house(cx, x, y, name, wall, roof, 6.2, 3.2)
    make_object(
        "cube", name + " awning",
        (cx + x, y - 2.15, 3.1), (6.5, 1.1, 0.35), roof
    )
    for dx in (-2, 0, 2):
        make_object(
            "cube", name + " awning stripe",
            (cx + x + dx, y - 2.2, 3.3),
            (0.65, 1.1, 0.08), "white"
        )


def bench(cx, x, y):
    make_object(
        "cube", "Wooden bench seat",
        (cx + x, y, 0.8), (2.5, 0.65, 0.22), "wood"
    )
    make_object(
        "cube", "Wooden bench back",
        (cx + x, y + 0.28, 1.35), (2.5, 0.18, 1), "wood"
    )
    for dx in (-0.9, 0.9):
        make_object(
            "cube", "Bench leg",
            (cx + x + dx, y, 0.4), (0.18, 0.18, 0.8), "stone"
        )


def build_village(cx, focus="village"):
    ground(cx)

    make_object(
        "cube", "Village road",
        (cx, -5.5, 0.02), (58, 5, 0.12), "road"
    )
    make_object(
        "cube", "Village pavement",
        (cx, -2.2, 0.03), (58, 1.2, 0.16), "stone"
    )

    house(cx, -23, 5, "Animal Home", "cream", "red", 6, 3.2)
    house(cx, 23, 5, "Animal Home", "yellow", "blue", 6, 3.2)
    shop(cx, -12, 5, "Bakery", "cream", "orange")
    shop(cx, 0, 5, "Market", "yellow", "red")
    shop(cx, 12, 5, "Cafe", "cream", "blue")

    for x in (-20, -10, 0, 10, 20):
        tree(cx, x, 1.8, 4.8)

    for x in (-21, -16, -5, 5, 16, 21):
        flower(cx, x, -1.1)

    if focus in ("village", "village_square", "marketplace",
                 "market", "bakery"):
        make_object(
            "cube", "Town square paving",
            (cx, 0, 0.08), (17, 12, 0.18), "stone"
        )
        make_object(
            "cylinder", "Fountain base",
            (cx, 1.5, 0.35), (3.6, 3.6, 0.6), "stone"
        )
        make_object(
            "cylinder", "Fountain water basin",
            (cx, 1.5, 0.9), (3, 3, 0.45), "blue"
        )
        make_object(
            "cylinder", "Fountain column",
            (cx, 1.5, 1.55), (0.65, 0.65, 1.1), "stone"
        )
        make_object(
            "sphere", "Fountain water",
            (cx, 1.5, 2.3), (0.9, 0.9, 0.65), "water"
        )
        bench(cx, -5, -0.8)
        bench(cx, 5, -0.8)

    if focus in ("bakery", "marketplace", "market"):
        shop(cx, -2, -1, "Village Bakery", "cream", "orange")
        for x in (-3.5, -2, -0.5):
            make_object(
                "sphere", "Fresh bread",
                (cx + x, -3.3, 1.1), (0.45, 0.3, 0.28), "yellow"
            )
        for x in (2, 3.2):
            make_object(
                "cube", "Market produce crate",
                (cx + x, -2.5, 0.65), (1.2, 0.9, 0.9), "wood"
            )
            for j in range(3):
                make_object(
                    "sphere", "Fresh fruit",
                    (cx + x - 0.3 + j * 0.3, -3, 1.2),
                    (0.28, 0.28, 0.28),
                    "red" if j % 2 else "yellow"
                )

    if focus in ("park", "village_park", "playground"):
        make_object(
            "cube", "Park lawn",
            (cx, 0, 0.08), (28, 20, 0.18), "grass_light"
        )
        for x in (-10, -5, 5, 10):
            tree(cx, x, 3, 5.2)
        for x in (-7, 0, 7):
            bench(cx, x, -4)
        make_object(
            "cube", "Playground slide",
            (cx - 4, -1, 1.5), (1.2, 3.2, 0.2), "orange"
        )

    if focus == "school":
        house(cx, 0, 4, "Animal School", "yellow", "blue", 10, 4)
        add_text("SCHOOL", (cx - 2.2, 1.8, 8.7), 0.85)
        make_object(
            "cube", "School playground",
            (cx, -6, 0.1), (13, 6, 0.2), "orange"
        )

    if focus == "hospital":
        house(cx, 0, 4, "Animal Hospital", "white", "blue", 10, 4)
        make_object(
            "cube", "Hospital cross vertical",
            (cx, 1.7, 5.6), (0.65, 0.2, 2), "red"
        )
        make_object(
            "cube", "Hospital cross horizontal",
            (cx, 1.7, 5.6), (2, 0.2, 0.65), "red"
        )

    if focus == "restaurant":
        shop(cx, 0, 3, "Village Restaurant", "cream", "red")
        bench(cx, -4, -5)
        bench(cx, 4, -5)


def build_background(cx, name):
    name = str(name or "village").lower()
    aliases = {
        "animal_village": "village",
        "village_square": "village",
        "market": "marketplace",
        "park": "village_park",
        "playground": "village_park",
        "forest_village": "forest",
    }
    name = aliases.get(name, name)

    if name in (
        "village", "marketplace", "bakery", "school",
        "hospital", "restaurant", "village_park"
    ):
        build_village(cx, name)
    elif name in ("forest", "jungle", "savanna", "ocean", "arctic"):
        build_village(cx, "village")
        for x in range(-24, 25, 6):
            tree(cx, x, 7, random.uniform(5, 7))
        if name == "ocean":
            make_object(
                "cube", "Ocean pool",
                (cx, 7, 0.05), (42, 12, 0.2), "water"
            )
        if name == "arctic":
            make_object(
                "cube", "Snow field",
                (cx, 2, 0.12), (45, 28, 0.3), "white"
            )
    elif name in ("river", "waterfall"):
        build_village(cx, "village")
        make_object(
            "cube", "Wide blue river",
            (cx, 4, 0.05), (42, 12, 0.2), "water"
        )
        if name == "waterfall":
            make_object(
                "cube", "Waterfall cliff",
                (cx + 14, 8, 5), (9, 3, 10), "stone"
            )
            make_object(
                "cube", "Falling waterfall",
                (cx + 14, 6.2, 3.2), (5, 0.25, 7), "water"
            )
    elif name == "farm":
        build_village(cx, "village")
        make_object(
            "cube", "Farm field",
            (cx, 7, 0.1), (30, 16, 0.18), "grass_light"
        )
        for x in range(-12, 13, 3):
            for y in (2, 5, 8, 11):
                make_object(
                    "cube", "Crop row",
                    (cx + x, y, 0.25), (0.35, 0.4, 0.3), "leaf"
                )
        house(cx, 12, 5, "Farm Barn", "red", "brown", 7, 3.5)
    else:
        build_village(cx, "village")


# ------------------------------------------------------------
# ANIMAL CHARACTER CONSTRUCTION
# ------------------------------------------------------------

SPECIES_COLORS = {
    "fox": ("orange", "cream", "green"),
    "bear": ("brown", "cream", "orange"),
    "rabbit": ("cream", "white", "purple"),
    "lion": ("yellow", "cream", "blue"),
    "elephant": ("grey", "white", "yellow"),
    "penguin": ("black", "white", "red"),
    "frog": ("grass_light", "yellow", "purple"),
    "duck": ("yellow", "white", "pink"),
    "deer": ("brown", "cream", "green"),
    "mouse": ("grey", "white", "purple"),
    "wolf": ("grey", "white", "blue"),
    "cat": ("orange", "cream", "purple"),
}


def build_character(spec, scene_cx):
    species = str(spec.get("species", "fox")).lower().replace(" ", "_")
    if species not in SPECIES_COLORS:
        species = "fox"

    body_color, belly_color, clothing_color = SPECIES_COLORS[species]
    name = str(spec.get("name", species.title()))
    x = float(spec.get("x", 0))
    y = float(spec.get("y", -2.5))

    root = empty("Character " + name, (scene_cx + x, y, 0))
    root["character_name"] = name
    root["species"] = species

    # Main body
    part(
        "sphere", name + " body",
        (0, 0, 1.55), (1.35, 0.9, 1.75), body_color, root
    )
    part(
        "sphere", name + " belly",
        (0, -0.48, 1.55), (0.92, 0.28, 1.25),
        belly_color, root
    )

    # Clothing
    part(
        "cube", name + " jacket",
        (0, -0.02, 1.72), (1.45, 0.96, 0.82),
        clothing_color, root
    )
    part(
        "cube", name + " collar",
        (0, -0.53, 2.15), (0.95, 0.12, 0.16),
        "white", root
    )
    part(
        "sphere", name + " badge",
        (0.42, -0.57, 1.9), (0.22, 0.12, 0.22),
        "yellow", root
    )

    # Head pivot: makes head turns and nods possible.
    head = empty(name + " head pivot", (scene_cx + x, y, 3.05))
    head.parent = root
    head.location = (0, 0, 3.05)

    part(
        "sphere", name + " head",
        (0, 0, 0), (1.45, 1.0, 1.35), body_color, head
    )
    part(
        "sphere", name + " muzzle",
        (0, -0.83, -0.22), (0.72, 0.35, 0.45),
        belly_color, head
    )

    # Eyes and pupils
    eye_objects = []
    for dx in (-0.42, 0.42):
        eye = part(
            "sphere", name + " eye",
            (dx, -0.91, 0.20), (0.31, 0.16, 0.4),
            "white", head
        )
        pupil = part(
            "sphere", name + " pupil",
            (dx, -1.055, 0.19), (0.13, 0.08, 0.2),
            "black", head
        )
        part(
            "sphere", name + " eye sparkle",
            (dx - 0.04, -1.13, 0.27),
            (0.055, 0.035, 0.06), "white", head
        )
        eye_objects.append((eye, pupil))

    # Brows add expression.
    brows = []
    for dx in (-0.42, 0.42):
        brow = part(
            "cube", name + " eyebrow",
            (dx, -0.94, 0.58), (0.42, 0.10, 0.10),
            body_color, head
        )
        brows.append(brow)

    # Mouth cavity and movable jaw.
    mouth = part(
        "sphere", name + " mouth interior",
        (0, -1.04, -0.48), (0.34, 0.09, 0.18),
        "black", head
    )
    jaw_pivot = empty(name + " jaw pivot", (scene_cx + x, y, 2.57))
    jaw_pivot.parent = head
    jaw_pivot.location = (0, -0.98, -0.42)

    jaw = part(
        "sphere", name + " animated lower jaw",
        (0, -0.04, -0.07), (0.40, 0.14, 0.18),
        belly_color, jaw_pivot
    )

    # Species-specific ears and facial features.
    if species in ("fox", "rabbit", "cat", "wolf"):
        for dx in (-0.72, 0.72):
            ear = part(
                "sphere", name + " ear",
                (dx, 0, 0.98), (0.42, 0.35, 0.9),
                body_color, head
            )
            ear.rotation_euler[1] = math.radians(
                -18 if dx < 0 else 18
            )
            part(
                "sphere", name + " inner ear",
                (dx, -0.27, 0.98), (0.19, 0.09, 0.58),
                "pink", head
            )

    elif species == "bear":
        for dx in (-0.95, 0.95):
            part(
                "sphere", name + " round ear",
                (dx, 0, 0.8), (0.48, 0.38, 0.48),
                body_color, head
            )
            part(
                "sphere", name + " ear centre",
                (dx, -0.28, 0.8), (0.23, 0.1, 0.23),
                "pink", head
            )

    elif species == "lion":
        part(
            "torus", name + " lion mane",
            (0, 0.02, 0), (2.7, 0.55, 2.7),
            "brown", head
        )

    elif species == "elephant":
        trunk = part(
            "cylinder", name + " trunk",
            (0, -1.08, -0.48), (0.42, 0.42, 1.15),
            "grey", head
        )
        trunk.rotation_euler[0] = math.radians(72)
        for dx in (-1, 1):
            ear = part(
                "sphere", name + " elephant ear",
                (dx, 0, -0.05), (0.9, 0.3, 1.0),
                "grey", head
            )
            ear.rotation_euler[1] = math.radians(
                -15 if dx < 0 else 15
            )

    elif species == "penguin":
        part(
            "sphere", name + " white face",
            (0, -0.77, -0.15), (0.85, 0.28, 1.0),
            "white", head
        )
        part(
            "cone", name + " beak",
            (0, -1.12, -0.24), (0.45, 0.45, 0.55),
            "orange", head
        )

    elif species == "frog":
        for dx in (-0.5, 0.5):
            part(
                "sphere", name + " eye stalk",
                (dx, 0, 0.9), (0.23, 0.23, 0.6),
                "grass_light", head
            )
            part(
                "sphere", name + " raised eye",
                (dx, -0.04, 1.25), (0.36, 0.36, 0.36),
                "white", head
            )
            part(
                "sphere", name + " raised pupil",
                (dx, -0.35, 1.25), (0.14, 0.08, 0.18),
                "black", head
            )

    elif species == "duck":
        part(
            "sphere", name + " duck beak",
            (0, -1.0, -0.25), (0.58, 0.35, 0.25),
            "orange", head
        )

    # Nose for species with a normal muzzle.
    if species not in ("duck", "penguin", "elephant", "frog"):
        part(
            "sphere", name + " nose",
            (0, -1.18, -0.28), (0.18, 0.12, 0.12),
            "black", head
        )

    # Tail
    if species in ("fox", "rabbit", "lion", "bear", "cat", "wolf"):
        tail = part(
            "sphere", name + " tail",
            (0, 0.85, 1.55), (0.55, 1.2, 0.55),
            body_color, root
        )
        tail.rotation_euler[0] = math.radians(-25)
        if species in ("fox", "rabbit", "wolf"):
            part(
                "sphere", name + " tail tip",
                (0, 1.75, 1.25), (0.42, 0.48, 0.42),
                "white", root
            )

    # Articulated arms and legs.
    arms = []
    legs = []

    for side in (-1, 1):
        arm_pivot = empty(
            name + " arm pivot",
            (scene_cx + x + side * 0.78, y, 2.25)
        )
        arm_pivot.parent = root
        arm_pivot.location = (side * 0.78, 0, 2.25)

        part(
            "sphere", name + " arm",
            (side * 0.08, 0, -0.45), (0.38, 0.4, 1.05),
            body_color, arm_pivot
        )
        part(
            "sphere", name + " hand",
            (side * 0.08, -0.02, -0.95), (0.38, 0.38, 0.36),
            belly_color, arm_pivot
        )
        arms.append(arm_pivot)

        leg_pivot = empty(
            name + " leg pivot",
            (scene_cx + x + side * 0.42, y, 0.75)
        )
        leg_pivot.parent = root
        leg_pivot.location = (side * 0.42, 0, 0.75)

        part(
            "cylinder", name + " leg",
            (0, 0, -0.32), (0.34, 0.34, 0.78),
            body_color, leg_pivot
        )
        part(
            "sphere", name + " foot",
            (0, -0.22, -0.68), (0.52, 0.72, 0.28),
            "orange" if species in ("duck", "penguin") else "brown",
            leg_pivot
        )
        legs.append(leg_pivot)

    return {
        "root": root,
        "head": head,
        "jaw": jaw_pivot,
        "mouth": mouth,
        "arms": arms,
        "legs": legs,
        "eyes": eye_objects,
        "brows": brows,
        "name": name,
        "species": species,
    }


# ------------------------------------------------------------
# CHARACTER ANIMATION
# ------------------------------------------------------------

def key_root_location(root, frame, x, z=0):
    root.location = (x, root.location.y, z)
    root.keyframe_insert(data_path="location", frame=frame)


def animate_walk(character, start, end, running=False):
    root = character["root"]
    legs = character["legs"]
    arms = character["arms"]

    distance = max(0.01, end - start)
    start_x = root.location.x
    finish_x = start_x + float(
        character.get("move_distance", 0)
    )

    root.location.x = start_x
    root.keyframe_insert(data_path="location", frame=start)
    root.location.x = finish_x
    root.keyframe_insert(data_path="location", frame=end)

    step = max(4, int(FPS * (0.22 if running else 0.36)))
    amplitude = 0.65 if running else 0.48

    frame = start
    phase = 0
    while frame <= end:
        angle = math.sin(phase) * amplitude
        legs[0].rotation_euler[1] = angle
        legs[1].rotation_euler[1] = -angle
        legs[0].keyframe_insert(
            data_path="rotation_euler", frame=frame
        )
        legs[1].keyframe_insert(
            data_path="rotation_euler", frame=frame
        )

        arms[0].rotation_euler[1] = -angle * 0.65
        arms[1].rotation_euler[1] = angle * 0.65
        arms[0].keyframe_insert(
            data_path="rotation_euler", frame=frame
        )
        arms[1].keyframe_insert(
            data_path="rotation_euler", frame=frame
        )

        frame += step
        phase += math.pi / 2

    for leg in legs:
        leg.rotation_euler[1] = 0
        leg.keyframe_insert(data_path="rotation_euler", frame=end)


def animate_character(character, spec, start, end):
    root = character["root"]
    head = character["head"]
    arms = character["arms"]
    legs = character["legs"]

    action = str(spec.get("action", "idle")).lower()
    start = max(1, int(start))
    end = max(start + 2, int(end))
    middle = (start + end) // 2

    root.keyframe_insert(data_path="location", frame=start)
    root.keyframe_insert(data_path="rotation_euler", frame=start)

    if action in ("walk", "walking", "run", "running"):
        animate_walk(
            character, start, end,
            running=action in ("run", "running")
        )

    elif action in ("hop", "jump"):
        for frame, height in (
            (start, 0), (middle - 2, 0.9), (middle + 2, 0), (end, 0)
        ):
            root.location.z = height
            root.keyframe_insert(data_path="location", frame=frame)

        for leg in legs:
            leg.rotation_euler[1] = math.radians(18)
            leg.keyframe_insert(
                data_path="rotation_euler", frame=middle
            )
            leg.rotation_euler[1] = 0
            leg.keyframe_insert(data_path="rotation_euler", frame=end)

    elif action in ("wave", "waving", "dance"):
        arm = arms[1]
        for frame, angle in (
            (start, 0),
            (middle - 3, math.radians(-115)),
            (middle, math.radians(-65)),
            (middle + 3, math.radians(-115)),
            (end, math.radians(-65)),
        ):
            arm.rotation_euler[1] = angle
            arm.keyframe_insert(
                data_path="rotation_euler", frame=frame
            )

        if action == "dance":
            for frame, angle in (
                (start, math.radians(-12)),
                (middle, math.radians(12)),
                (end, 0),
            ):
                root.rotation_euler[2] = angle
                root.keyframe_insert(
                    data_path="rotation_euler", frame=frame
                )

    elif action in ("idle", "look", "talk", "listen"):
        for frame, angle in (
            (start, math.radians(-2)),
            (middle, math.radians(2)),
            (end, 0),
        ):
            head.rotation_euler[1] = angle
            head.keyframe_insert(
                data_path="rotation_euler", frame=frame
            )

    # Small body movement keeps idle characters from looking frozen.
    if action not in ("walk", "walking", "run", "running", "hop", "jump"):
        root.location.z = 0.04
        root.keyframe_insert(data_path="location", frame=middle)
        root.location.z = 0
        root.keyframe_insert(data_path="location", frame=end)


def animate_blink(character, start, end):
    for eye, pupil in character["eyes"]:
        original = eye.scale.copy()
        duration = max(2, int(FPS * 0.12))
        blink_frames = list(range(start + FPS, end, max(FPS * 2, 1)))

        for frame in blink_frames:
            eye.scale.z = original.z
            eye.keyframe_insert(data_path="scale", frame=frame)
            eye.scale.z = original.z * 0.08
            eye.keyframe_insert(
                data_path="scale", frame=frame + duration // 2
            )
            eye.scale.z = original.z
            eye.keyframe_insert(
                data_path="scale", frame=frame + duration
            )


def animate_speech(character, event):
    """
    Animate a character's jaw during a dialogue event.

    Uses timing and text length to create a speech-like opening pattern.
    This is approximate dialogue lip movement, not phoneme-perfect lip-sync.
    """
    start = int(event.get("start_frame", 0))
    end = int(event.get("end_frame", 0))

    if start <= 0 or end <= start:
        start = int(event.get("scene_start_frame", 1))
        end = int(event.get("scene_end_frame", start + FPS))

    start = max(1, start)
    end = max(start + 2, end)

    text = str(event.get("text", "")).strip()
    syllable_estimate = max(2, len(text) // 4)
    duration = end - start
    step = max(2, int(duration / syllable_estimate))

    jaw = character["jaw"]
    head = character["head"]

    jaw.rotation_euler[0] = 0
    jaw.keyframe_insert(data_path="rotation_euler", frame=start)

    frame = start
    index = 0
    while frame < end:
        # Vary mouth opening to avoid a single repetitive motion.
        opening = 0.10 + 0.20 * (
            0.5 + 0.5 * math.sin(index * 2.15)
        )
        jaw.rotation_euler[0] = -opening
        jaw.keyframe_insert(
            data_path="rotation_euler", frame=frame
        )

        closed_frame = min(end, frame + max(1, step // 2))
        jaw.rotation_euler[0] = 0
        jaw.keyframe_insert(
            data_path="rotation_euler", frame=closed_frame
        )

        frame += step
        index += 1

    jaw.rotation_euler[0] = 0
    jaw.keyframe_insert(data_path="rotation_euler", frame=end)

    # Subtle head nods while speaking.
    head.rotation_euler[1] = 0
    head.keyframe_insert(data_path="rotation_euler", frame=start)
    head.rotation_euler[1] = math.radians(3)
    head.keyframe_insert(
        data_path="rotation_euler", frame=(start + end) // 2
    )
    head.rotation_euler[1] = 0
    head.keyframe_insert(data_path="rotation_euler", frame=end)


def animate_reaction(character, start, end):
    head = character["head"]
    root = character["root"]
    middle = (start + end) // 2

    head.rotation_euler[1] = math.radians(-4)
    head.keyframe_insert(data_path="rotation_euler", frame=start)
    head.rotation_euler[1] = math.radians(4)
    head.keyframe_insert(data_path="rotation_euler", frame=middle)
    head.rotation_euler[1] = 0
    head.keyframe_insert(data_path="rotation_euler", frame=end)

    root.location.z = 0.08
    root.keyframe_insert(data_path="location", frame=middle)
    root.location.z = 0
    root.keyframe_insert(data_path="location", frame=end)


# ------------------------------------------------------------
# SPEECH EVENT MATCHING
# ------------------------------------------------------------

def event_speaker(event):
    return str(
        event.get("speaker", event.get("character", ""))
    ).strip().lower()


def animate_scene_speech(scene_spec, characters, scene_start, scene_end):
    events = scene_spec.get("speech_events", [])

    if not isinstance(events, list):
        return

    character_lookup = {
        c["name"].strip().lower(): c for c in characters
    }

    for event in events:
        if not isinstance(event, dict):
            continue

        kind = str(event.get("kind", "dialogue")).lower()
        if kind != "dialogue":
            continue

        speaker = event_speaker(event)
        if not speaker:
            continue

        character = character_lookup.get(speaker)
        if not character:
            continue

        # New controller provides absolute episode frame positions.
        start = int(event.get("start_frame", 0))
        end = int(event.get("end_frame", 0))

        # Fallback for timelines containing scene-relative seconds.
        if start <= 0 or end <= start:
            start_sec = float(event.get("start_sec", 0))
            end_sec = float(event.get("end_sec", 0))
            start = scene_start + int(start_sec * FPS)
            end = scene_start + int(end_sec * FPS)

        start = max(scene_start, start)
        end = min(scene_end, max(start + 2, end))

        animate_speech(character, {
            "start_frame": start,
            "end_frame": end,
            "text": event.get("text", ""),
        })

        # Other characters react while someone speaks.
        for other in characters:
            if other is not character:
                animate_reaction(other, start, end)


# ------------------------------------------------------------
# ANIMATION CURVE SMOOTHING
# ------------------------------------------------------------

def smooth_animation():
    """
    Works with Blender 4.2.3 without depending on legacy Action.fcurves.
    """
    for obj in bpy.data.objects:
        animation = obj.animation_data
        if not animation or not animation.action:
            continue

        action = animation.action
        try:
            for curve in action.fcurves:
                for point in curve.keyframe_points:
                    point.interpolation = "BEZIER"
        except (AttributeError, TypeError, RuntimeError):
            # Blender 4.2 may use layered actions.
            # Default interpolation remains valid if unavailable.
            pass


# ------------------------------------------------------------
# RENDER CONFIGURATION
# ------------------------------------------------------------

def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    for collection in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.cameras,
        bpy.data.lights,
    ):
        for block in list(collection):
            if block.users == 0:
                collection.remove(block)


def configure_render():
    scene = bpy.context.scene

    try:
        scene.render.engine = ENGINE
    except (TypeError, ValueError):
        try:
            scene.render.engine = "BLENDER_EEVEE_NEXT"
        except (TypeError, ValueError):
            scene.render.engine = "BLENDER_EEVEE"

    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = SCALE
    scene.render.fps = FPS
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.render.use_file_extension = True

    try:
        scene.eevee.taa_render_samples = SAMPLES
    except Exception:
        pass

    scene.view_settings.view_transform = "Standard"
    try:
        scene.view_settings.look = "Medium High Contrast"
    except Exception:
        pass

    scene.render.filepath = os.path.join(OUTPUT_DIR, "frame_")


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

def main():
    started = time.time()

    print("ANIMAL_STORIES_SCENE_BUILD_START")
    print("Blender version:", bpy.app.version_string)
    print("Frames:", TOTAL_FRAMES, "FPS:", FPS)

    clear_scene()
    configure_render()
    camera = setup_world()

    scene_spacing = 100.0
    total_characters = 0
    total_dialogue_events = 0

    for scene_number, scene_spec in enumerate(SCENES):
        scene_start = max(
            1, int(scene_spec.get("start_frame", 1))
        )
        scene_end = int(
            scene_spec.get(
                "end_frame", scene_start + FPS * 5
            )
        )
        if scene_end <= scene_start:
            scene_end = scene_start + FPS * 4

        center_x = scene_number * scene_spacing
        background = scene_spec.get("background", "village")

        print(
            "Building scene", scene_number + 1,
            "background:", background,
            "frames:", scene_start, "-", scene_end
        )

        build_background(center_x, background)
        key_camera(camera, scene_start, center_x)
        key_camera(camera, scene_end, center_x)

        actors = scene_spec.get("characters", [])
        built = []

        for actor_spec in actors:
            character = build_character(actor_spec, center_x)
            animate_character(
                character, actor_spec, scene_start, scene_end
            )
            animate_blink(character, scene_start, scene_end)
            built.append(character)
            total_characters += 1

        animate_scene_speech(
            scene_spec, built, scene_start, scene_end
        )

        for event in scene_spec.get("speech_events", []):
            if isinstance(event, dict) and str(
                event.get("kind", "")
            ).lower() == "dialogue":
                total_dialogue_events += 1

    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = TOTAL_FRAMES
    scene.camera = camera

    smooth_animation()

    # Make camera movement predictable between scenes.
    scene.frame_set(1)

    only_frames = os.environ.get(
        "RENDER_ONLY_FRAMES", ""
    ).strip()

    if only_frames:
        requested = sorted({
            int(v.strip())
            for v in only_frames.split(",")
            if v.strip()
        })

        for frame in requested:
            if 1 <= frame <= TOTAL_FRAMES:
                scene.frame_set(frame)
                scene.render.filepath = os.path.join(
                    OUTPUT_DIR, "frame_{:05d}".format(frame)
                )
                bpy.ops.render.render(write_still=True)
    else:
        scene.render.filepath = os.path.join(
            OUTPUT_DIR, "frame_"
        )
        bpy.ops.render.render(animation=True)

    elapsed = time.time() - started

    stats = {
        "blender_version": bpy.app.version_string,
        "fps": FPS,
        "total_frames": TOTAL_FRAMES,
        "resolution": [WIDTH, HEIGHT],
        "resolution_scale": SCALE,
        "scene_count": len(SCENES),
        "character_count": total_characters,
        "dialogue_event_count": total_dialogue_events,
        "render_seconds": round(elapsed, 2),
        "background_music": False,
        "output_dir": os.path.abspath(OUTPUT_DIR),
    }

    stats_path = os.path.join(
        os.path.dirname(OUTPUT_DIR),
        "blender_stats.json"
    )
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)

    print("ANIMAL_STORIES_RENDER_COMPLETE")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
