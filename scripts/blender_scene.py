
#!/usr/bin/env python3
"""Animal Stories: Blender 4.2.3 village scene builder.

CLI:
    blender -b --python scripts/blender_scene.py -- timeline.json frames_dir

Reads the timeline produced by make_episode.py and renders frame_#####.png.
Uses only Blender and Python's standard library. No external assets or music.
"""

import bpy
import sys
import os
import json
import math
import random
import time
from mathutils import Vector

# ---------------------------------------------------------------------
# INPUT
# ---------------------------------------------------------------------

def script_args():
    args = sys.argv
    if "--" in args:
        args = args[args.index("--") + 1:]
    else:
        args = []
    if len(args) < 2:
        raise SystemExit(
            "Usage: blender -b --python blender_scene.py -- timeline.json frames_dir"
        )
    return args[0], args[1]


TIMELINE_PATH, OUTPUT_DIR = script_args()

with open(TIMELINE_PATH, "r", encoding="utf-8") as handle:
    TL = json.load(handle)

FPS = int(TL.get("fps", 24))
TOTAL_FRAMES = int(TL.get("total_frames", 240))
WIDTH = int(TL.get("width", 1920))
HEIGHT = int(TL.get("height", 1080))
RESOLUTION_SCALE = int(TL.get("scale", 100))
SEED = int(TL.get("seed", 42))
SAMPLES = int(TL.get("samples", 8))
ENGINE = str(TL.get("engine", "BLENDER_EEVEE_NEXT"))
SCENES = TL.get("scenes", [])

if not SCENES:
    raise SystemExit("Timeline contains no scenes.")

os.makedirs(OUTPUT_DIR, exist_ok=True)
random.seed(SEED)

# ---------------------------------------------------------------------
# MATERIALS AND BASIC OBJECTS
# ---------------------------------------------------------------------

MATERIALS = {}


def material(name, color, roughness=0.82, emission=0.0):
    key = (name, tuple(color), roughness, emission)
    if key in MATERIALS:
        return MATERIALS[key]

    mat = bpy.data.materials.new(name=name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        if emission:
            bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission
    MATERIALS[key] = mat
    return mat


COLORS = {
    "grass": (0.20, 0.48, 0.19),
    "grass_light": (0.38, 0.68, 0.25),
    "sky": (0.38, 0.68, 0.91),
    "blue": (0.12, 0.38, 0.78),
    "dark_blue": (0.06, 0.18, 0.38),
    "red": (0.78, 0.12, 0.12),
    "orange": (0.95, 0.39, 0.08),
    "yellow": (0.98, 0.75, 0.12),
    "cream": (0.94, 0.84, 0.65),
    "white": (0.94, 0.94, 0.90),
    "brown": (0.30, 0.16, 0.08),
    "wood": (0.48, 0.27, 0.12),
    "stone": (0.40, 0.43, 0.46),
    "road": (0.20, 0.22, 0.24),
    "water": (0.06, 0.40, 0.72),
    "leaf": (0.12, 0.38, 0.13),
    "pink": (0.91, 0.39, 0.55),
    "purple": (0.40, 0.20, 0.62),
    "grey": (0.48, 0.51, 0.53),
    "black": (0.035, 0.035, 0.04),
}


def mat(key):
    return material(key, COLORS.get(key, (0.5, 0.5, 0.5)))


def add_material(obj, material_value):
    if material_value:
        obj.data.materials.append(material_value)
    return obj


def bevel(obj, amount=0.08, segments=2):
    if obj.type == "MESH":
        mod = obj.modifiers.new("Soft rounded edges", "BEVEL")
        mod.width = amount
        mod.segments = segments
        obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
    return obj


def primitive(kind, name, location, scale, material_value, parent=None,
              smooth=True, rounded=False):
    if kind == "cube":
        bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    elif kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=20, ring_count=12, radius=1, location=location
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
            major_segments=24, minor_segments=8, location=location
        )
    elif kind == "plane":
        bpy.ops.mesh.primitive_plane_add(size=1, location=location)
    else:
        raise ValueError("Unknown primitive: " + kind)

    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    add_material(obj, material_value)

    if smooth and obj.type == "MESH" and kind in ("sphere", "cylinder", "torus"):
        for face in obj.data.polygons:
            face.use_smooth = True

    if rounded:
        bevel(obj, min(0.12, min(scale) * 0.12))

    if parent is not None:
        obj.parent = parent
        obj.location = location

    return obj


def cube(name, loc, size, color, parent=None, rounded=True):
    return primitive("cube", name, loc, size, mat(color), parent,
                     smooth=False, rounded=rounded)


def sphere(name, loc, size, color, parent=None):
    return primitive("sphere", name, loc, size, mat(color), parent)


def cylinder(name, loc, size, color, parent=None):
    return primitive("cylinder", name, loc, size, mat(color), parent)


def cone(name, loc, size, color, parent=None):
    return primitive("cone", name, loc, size, mat(color), parent)


def add_text(body, loc, size=0.65, color="white", rotation=None):
    bpy.ops.object.text_add(location=loc)
    obj = bpy.context.object
    obj.name = "Village sign: " + body
    obj.data.body = body.replace("_", " ").title()
    obj.data.size = size
    obj.data.extrude = 0.012
    obj.data.materials.append(mat(color))
    if rotation:
        obj.rotation_euler = rotation
    return obj


def empty(name, location):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    return obj


# ---------------------------------------------------------------------
# LIGHTING, WORLD AND CAMERA
# ---------------------------------------------------------------------

def setup_world():
    world = bpy.data.worlds.new("Animal Village daylight") if not bpy.data.worlds else bpy.data.worlds[0]
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.32, 0.48, 0.68, 1)
        bg.inputs["Strength"].default_value = 0.55

    bpy.ops.object.light_add(type="AREA", location=(0, -12, 18))
    key = bpy.context.object
    key.name = "Large soft daylight"
    key.data.energy = 1900
    key.data.shape = "DISK"
    key.data.size = 12
    key.rotation_euler = (math.radians(25), 0, 0)

    bpy.ops.object.light_add(type="AREA", location=(0, 8, 11))
    fill = bpy.context.object
    fill.name = "Village fill light"
    fill.data.energy = 900
    fill.data.size = 10
    fill.rotation_euler = (math.radians(35), 0, math.radians(180))

    bpy.ops.object.camera_add(location=(0, -25, 11))
    camera = bpy.context.object
    camera.name = "Cinematic village camera"
    camera.data.lens = 42
    bpy.context.scene.camera = camera
    return camera


def point_camera(camera, target):
    direction = Vector(target) - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def key_camera(camera, frame, x):
    camera.location = (x, -25, 10.5)
    point_camera(camera, (x, 0, 2.8))
    camera.keyframe_insert(data_path="location", frame=frame)
    camera.keyframe_insert(data_path="rotation_euler", frame=frame)


# ---------------------------------------------------------------------
# VILLAGE ENVIRONMENT
# ---------------------------------------------------------------------

def ground_and_hills(cx):
    cube("Green village ground", (cx, 2, -0.55), (62, 48, 1), "grass", rounded=False)
    cube("Distant sky backdrop", (cx, 22, 14), (62, 1, 30), "sky", rounded=False)

    for i in range(7):
        x = cx - 25 + i * 8
        sphere("Soft distant hill", (x, 11, 1.0), (12, 7, 5), "grass_light")

    for i in range(5):
        x = cx - 22 + i * 11
        sphere("Far tree canopy", (x, 8, 4.0), (5, 4, 5), "leaf")
        cylinder("Far tree trunk", (x, 8, 1.4), (0.8, 0.8, 3), "wood")


def tree(cx, x, y, height=5):
    cylinder("Tree trunk", (cx + x, y, height * 0.36),
             (0.65, 0.65, height * 0.72), "wood")
    sphere("Tree leafy crown", (cx + x, y, height * 0.86),
           (3.0, 2.6, 3.0), "leaf")
    sphere("Tree crown highlight", (cx + x - 0.65, y - 0.2, height),
           (1.8, 1.7, 1.8), "grass_light")


def flower(cx, x, y, color="pink"):
    cylinder("Flower stem", (cx + x, y, 0.35), (0.09, 0.09, 0.7), "leaf")
    sphere("Flower centre", (cx + x, y, 0.78), (0.22, 0.22, 0.22), "yellow")
    for angle in range(0, 360, 90):
        a = math.radians(angle)
        sphere("Flower petal",
               (cx + x + math.cos(a) * 0.22, y + math.sin(a) * 0.22, 0.78),
               (0.24, 0.24, 0.16), color)


def bench(cx, x, y):
    cube("Bench seat", (cx + x, y, 0.8), (2.5, 0.65, 0.22), "wood")
    cube("Bench back", (cx + x, y + 0.28, 1.35), (2.5, 0.18, 1.0), "wood")
    for dx in (-0.9, 0.9):
        cube("Bench leg", (cx + x + dx, y, 0.38), (0.18, 0.18, 0.8), "stone")


def lamp(cx, x, y):
    cylinder("Street lamp post", (cx + x, y, 1.8), (0.14, 0.14, 3.6), "black")
    sphere("Street lamp globe", (cx + x, y, 3.8), (0.55, 0.55, 0.55), "yellow")


def house(cx, x, y, name, wall="cream", roof="red", width=6, height=4):
    cube(name + " walls", (cx + x, y, height), (width, 3.6, height * 2), wall)
    cube(name + " roof", (cx + x, y, height * 2 + 0.35),
         (width + 0.7, 4.2, 0.7), roof)
    cube(name + " door", (cx + x, y - 1.86, 1.45), (1.1, 0.16, 2.8), "wood")
    sphere(name + " door knob", (cx + x + 0.34, y - 2.0, 1.45),
           (0.12, 0.12, 0.12), "yellow")
    for dx in (-1.65, 1.65):
        cube(name + " window frame", (cx + x + dx, y - 1.88, 3.0),
             (1.1, 0.14, 1.1), "white")
        cube(name + " window glass", (cx + x + dx, y - 1.98, 3.0),
             (0.82, 0.08, 0.82), "blue")
    add_text(name, (cx + x - width * 0.38, y - 2.12, height * 2 + 0.8),
             0.48, "white")


def shop(cx, x, y, name, wall, roof, sign_color="white"):
    house(cx, x, y, name, wall, roof, width=6.2, height=3.2)
    cube(name + " awning", (cx + x, y - 2.15, 3.1), (6.5, 1.1, 0.35), roof)
    for dx in (-2.0, 0, 2.0):
        cube(name + " awning stripe", (cx + x + dx, y - 2.18, 3.32),
             (0.7, 1.12, 0.08), sign_color)
    add_text(name, (cx + x - 2.0, y - 2.45, 4.1), 0.52, "white")


def build_village(cx, focus="village"):
    ground_and_hills(cx)
    cube("Village road", (cx, -5.5, 0.02), (58, 5.0, 0.12), "road", rounded=False)
    cube("Village pavement", (cx, -2.2, 0.03), (58, 1.2, 0.16), "stone", rounded=False)

    for x in (-23, 23):
        house(cx, x, 5, "Animal Home", "cream", "red", 6, 3.2)

    shop(cx, -12, 5, "Bakery", "cream", "orange")
    shop(cx, 0, 5, "Market", "yellow", "red")
    shop(cx, 12, 5, "Cafe", "cream", "blue")

    for x in (-20, -10, 0, 10, 20):
        tree(cx, x, 1.8, 4.8)
    for x in (-18, -13, -7, 7, 13, 18):
        lamp(cx, x, -2.0)
    for x in (-21, -16, -5, 5, 16, 21):
        flower(cx, x, -1.1, "pink" if x % 2 else "purple")

    if focus in ("village", "village_square", "marketplace", "market"):
        cube("Town square paving", (cx, 0, 0.08), (17, 12, 0.18), "stone")
        cylinder("Town fountain base", (cx, 1.5, 0.35), (3.6, 3.6, 0.6), "stone")
        cylinder("Fountain basin", (cx, 1.5, 0.9), (3.0, 3.0, 0.45), "blue")
        cylinder("Fountain column", (cx, 1.5, 1.55), (0.65, 0.65, 1.1), "stone")
        sphere("Fountain water", (cx, 1.5, 2.3), (0.9, 0.9, 0.65), "water")
        for x in (-5, 5):
            bench(cx, x, -0.8)

    if focus in ("bakery", "marketplace", "market"):
        shop(cx, -2, -1, "Village Bakery", "cream", "orange")
        for x in (-3.5, -2.0, -0.5):
            sphere("Bread display", (cx + x, -3.3, 1.1), (0.45, 0.3, 0.28), "yellow")
        for x in (2.0, 3.2):
            cube("Market produce crate", (cx + x, -2.5, 0.65), (1.2, 0.9, 0.9), "wood")
            for j in range(3):
                sphere("Fresh fruit", (cx + x - 0.3 + j * 0.3, -3.0, 1.2),
                       (0.28, 0.28, 0.28), "red" if j % 2 else "yellow")

    if focus in ("school",):
        house(cx, 0, 4, "Animal School", "yellow", "blue", 10, 4)
        add_text("SCHOOL", (cx - 2.2, 1.9, 8.7), 0.85, "white")
        for x in (-4, 4):
            cube("School window", (cx + x, 2.0, 4.7), (1.7, 0.15, 1.8), "blue")
        cube("School playground", (cx, -6, 0.1), (13, 6, 0.2), "orange")
        for x in (-4, 0, 4):
            cylinder("Playground post", (cx + x, -6, 1.3), (0.2, 0.2, 2.6), "red")

    if focus in ("hospital",):
        house(cx, 0, 4, "Animal Hospital", "white", "blue", 10, 4)
        add_text("HOSPITAL", (cx - 2.6, 1.9, 8.8), 0.75, "red")
        cube("Medical cross vertical", (cx, 1.7, 5.6), (0.65, 0.2, 2.0), "red")
        cube("Medical cross horizontal", (cx, 1.7, 5.6), (2.0, 0.2, 0.65), "red")
        cube("Hospital driveway", (cx, -5, 0.08), (18, 5, 0.15), "stone")

    if focus in ("restaurant",):
        shop(cx, 0, 3, "Village Restaurant", "cream", "red")
        for x in (-4, 4):
            bench(cx, x, -5)
            cylinder("Restaurant table", (cx + x, -4.8, 1.1), (1.6, 1.6, 0.2), "wood")

    if focus in ("village_park", "park", "playground"):
        cube("Park lawn", (cx, 0, 0.08), (28, 20, 0.18), "grass_light")
        for x in (-10, -5, 5, 10):
            tree(cx, x, 3, 5.2)
        for x in (-7, 0, 7):
            bench(cx, x, -4)
        cube("Playground slide", (cx - 4, -1, 1.5), (1.2, 3.2, 0.2), "orange")
        for x in (-2, 2):
            cylinder("Swing frame", (cx + x, 2, 2.0), (0.16, 0.16, 4), "blue")
        cube("Swing top bar", (cx, 2, 4), (4.5, 0.18, 0.18), "blue")

    if focus in ("animal_houses",):
        for x in (-12, -4, 4, 12):
            house(cx, x, 4, "Animal Home", "cream", "red", 5, 3)
        for x in (-15, -8, 0, 8, 15):
            tree(cx, x, -1, 4.5)


def build_farm(cx):
    build_village(cx, "farm")
    cube("Farm field", (cx, 7, 0.1), (30, 16, 0.18), "grass_light")
    for x in range(-12, 13, 3):
        for y in (2, 5, 8, 11):
            cube("Crop row", (cx + x, y, 0.25), (0.35, 0.4, 0.3), "leaf")
    house(cx, 12, 5, "Farm Barn", "red", "brown", 7, 3.5)
    for x in (-9, 9):
        cylinder("Hay bale", (cx + x, -1, 0.8), (1.5, 1.5, 1.5), "yellow")


def build_forest(cx):
    build_village(cx, "forest")
    for x in range(-24, 25, 6):
        tree(cx, x, 5, random.uniform(5, 7))
    for x in (-12, -4, 4, 12):
        sphere("Forest bush", (cx + x, 0, 0.9), (2.3, 1.5, 1.4), "leaf")


def build_bridge(cx):
    build_village(cx, "village_bridge")
    cube("River under bridge", (cx, 3, 0.0), (40, 9, 0.25), "water")
    cube("Stone bridge deck", (cx, 3, 1.2), (17, 5, 0.7), "stone")
    for x in (-8, -5, -2, 2, 5, 8):
        cylinder("Bridge railing post", (cx + x, 0.7, 2.0), (0.22, 0.22, 1.8), "wood")
        cylinder("Bridge railing post", (cx + x, 5.3, 2.0), (0.22, 0.22, 1.8), "wood")
    cube("Bridge handrail", (cx, 0.7, 2.8), (17, 0.25, 0.25), "wood")
    cube("Bridge handrail", (cx, 5.3, 2.8), (17, 0.25, 0.25), "wood")


def build_river(cx, waterfall=False):
    build_village(cx, "river")
    cube("Wide blue river", (cx, 4, 0.05), (42, 12, 0.2), "water")
    for x in (-15, -8, 0, 8, 15):
        sphere("River rock", (cx + x, -2, 0.5), (1.4, 1.0, 0.8), "stone")
    if waterfall:
        cube("Waterfall cliff", (cx + 14, 8, 5), (9, 3, 10), "stone")
        cube("Falling waterfall", (cx + 14, 6.2, 3.2), (5, 0.25, 7), "water")
        sphere("Waterfall splash", (cx + 14, 4.5, 0.8), (4, 2, 0.7), "white")


def build_background(cx, name):
    name = (name or "village").lower()
    aliases = {
        "animal_village": "village",
        "village_square": "village",
        "market": "marketplace",
        "park": "village_park",
        "playground": "village_park",
        "forest_village": "forest",
    }
    name = aliases.get(name, name)

    if name in ("village", "marketplace", "bakery", "school", "hospital",
                "restaurant", "village_park", "animal_houses"):
        build_village(cx, name)
    elif name == "farm":
        build_farm(cx)
    elif name in ("river", "waterfall"):
        build_river(cx, waterfall=(name == "waterfall"))
    elif name == "village_bridge":
        build_bridge(cx)
    elif name in ("forest", "jungle", "savanna", "ocean", "arctic"):
        build_forest(cx)
        if name == "ocean":
            cube("Ocean pool", (cx, 6, 0.05), (42, 12, 0.2), "water")
        elif name == "arctic":
            cube("Snow field", (cx, 2, 0.12), (45, 28, 0.3), "white")
            for x in (-12, 0, 12):
                cone("Snow mountain", (cx + x, 8, 3), (8, 8, 6), "white")
    else:
        build_village(cx, "village")


# ---------------------------------------------------------------------
# ANIMAL CHARACTERS
# ---------------------------------------------------------------------

CHARACTER_COLORS = {
    "fox": ("orange", "cream"),
    "bear": ("brown", "cream"),
    "rabbit": ("cream", "white"),
    "lion": ("yellow", "orange"),
    "elephant": ("grey", "grey"),
    "penguin": ("black", "white"),
    "frog": ("grass_light", "yellow"),
    "duck": ("yellow", "orange"),
}


def character_part(kind, name, loc, size, color, root):
    return primitive(kind, name, loc, size, mat(color), root)


def build_character(spec, scene_cx, scene_index):
    species = str(spec.get("species", "fox")).lower()
    species = species.replace(" ", "_")
    if species not in CHARACTER_COLORS:
        species = "fox"

    main_color, belly_color = CHARACTER_COLORS[species]
    x = float(spec.get("x", 0))
    y = float(spec.get("y", -2.5))
    root = empty("Character " + species, (scene_cx + x, y, 0))
    root["species"] = species

    # Body and head
    character_part("sphere", species + " body", (0, 0, 1.55),
                   (1.35, 0.9, 1.75), main_color, root)
    character_part("sphere", species + " belly", (0, -0.48, 1.55),
                   (0.92, 0.28, 1.25), belly_color, root)
    head_z = 3.15
    character_part("sphere", species + " head", (0, -0.05, head_z),
                   (1.45, 1.0, 1.35), main_color, root)
    character_part("sphere", species + " muzzle", (0, -0.87, 2.92),
                   (0.72, 0.35, 0.48), belly_color, root)

    # Eyes, pupils and smile
    for dx in (-0.42, 0.42):
        character_part("sphere", "Eye white", (dx, -0.91, 3.35),
                       (0.31, 0.16, 0.4), "white", root)
        character_part("sphere", "Eye pupil", (dx, -1.055, 3.34),
                       (0.13, 0.08, 0.2), "black", root)
        character_part("sphere", "Eye sparkle", (dx - 0.04, -1.13, 3.42),
                       (0.055, 0.035, 0.06), "white", root)

    character_part("sphere", "Nose", (0, -1.2, 3.0),
                   (0.18, 0.12, 0.12), "black", root)

    # Ears and species-specific features
    if species in ("fox", "rabbit"):
        for dx in (-0.72, 0.72):
            ear = character_part("sphere", "Tall animal ear",
                                 (dx, 0, 4.15), (0.42, 0.35, 0.9),
                                 main_color, root)
            ear.rotation_euler[1] = math.radians(-18 if dx < 0 else 18)
            character_part("sphere", "Inner ear",
                           (dx, -0.27, 4.16), (0.19, 0.09, 0.58),
                           "pink" if species == "rabbit" else "orange", root)

    elif species == "bear":
        for dx in (-0.95, 0.95):
            character_part("sphere", "Round bear ear",
                           (dx, 0, 3.95), (0.48, 0.38, 0.48),
                           main_color, root)
            character_part("sphere", "Bear ear centre",
                           (dx, -0.28, 3.95), (0.23, 0.1, 0.23),
                           "pink", root)

    elif species == "lion":
        character_part("torus", "Lion mane", (0, 0.02, 3.1),
                       (2.7, 0.55, 2.7), "brown", root)
        for dx in (-0.85, 0.85):
            character_part("sphere", "Lion ear",
                           (dx, -0.03, 4.0), (0.38, 0.32, 0.38),
                           "yellow", root)

    elif species == "elephant":
        trunk = character_part("cylinder", "Elephant trunk",
                               (0, -1.08, 2.6), (0.42, 0.42, 1.15),
                               "grey", root)
        trunk.rotation_euler[0] = math.radians(72)
        for dx in (-1.0, 1.0):
            ear = character_part("sphere", "Elephant ear",
                                 (dx, 0.0, 3.0), (0.9, 0.3, 1.0),
                                 "grey", root)
            ear.rotation_euler[1] = math.radians(-15 if dx < 0 else 15)

    elif species == "penguin":
        character_part("sphere", "Penguin white face",
                       (0, -0.77, 3.0), (0.85, 0.28, 1.0),
                       "white", root)
        character_part("cone", "Penguin beak",
                       (0, -1.12, 2.95), (0.45, 0.45, 0.55),
                       "orange", root)

    elif species == "frog":
        for dx in (-0.5, 0.5):
            character_part("sphere", "Frog eye stalk",
                           (dx, 0, 4.0), (0.23, 0.23, 0.6),
                           "grass_light", root)
            character_part("sphere", "Frog eye",
                           (dx, -0.04, 4.35), (0.36, 0.36, 0.36),
                           "white", root)
            character_part("sphere", "Frog pupil",
                           (dx, -0.35, 4.35), (0.14, 0.08, 0.18),
                           "black", root)

    elif species == "duck":
        character_part("sphere", "Duck beak",
                       (0, -1.0, 2.95), (0.58, 0.35, 0.25),
                       "orange", root)

    # Clothing: simple visible vest / jacket / dress-like tunic
    clothing = {
        "fox": "green",
        "bear": "orange",
        "rabbit": "purple",
        "lion": "blue",
        "elephant": "yellow",
        "penguin": "red",
        "frog": "purple",
        "duck": "pink",
    }.get(species, "blue")

    character_part("cube", species + " clothing",
                   (0, -0.02, 1.72), (1.45, 0.96, 0.82),
                   clothing, root)

    # Collar and small accessory
    character_part("cube", "Character collar",
                   (0, -0.53, 2.15), (0.95, 0.12, 0.16),
                   "white", root)
    character_part("sphere", "Character badge",
                   (0.42, -0.57, 1.9), (0.22, 0.12, 0.22),
                   "yellow", root)

    # Tail
    if species in ("fox", "rabbit", "lion", "bear"):
        tail = character_part("sphere", species + " tail",
                              (0, 0.85, 1.55), (0.55, 1.2, 0.55),
                              main_color, root)
        tail.rotation_euler[0] = math.radians(-25)
        if species in ("fox", "rabbit"):
            character_part("sphere", "Tail tip",
                           (0, 1.75, 1.25), (0.42, 0.48, 0.42),
                           "white", root)

    # Arms and legs use pivot empties for animation.
    limbs = {"arms": [], "legs": []}
    for side in (-1, 1):
        arm_pivot = empty("Arm pivot", (scene_cx + x + side * 0.78, y, 2.25))
        arm_pivot.parent = root
        arm_pivot.location = (side * 0.78, 0, 2.25)
        arm = character_part("sphere", "Character arm",
                             (side * 0.08, 0, -0.45),
                             (0.38, 0.4, 1.05), main_color, arm_pivot)
        hand = character_part("sphere", "Character hand",
                              (side * 0.08, -0.02, -0.95),
                              (0.38, 0.38, 0.36), belly_color, arm_pivot)
        limbs["arms"].append(arm_pivot)

        leg_pivot = empty("Leg pivot", (scene_cx + x + side * 0.42, y, 0.75))
        leg_pivot.parent = root
        leg_pivot.location = (side * 0.42, 0, 0.75)
        leg = character_part("cylinder", "Character leg",
                             (0, 0, -0.32), (0.34, 0.34, 0.78),
                             main_color, leg_pivot)
        foot = character_part("sphere", "Character foot",
                              (0, -0.22, -0.68), (0.52, 0.72, 0.28),
                              "orange" if species in ("duck", "penguin") else "brown",
                              leg_pivot)
        limbs["legs"].append(leg_pivot)

    # Optional name tag, placed behind the character's head
    char_name = str(spec.get("name", ""))
    if char_name:
        add_text(char_name, (scene_cx + x - 0.8, y - 0.2, 5.0), 0.35, "white")

    return root, limbs


# ---------------------------------------------------------------------
# CHARACTER ANIMATION
# ---------------------------------------------------------------------

def animate_character(root, limbs, spec, start, end):
    action = str(spec.get("action", "idle")).lower()
    start = max(1, int(start))
    end = max(start + 1, int(end))

    start_loc = root.location.copy()
    target_x = float(spec.get("to", spec.get("x", 0)))
    scene_center = root.location.x - float(spec.get("x", 0))
    finish_loc = Vector((scene_center + target_x, root.location.y, 0))

    root.location = start_loc
    root.keyframe_insert(data_path="location", frame=start)

    if action in ("walk", "hop", "dance", "swim"):
        root.location = finish_loc
    else:
        root.location = start_loc
    root.keyframe_insert(data_path="location", frame=end)

    if action in ("walk", "hop", "dance", "swim"):
        for i, pivot in enumerate(limbs["legs"]):
            pivot.rotation_euler = (0, 0, 0)
            pivot.keyframe_insert(data_path="rotation_euler", frame=start)
            pivot.rotation_euler[1] = math.radians(28 if i == 0 else -28)
            pivot.keyframe_insert(data_path="rotation_euler", frame=(start + end) // 2)
            pivot.rotation_euler = (0, 0, 0)
            pivot.keyframe_insert(data_path="rotation_euler", frame=end)

    if action in ("wave", "dance"):
        arm = limbs["arms"][1]
        arm.rotation_euler = (0, 0, 0)
        arm.keyframe_insert(data_path="rotation_euler", frame=start)
        arm.rotation_euler[1] = math.radians(-115)
        arm.keyframe_insert(data_path="rotation_euler", frame=(start + end) // 2)
        arm.rotation_euler[1] = math.radians(-65)
        arm.keyframe_insert(data_path="rotation_euler", frame=end)

    if action == "hop":
        root.location.z = 0
        root.keyframe_insert(data_path="location", frame=start)
        root.location.z = 0.8
        root.keyframe_insert(data_path="location", frame=(start + end) // 2)
        root.location.z = 0
        root.keyframe_insert(data_path="location", frame=end)

    if action == "dance":
        root.rotation_euler[2] = math.radians(-10)
        root.keyframe_insert(data_path="rotation_euler", frame=start)
        root.rotation_euler[2] = math.radians(10)
        root.keyframe_insert(data_path="rotation_euler", frame=(start + end) // 2)
        root.rotation_euler[2] = 0
        root.keyframe_insert(data_path="rotation_euler", frame=end)

    if action == "swim":
        root.location.z = 0.3
        root.keyframe_insert(data_path="location", frame=(start + end) // 2)

    if action == "idle":
        root.rotation_euler[2] = math.radians(-2)
        root.keyframe_insert(data_path="rotation_euler", frame=start)
        root.rotation_euler[2] = math.radians(2)
        root.keyframe_insert(data_path="rotation_euler", frame=end)


def smooth_animation():
    # Blender 4.2.3 compatible: avoid relying on legacy Action.fcurves.
    for obj in bpy.data.objects:
        animation = obj.animation_data
        if not animation or not animation.action:
            continue
        action = animation.action
        try:
            for fcurve in action.fcurves:
                for key in fcurve.keyframe_points:
                    key.interpolation = "BEZIER"
        except (AttributeError, TypeError):
            # New layered actions may not expose legacy fcurves.
            # Blender's default interpolation remains usable.
            pass


# ---------------------------------------------------------------------
# SCENE BUILD AND RENDER
# ---------------------------------------------------------------------

def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras,
                       bpy.data.lights):
        for block in list(datablocks):
            if block.users == 0:
                datablocks.remove(block)


def configure_render():
    scene = bpy.context.scene
    try:
        scene.render.engine = ENGINE
    except (TypeError, ValueError):
        scene.render.engine = "BLENDER_EEVEE_NEXT"

    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = RESOLUTION_SCALE
    scene.render.fps = FPS
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False

    if hasattr(scene, "eevee"):
        try:
            scene.eevee.taa_render_samples = SAMPLES
        except Exception:
            pass

    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    scene.render.image_settings.color_depth = "8"

    scene.render.filepath = os.path.join(OUTPUT_DIR, "frame_")
    scene.render.use_file_extension = True
    scene.render.film_transparent = False


def main():
    started = time.time()
    clear_scene()
    configure_render()
    setup_world()
    camera = setup_world_camera = bpy.context.scene.camera

    # Every timeline scene gets its own small world section. The camera
    # travels between them, so backgrounds remain separate and readable.
    scene_spacing = 100.0
    built_characters = 0

    for scene_number, scene_spec in enumerate(SCENES):
        scene_index = int(scene_spec.get("index", scene_number))
        start = int(scene_spec.get("start_frame", 1))
        end = int(scene_spec.get("end_frame", start + FPS * 5))
        if end <= start:
            end = start + FPS * 4

        center_x = scene_number * scene_spacing
        background = str(scene_spec.get("background", "village"))
        build_background(center_x, background)

        key_camera(camera, start, center_x)
        key_camera(camera, end, center_x)

        actors = scene_spec.get("characters", [])
        for actor_spec in actors:
            root, limbs = build_character(actor_spec, center_x, scene_index)
            animate_character(root, limbs, actor_spec, start, end)
            built_characters += 1

    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = TOTAL_FRAMES
    scene.render.filepath = os.path.join(OUTPUT_DIR, "frame_")
    scene.camera = camera

    # Ensure the camera is framed toward the active village scene at each
    # scene boundary. Use linear movement to avoid large camera overshoots.
    smooth_animation()
    scene.frame_set(1)

    only_frames = os.environ.get("RENDER_ONLY_FRAMES", "").strip()
    if only_frames:
        frames = sorted({int(v.strip()) for v in only_frames.split(",") if v.strip()})
        for frame in frames:
            if 1 <= frame <= TOTAL_FRAMES:
                scene.frame_set(frame)
                scene.render.filepath = os.path.join(
                    OUTPUT_DIR, "frame_{:05d}".format(frame)
                )
                bpy.ops.render.render(write_still=True)
    else:
        scene.render.filepath = os.path.join(OUTPUT_DIR, "frame_")
        bpy.ops.render.render(animation=True)

    elapsed = time.time() - started
    stats = {
        "blender_version": bpy.app.version_string,
        "fps": FPS,
        "total_frames": TOTAL_FRAMES,
        "resolution": [WIDTH, HEIGHT],
        "resolution_scale": RESOLUTION_SCALE,
        "scene_count": len(SCENES),
        "character_count": built_characters,
        "render_seconds": round(elapsed, 2),
        "background_music": False,
        "output_dir": os.path.abspath(OUTPUT_DIR),
    }

    stats_path = os.path.join(os.path.dirname(OUTPUT_DIR), "blender_stats.json")
    with open(stats_path, "w", encoding="utf-8") as handle:
        json.dump(stats, handle, indent=2)

    print("ANIMAL_STORIES_RENDER_COMPLETE")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
