#!/usr/bin/env python3
"""
Animal Stories - Animated Animal Village Scene Builder
Blender 4.2.3 compatible.
Original animal characters, village environments, walking,
dialogue jaw movement, reactions, gestures and blinking.
No background music.

FIX NOTES
- Render resolution now uses the "scale" value from the timeline
  (it was hard-coded to 100%, so config resolution_scale was ignored).
- Render samples and engine now come from the timeline
  (samples were hard-coded to 32).
- Frames are rendered one at a time, named frame_00001.png (5 digits),
  and frames that already exist are skipped, so cached frames let a
  later run resume instead of starting over.
- Each frame is written to a temporary file and renamed, so a killed
  run never leaves a half-written PNG behind.
- Progress with elapsed time and ETA is printed every 10 frames.
- Characters are only visible during their own scene (before, every
  scene's characters stood in the shot at the same time).
- Optional time budget: set env var RENDER_BUDGET_SEC to stop cleanly.
"""

import bpy
import os
import sys
import json
import math
import random
import time
from pathlib import Path
from mathutils import Vector

random.seed(19)

# --------------------------------------------------
# INPUT
# --------------------------------------------------

args = sys.argv
if "--" in args:
    args = args[args.index("--") + 1:]

if len(args) < 2:
    raise RuntimeError(
        "Usage: blender -b --python scripts/blender_scene.py -- timeline.json frames_dir"
    )

TIMELINE_PATH = Path(args[0])
OUTPUT_DIR = Path(args[1])
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

with open(TIMELINE_PATH, "r", encoding="utf-8") as file:
    TIMELINE = json.load(file)

FPS = int(TIMELINE.get("fps", TIMELINE.get("render_fps", 12)))
WIDTH = int(TIMELINE.get("width", 1280))
HEIGHT = int(TIMELINE.get("height", 720))
TOTAL_FRAMES = int(TIMELINE.get("total_frames", 0))
SCENES = TIMELINE.get("scenes", [])

ENGINE_NAME = str(TIMELINE.get("engine", "eevee")).lower()
SAMPLES = max(1, int(TIMELINE.get("samples", 8)))
SCALE_PERCENT = max(10, min(100, int(TIMELINE.get("scale", 100))))

if not SCENES:
    raise RuntimeError("No scenes found in timeline.")

# --------------------------------------------------
# RESET
# --------------------------------------------------

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

scene = bpy.context.scene


def try_set(target, name, value):
    try:
        setattr(target, name, value)
    except Exception:
        pass


if ENGINE_NAME == "workbench":
    scene.render.engine = "BLENDER_WORKBENCH"
elif ENGINE_NAME == "cycles":
    scene.render.engine = "CYCLES"
    try_set(scene.cycles, "device", "CPU")
    try_set(scene.cycles, "samples", SAMPLES)
else:
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except Exception:
        scene.render.engine = "BLENDER_EEVEE"

    # Keep Eevee cheap: software rendering on a CI runner is slow.
    try_set(scene.eevee, "taa_render_samples", SAMPLES)
    try_set(scene.eevee, "use_raytracing", False)
    try_set(scene.eevee, "shadow_ray_count", 1)
    try_set(scene.eevee, "shadow_step_count", 4)

scene.render.resolution_x = WIDTH
scene.render.resolution_y = HEIGHT
scene.render.resolution_percentage = SCALE_PERCENT
scene.render.fps = FPS
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.use_overwrite = True
scene.render.use_file_extension = True
scene.render.filepath = str(OUTPUT_DIR / "_tmp_render")

try:
    scene.view_settings.view_transform = "AgX"
except Exception:
    pass

# Filmic environment and soft outdoor ambience.
try:
    scene.world.color = (0.12, 0.16, 0.22)
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.22, 0.31, 0.42, 1)
        bg.inputs["Strength"].default_value = 0.38
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    pass

# --------------------------------------------------
# MATERIALS
# --------------------------------------------------

def make_material(name, color, roughness=0.8):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    if shader:
        shader.inputs["Base Color"].default_value = (*color, 1)
        shader.inputs["Roughness"].default_value = roughness
    return mat


M = {
    "grass": make_material("Grass", (0.16, 0.38, 0.13)),
    "road": make_material("Village road", (0.32, 0.29, 0.25)),
    "wood": make_material("Wood", (0.28, 0.13, 0.06)),
    "roof": make_material("Terracotta", (0.48, 0.13, 0.08)),
    "white": make_material("White", (0.95, 0.95, 0.9)),
    "black": make_material("Black", (0.015, 0.015, 0.02)),
    "gold": make_material("Gold", (0.95, 0.58, 0.08), 0.3),
    "blue": make_material("Blue", (0.1, 0.32, 0.7)),
    "leaf": make_material("Leaves", (0.08, 0.34, 0.1)),
}

SPECIES_COLORS = {
    "elephant": (0.42, 0.49, 0.62),
    "fox": (0.85, 0.30, 0.08),
    "penguin": (0.12, 0.18, 0.27),
    "duck": (0.94, 0.75, 0.13),
    "rabbit": (0.75, 0.63, 0.61),
    "bear": (0.43, 0.23, 0.11),
    "lion": (0.75, 0.45, 0.12),
    "frog": (0.18, 0.56, 0.20),
    "deer": (0.57, 0.34, 0.17),
    "mouse": (0.55, 0.48, 0.52),
    "wolf": (0.40, 0.43, 0.49),
    "cat": (0.70, 0.54, 0.39),
}

# --------------------------------------------------
# BASIC OBJECT HELPERS
# --------------------------------------------------

def add_sphere(name, location, scale, mat, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=24, ring_count=16, location=location
    )
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)

    for polygon in obj.data.polygons:
        polygon.use_smooth = True

    if parent:
        obj.parent = parent

    return obj


def add_cube(name, location, scale, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    bpy.ops.object.transform_apply(
        location=False, rotation=False, scale=True
    )
    obj.data.materials.append(mat)
    return obj


def add_cone(name, location, radius, depth, mat, parent=None):
    bpy.ops.mesh.primitive_cone_add(
        vertices=24,
        radius1=radius,
        radius2=0,
        depth=depth,
        location=location
    )
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


# --------------------------------------------------
# VILLAGE
# --------------------------------------------------

def make_house(x, y, wall_color):
    wall = make_material("House wall", wall_color)

    add_cube(
        "Village house",
        (x, y, 1.2),
        (3.2, 2.5, 2.4),
        wall
    )

    add_cone(
        "House roof",
        (x, y, 3.0),
        2.2,
        1.5,
        M["roof"]
    )

    add_cube(
        "House door",
        (x, y - 1.27, 0.75),
        (0.65, 0.12, 1.5),
        M["wood"]
    )

    for wx in (-0.9, 0.9):
        add_cube(
            "House window",
            (x + wx, y - 1.29, 1.6),
            (0.55, 0.1, 0.55),
            M["blue"]
        )


def make_tree(x, y):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=20,
        radius=0.23,
        depth=2,
        location=(x, y, 1)
    )
    trunk = bpy.context.object
    trunk.name = "Tree trunk"
    trunk.data.materials.append(M["wood"])

    add_sphere(
        "Tree crown",
        (x, y, 2.4),
        (1.1, 1.0, 1.2),
        M["leaf"]
    )


def build_village():
    add_cube(
        "Village ground",
        (0, 0, -0.35),
        (200, 200, 0.5),
        M["grass"]
    )

    add_cube(
        "Village road",
        (0, 0, -0.07),
        (100, 5, 0.12),
        M["road"]
    )

    make_house(-8, 7, (0.78, 0.55, 0.35))
    make_house(0, 8, (0.76, 0.65, 0.4))
    make_house(8, 7, (0.75, 0.43, 0.34))

    for x, y in [
        (-13, 2), (-11, -5), (12, 3),
        (14, -5), (-17, 8), (18, 8)
    ]:
        make_tree(x, y)

    add_cube(
        "Village notice board",
        (5, -3, 1.5),
        (2, 0.15, 1.5),
        M["wood"]
    )

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=24,
        radius=0.12,
        depth=3,
        location=(-4, -2, 2.3)
    )
    bpy.context.object.data.materials.append(M["wood"])

    add_sphere(
        "Village bell",
        (-4, -2, 3.8),
        (0.5, 0.45, 0.5),
        M["gold"]
    )


build_village()

# --------------------------------------------------
# CHARACTER CREATION
# --------------------------------------------------

def make_character(name, species, x, y):
    """Build an original, expressive, softly detailed 3D animal character.
    Geometry is deliberately moderate so the scene remains CPU-renderable.
    """
    species = str(species).lower().strip()
    base = SPECIES_COLORS.get(species, (0.6, 0.4, 0.3))
    fur = make_material(name + " | soft coat", base, 0.88)
    fur.use_nodes = True
    nodes = fur.node_tree.nodes
    links = fur.node_tree.links
    shader = nodes.get("Principled BSDF")
    if shader:
        shader.inputs["Subsurface Weight"].default_value = 0.045
        shader.inputs["Subsurface Radius"].default_value = (0.8, 0.45, 0.25)
        shader.inputs["Sheen Weight"].default_value = 0.22
        shader.inputs["Sheen Roughness"].default_value = 0.72
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 115.0
        noise.inputs["Detail"].default_value = 2.0
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.12
        bump.inputs["Distance"].default_value = 0.025
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    dark = make_material(name + " | shadow coat", tuple(max(0.015, c * 0.58) for c in base), 0.9)
    light = make_material(name + " | muzzle and belly", tuple(min(1.0, c * 1.28 + 0.08) for c in base), 0.9)
    inner = make_material(name + " | inner ears", (0.48, 0.16, 0.16), 0.8)
    clothes = make_material(name + " | village vest", (0.10, 0.27, 0.48), 0.62)
    eye_white = M["white"]
    pupil_mat = make_material(name + " | glossy eyes", (0.008, 0.012, 0.018), 0.16)
    nose_mat = make_material(name + " | nose", (0.055, 0.025, 0.025), 0.38)

    root = bpy.data.objects.new(name + "_Root", None)
    bpy.context.collection.objects.link(root)
    root.location = (x, y, 0)

    def part(label, loc, size, mat, parent, rotation=None):
        obj = add_sphere(name + "_" + label, loc, size, mat, parent)
        if rotation:
            obj.rotation_euler = rotation
        return obj

    # Rounded torso, chest and belly create a more animal-like silhouette.
    part("Body", (0, 0, 1.05), (0.59, 0.43, 0.78), fur, root)
    part("Chest", (0, -0.30, 1.20), (0.43, 0.20, 0.53), light, root)
    if species in ("lion", "fox", "bear", "rabbit", "cat", "wolf", "deer"):
        part("Vest", (0, -0.02, 1.02), (0.60, 0.445, 0.43), clothes, root)

    head = bpy.data.objects.new(name + "_Head", None)
    bpy.context.collection.objects.link(head)
    head.parent = root
    head.location = (0, -0.015, 1.94)
    part("HeadShape", (0, 0, 0), (0.66, 0.55, 0.62), fur, head)

    # Species-specific facial structures.
    if species == "elephant":
        for side in (-1, 1):
            part("Ear", (side * 0.66, 0.02, 0.02), (0.48, 0.17, 0.56), light, head, (0, side * 0.18, side * 0.10))
        trunk = part("Trunk", (0, -0.54, -0.34), (0.19, 0.20, 0.57), fur, head, (math.radians(-18), 0, 0))
        part("TrunkTip", (0, -0.57, -0.80), (0.18, 0.18, 0.17), dark, head)
        for side in (-1, 1):
            part("Tusk", (side * 0.25, -0.55, -0.42), (0.075, 0.10, 0.25), M["white"], head, (math.radians(-18), side * 0.16, 0))
    elif species == "lion":
        mane_mat = make_material(name + " | golden mane", (0.43, 0.19, 0.045), 0.9)
        mane_light = make_material(name + " | mane highlights", (0.68, 0.34, 0.07), 0.9)
        part("ManeMass", (0, 0.06, -0.02), (0.88, 0.48, 0.82), mane_mat, head)
        for i in range(14):
            a = (i / 14.0) * math.tau
            px, pz = math.sin(a) * 0.72, math.cos(a) * 0.66
            tuft = add_cone(name + "_ManeTuft", (px, -0.02, pz), 0.19, 0.48, mane_light if i % 3 == 0 else mane_mat, head)
            tuft.rotation_euler.y = a
        part("LionFace", (0, -0.39, 0.02), (0.49, 0.25, 0.48), fur, head)
    elif species in ("rabbit", "fox", "cat", "wolf", "deer", "bear"):
        ear_h = 0.72 if species == "rabbit" else 0.52
        ear_w = 0.17 if species == "rabbit" else 0.22
        for side in (-1, 1):
            ear = part("Ear", (side * 0.40, 0.00, ear_h), (ear_w, 0.16, 0.43 if species == "rabbit" else 0.29), fur, head, (0, side * 0.13, side * 0.08))
            part("EarInner", (side * 0.40, -0.145, ear_h), (ear_w * 0.52, 0.035, 0.29 if species == "rabbit" else 0.17), inner, head)
        if species in ("fox", "wolf"):
            for side in (-1, 1):
                snout = add_cone(name + "_Muzzle", (side * 0.12, -0.56, -0.20), 0.22, 0.52, light, head)
                snout.rotation_euler.x = math.radians(90)
            part("Cheek", (0, -0.49, -0.22), (0.31, 0.20, 0.22), light, head)
        elif species == "bear":
            part("Muzzle", (0, -0.53, -0.22), (0.34, 0.20, 0.22), light, head)
        elif species == "deer":
            for side in (-1, 1):
                antler = add_cone(name + "_Antler", (side * 0.31, 0.02, 0.82), 0.10, 0.72, dark, head)
                antler.rotation_euler.y = side * math.radians(18)
                part("AntlerBranch", (side * 0.52, 0.01, 1.02), (0.07, 0.07, 0.22), dark, head, (0, side * 0.5, 0))
    elif species == "penguin":
        part("WhiteBib", (0, -0.43, -0.10), (0.43, 0.14, 0.47), M["white"], head)
        for side in (-1, 1):
            part("Flipper", (side * 0.62, 0.02, -0.15), (0.16, 0.18, 0.48), dark, head, (0, side * 0.35, side * 0.12))
        part("Beak", (0, -0.61, -0.24), (0.22, 0.19, 0.13), M["gold"], head)
    elif species == "duck":
        part("Bill", (0, -0.61, -0.22), (0.34, 0.18, 0.12), M["gold"], head)
        for side in (-1, 1):
            part("Wing", (side * 0.48, -0.02, -0.18), (0.20, 0.15, 0.34), light, head, (0, side * 0.3, 0))
    elif species == "frog":
        for side in (-1, 1):
            part("EyeBump", (side * 0.34, -0.08, 0.48), (0.23, 0.22, 0.24), fur, head)

    # Eye sockets, large expressive eyes, pupils and catchlights.
    eyes = []
    for side in (-1, 1):
        eye = part("Eye", (side * 0.245, -0.485, 0.14), (0.135, 0.09, 0.16), eye_white, head)
        eyes.append(eye)
        part("Pupil", (side * 0.245, -0.565, 0.14), (0.067, 0.038, 0.095), pupil_mat, head)
        part("EyeSpark", (side * 0.225, -0.600, 0.19), (0.025, 0.016, 0.027), M["white"], head)
        brow = part("Brow", (side * 0.25, -0.48, 0.36), (0.17, 0.07, 0.055), dark, head, (0, side * -0.10, 0))

    # Soft muzzle, nose and smile line; ducks/elephants keep their special snouts.
    if species not in ("duck", "elephant", "penguin"):
        part("MuzzleLeft", (-0.13, -0.54, -0.22), (0.20, 0.16, 0.15), light, head)
        part("MuzzleRight", (0.13, -0.54, -0.22), (0.20, 0.16, 0.15), light, head)
        part("Nose", (0, -0.685, -0.17), (0.095, 0.055, 0.065), nose_mat, head)

    jaw = bpy.data.objects.new(name + "_Jaw", None)
    bpy.context.collection.objects.link(jaw)
    jaw.parent = head
    jaw.location = (0, -0.42, -0.36)
    part("Mouth", (0, -0.045, 0), (0.22, 0.055, 0.105), M["black"], jaw)

    arms, legs = [], []
    for side in (-1, 1):
        arm = part("Arm", (side * 0.62, -0.01, 1.14), (0.19, 0.20, 0.47), fur, root, (0, side * 0.10, side * 0.10))
        part("Hand", (side * 0.66, -0.04, 0.72), (0.20, 0.19, 0.18), fur, root)
        arms.append(arm)
        leg = part("Leg", (side * 0.25, 0.02, 0.39), (0.22, 0.24, 0.39), fur, root)
        part("Foot", (side * 0.25, -0.18, 0.13), (0.27, 0.34, 0.15), dark, root)
        legs.append(leg)

    # Tail gives a readable species silhouette without costly simulations.
    if species in ("fox", "wolf", "cat", "lion", "bear", "rabbit"):
        tail = part("Tail", (0, 0.38, 0.92), (0.20, 0.62, 0.20), fur, root, (math.radians(25), 0, 0))
        if species in ("fox", "wolf", "rabbit"):
            part("TailTip", (0, 0.84, 1.02), (0.23, 0.25, 0.22), light, root)

    return {
        "name": name, "species": species, "root": root,
        "head": head, "jaw": jaw, "eyes": eyes,
        "arms": arms, "legs": legs,
    }


# --------------------------------------------------
# VISIBILITY (character only exists during its scene)
# --------------------------------------------------

def set_visibility(character, start, end):
    objects = [character["root"]] + list(
        character["root"].children_recursive
    )

    for obj in objects:
        obj.hide_render = True
        obj.keyframe_insert("hide_render", frame=0)

        obj.hide_render = False
        obj.keyframe_insert("hide_render", frame=start)

        obj.hide_render = True
        obj.keyframe_insert("hide_render", frame=end + 1)


# --------------------------------------------------
# WALKING AND RUNNING
# --------------------------------------------------

def animate_walk(character, start, end, distance, running=False):
    root = character["root"]

    start_x = root.location.x
    end_x = start_x + distance

    root.location.x = start_x
    root.keyframe_insert("location", frame=start)

    root.location.x = end_x
    root.keyframe_insert("location", frame=end)

    interval = 5 if running else 9
    amount = 0.75 if running else 0.48

    for frame in range(start, end + 1, interval):
        phase = (frame - start) * math.pi / interval

        for i, leg in enumerate(character["legs"]):
            leg.rotation_euler.y = math.sin(
                phase + i * math.pi
            ) * amount
            leg.keyframe_insert(
                "rotation_euler", frame=frame
            )

        for i, arm in enumerate(character["arms"]):
            arm.rotation_euler.y = math.sin(
                phase + i * math.pi + math.pi
            ) * amount * 0.8
            arm.keyframe_insert(
                "rotation_euler", frame=frame
            )


# --------------------------------------------------
# GESTURES
# --------------------------------------------------

def safe_keyframes(start, end, pairs):
    result = []
    for frame, value in pairs:
        frame = max(start, min(end, int(frame)))
        if result and frame == result[-1][0]:
            result[-1] = (frame, value)
        else:
            result.append((frame, value))
    if result and result[-1][0] != end:
        result.append((end, pairs[-1][1]))
    return result


def animate_gesture(character, start, end, action):
    head = character["head"]
    arms = character["arms"]
    root = character["root"]

    if action in ("wave", "waving", "greet", "greeting"):
        arm = arms[1]

        for frame, angle in safe_keyframes(start, end, [
            (start, 0), (start + 4, -1.1),
            (start + 8, -0.35), (start + 12, -1.1), (end, 0),
        ]):
            arm.rotation_euler.x = angle
            arm.keyframe_insert(
                "rotation_euler", frame=frame
            )

    elif action in ("nod", "nodding"):
        for frame, angle in safe_keyframes(start, end, [
            (start, 0), (start + 5, 0.28),
            (start + 10, -0.1), (end, 0),
        ]):
            head.rotation_euler.x = angle
            head.keyframe_insert(
                "rotation_euler", frame=frame
            )

    elif action in ("hop", "jump", "hopping"):
        for frame, height in safe_keyframes(start, end, [
            (start, 0), (start + 4, 0.8),
            (start + 8, 0), (end, 0),
        ]):
            root.location.z = height
            root.keyframe_insert(
                "location", frame=frame
            )

    elif action in ("dance", "dancing"):
        for frame in range(start, end + 1, 6):
            root.rotation_euler.z = math.sin(
                frame * 0.15
            ) * 0.25
            root.keyframe_insert(
                "rotation_euler", frame=frame
            )


# --------------------------------------------------
# BLINKING AND SPEECH
# --------------------------------------------------

def animate_blink(character, start, end):
    for eye in character["eyes"]:
        original = eye.scale.copy()

        for frame in range(start + 12, end, 48):
            eye.scale.z = 0.015
            eye.keyframe_insert("scale", frame=frame)

            eye.scale.z = original.z
            eye.keyframe_insert("scale", frame=frame + 3)


def animate_speech(character, start, end, dialogue=""):
    if end <= start:
        return

    jaw = character["jaw"]
    head = character["head"]

    seed = sum(ord(c) for c in str(dialogue)) % 7
    interval = max(2, min(5, (end - start) // 12 or 2))

    for frame in range(start, end + 1, interval):
        phase = (frame + seed) * 1.8
        jaw.rotation_euler.x = (
            0.08 + abs(math.sin(phase)) * 0.32
        )
        jaw.keyframe_insert(
            "rotation_euler", frame=frame
        )

        head.rotation_euler.x = math.sin(
            phase * 0.35
        ) * 0.035
        head.keyframe_insert(
            "rotation_euler", frame=frame
        )

    jaw.rotation_euler.x = 0
    jaw.keyframe_insert(
        "rotation_euler", frame=end
    )


def animate_reaction(character, start, end):
    head = character["head"]

    for frame, angle in safe_keyframes(start, end, [
        (start, 0), (start + 5, 0.12),
        (start + 10, -0.10), (end, 0),
    ]):
        head.rotation_euler.x = angle
        head.keyframe_insert(
            "rotation_euler", frame=frame
        )


# --------------------------------------------------
# SCENE HELPERS
# --------------------------------------------------

def get_scene_frames(data):
    start = int(data.get(
        "start_frame", data.get("frame_start", 1)
    ))
    end = int(data.get(
        "end_frame", data.get("frame_end", 0)
    ))

    if end <= start:
        duration = float(data.get("duration_sec", 10))
        end = start + max(1, int(duration * FPS))

    return start, end


def get_character_specs(data):
    characters = data.get("characters", [])

    if isinstance(characters, dict):
        return [
            dict(value, name=key)
            for key, value in characters.items()
            if isinstance(value, dict)
        ]

    return characters if isinstance(characters, list) else []


def animate_scene(data):
    start, end = get_scene_frames(data)
    actors = {}

    for spec in get_character_specs(data):
        name = str(spec.get(
            "name", spec.get("character", "Animal")
        ))

        species = str(spec.get("species", "fox"))
        x = float(spec.get("x", 0))
        y = float(spec.get("y", -1.5))

        character = make_character(
            name, species, x, y
        )
        actors[name.lower()] = character

        action = str(
            spec.get("action", "idle")
        ).lower()

        destination = float(spec.get("to", x))
        distance = destination - x

        if action in ("walk", "walking", "run", "running"):
            animate_walk(
                character,
                start,
                end,
                distance,
                running=action in ("run", "running")
            )

        elif action not in ("idle", "standing", "stand"):
            animate_gesture(
                character, start, end, action
            )

        animate_blink(character, start, end)
        set_visibility(character, start, end)

    events = data.get("speech_events", [])

    for event in events:
        speaker = str(event.get(
            "speaker", event.get("character", "")
        )).lower()

        character = actors.get(speaker)
        if not character:
            continue

        speech_start = event.get(
            "start_frame",
            event.get("start_time_sec", event.get("start_sec", 0))
        )
        speech_end = event.get(
            "end_frame",
            event.get("end_time_sec", event.get("end_sec", 0))
        )

        if "start_frame" not in event:
            speech_start = start + int(
                float(speech_start) * FPS
            )

        if "end_frame" not in event:
            speech_end = start + int(
                float(speech_end) * FPS
            )

        speech_start = max(start, int(speech_start))
        speech_end = min(end, int(speech_end))

        animate_speech(
            character,
            speech_start,
            speech_end,
            event.get("text", "")
        )

        for other_name, other in actors.items():
            if other_name != speaker:
                animate_reaction(
                    other,
                    speech_start,
                    speech_end
                )

    return start, end


# --------------------------------------------------
# CAMERA AND LIGHTING
# --------------------------------------------------

def aim_camera(camera, target):
    direction = Vector(target) - camera.location
    camera.rotation_euler = direction.to_track_quat(
        "-Z", "Y"
    ).to_euler()


bpy.ops.object.camera_add(location=(0, -22, 9))
camera = bpy.context.object
camera.name = "Cinematic Camera"
camera.data.lens = 48
camera.data.dof.use_dof = False
scene.camera = camera
aim_camera(camera, (0, 0, 1.5))

bpy.ops.object.light_add(
    type="AREA",
    location=(0, -8, 14)
)
key_light = bpy.context.object
key_light.name = "Soft sunlight"
key_light.data.energy = 2400
key_light.data.shape = "DISK"
key_light.data.size = 12

bpy.ops.object.light_add(
    type="AREA",
    location=(8, 5, 8)
)
fill_light = bpy.context.object
fill_light.name = "Village fill light"
fill_light.data.energy = 900
fill_light.data.size = 8

bpy.ops.object.light_add(type="AREA", location=(-9, 4, 10))
rim_light = bpy.context.object
rim_light.name = "Warm cinematic rim"
rim_light.data.energy = 1500
rim_light.data.color = (1.0, 0.72, 0.42)
rim_light.data.size = 9

# --------------------------------------------------
# BUILD TIMELINE
# --------------------------------------------------

ranges = []

for scene_data in SCENES:
    start, end = animate_scene(scene_data)
    ranges.append((start, end))

    camera.keyframe_insert(
        "location", frame=start
    )
    camera.keyframe_insert(
        "rotation_euler", frame=start
    )

    camera.keyframe_insert(
        "location", frame=end
    )
    camera.keyframe_insert(
        "rotation_euler", frame=end
    )

if TOTAL_FRAMES <= 0:
    TOTAL_FRAMES = max(end for _, end in ranges)

scene.frame_start = 1
scene.frame_end = TOTAL_FRAMES
scene.frame_set(1)

# --------------------------------------------------
# ANIMATION INTERPOLATION
# --------------------------------------------------

for obj in bpy.data.objects:
    animation = obj.animation_data

    if not animation or not animation.action:
        continue

    try:
        for curve in animation.action.fcurves:
            if curve.data_path == "hide_render":
                # Visibility must switch instantly, never blend.
                for point in curve.keyframe_points:
                    point.interpolation = "CONSTANT"
                continue

            for point in curve.keyframe_points:
                point.interpolation = "BEZIER"
    except Exception:
        # Blender 4.2 layered actions may not expose fcurves.
        # Keep their default interpolation.
        pass

# --------------------------------------------------
# RENDER (one frame at a time, resumable)
# --------------------------------------------------

def write_stats(rendered, skipped, seconds, stopped_early):
    stats = {
        "engine": ENGINE_NAME,
        "samples": SAMPLES,
        "resolution_percent": SCALE_PERCENT,
        "output_width": int(WIDTH * SCALE_PERCENT / 100),
        "output_height": int(HEIGHT * SCALE_PERCENT / 100),
        "total_frames": TOTAL_FRAMES,
        "rendered_this_run": rendered,
        "skipped_existing": skipped,
        "render_seconds": round(seconds, 1),
        "stopped_early": stopped_early,
    }

    try:
        stats_path = OUTPUT_DIR.parent / "blender_stats.json"
        with open(stats_path, "w", encoding="utf-8") as file:
            json.dump(stats, file, indent=2)
    except Exception as error:
        print("Could not write render stats:", error, flush=True)


BUDGET_SECONDS = 0.0
try:
    BUDGET_SECONDS = float(os.environ.get("RENDER_BUDGET_SEC", "0") or 0)
except ValueError:
    BUDGET_SECONDS = 0.0

print("===================================", flush=True)
print("ANIMAL STORIES SCENE READY", flush=True)
print("Blender:", bpy.app.version_string, flush=True)
print("Engine:", scene.render.engine, flush=True)
print("Samples:", SAMPLES, flush=True)
print("FPS:", FPS, flush=True)
print(
    "Resolution:", WIDTH, "x", HEIGHT,
    "at", SCALE_PERCENT, "percent", flush=True
)
print("Frames:", TOTAL_FRAMES, flush=True)
print("Scenes:", len(SCENES), flush=True)
print("Existing frames are skipped (resume enabled)", flush=True)
print("No background music", flush=True)
print("Rendering frames to:", OUTPUT_DIR, flush=True)
print("===================================", flush=True)

TEMP_BASE = OUTPUT_DIR / "_tmp_render"
TEMP_FILE = OUTPUT_DIR / "_tmp_render.png"

if TEMP_FILE.exists():
    TEMP_FILE.unlink()

started = time.time()
rendered = 0
skipped = 0
stopped_early = False

for frame in range(1, TOTAL_FRAMES + 1):
    target = OUTPUT_DIR / f"frame_{frame:05d}.png"

    if target.exists() and target.stat().st_size > 0:
        skipped += 1
        continue

    if BUDGET_SECONDS and (time.time() - started) > BUDGET_SECONDS:
        stopped_early = True
        print(
            f"Time budget of {BUDGET_SECONDS:.0f}s reached. "
            f"Stopping cleanly at frame {frame}.",
            flush=True
        )
        break

    scene.frame_set(frame)
    scene.render.filepath = str(TEMP_BASE)
    bpy.ops.render.render(write_still=True)

    if not TEMP_FILE.exists():
        raise RuntimeError(f"Blender did not write frame {frame}")

    os.replace(str(TEMP_FILE), str(target))
    rendered += 1

    if rendered == 1 or rendered % 10 == 0:
        elapsed = time.time() - started
        per_frame = elapsed / rendered
        remaining = TOTAL_FRAMES - skipped - rendered
        eta_minutes = per_frame * remaining / 60

        print(
            f"Frame {frame}/{TOTAL_FRAMES} | "
            f"rendered {rendered}, skipped {skipped} | "
            f"{per_frame:.1f}s per frame | "
            f"about {eta_minutes:.0f} min left",
            flush=True
        )

total_seconds = time.time() - started
write_stats(rendered, skipped, total_seconds, stopped_early)

print(
    f"Render finished: {rendered} new frames, "
    f"{skipped} reused, {total_seconds / 60:.1f} min.",
    flush=True
)
