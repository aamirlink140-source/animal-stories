
#!/usr/bin/env python3
"""
Animal Stories - Animated Animal Village Scene Builder
Blender 4.2.3 compatible.
Original animal characters, village environments, walking,
dialogue jaw movement, reactions, gestures and blinking.
No background music.
"""

import bpy
import sys
import json
import math
import random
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

if not SCENES:
    raise RuntimeError("No scenes found in timeline.")

# --------------------------------------------------
# RESET
# --------------------------------------------------

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

scene = bpy.context.scene

try:
    scene.render.engine = "BLENDER_EEVEE_NEXT"
except Exception:
    scene.render.engine = "BLENDER_EEVEE"

try:
    scene.eevee.taa_render_samples = 32
except Exception:
    pass

scene.render.resolution_x = WIDTH
scene.render.resolution_y = HEIGHT
scene.render.resolution_percentage = 100
scene.render.fps = FPS
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.filepath = str(OUTPUT_DIR / "frame_")

try:
    scene.view_settings.view_transform = "AgX"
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
    species = str(species).lower()
    fur = make_material(
        name + " fur",
        SPECIES_COLORS.get(species, (0.6, 0.4, 0.3))
    )
    clothes = make_material(
        name + " clothes",
        (0.12, 0.35, 0.72)
    )

    root = bpy.data.objects.new(name + "_Root", None)
    bpy.context.collection.objects.link(root)
    root.location = (x, y, 0)

    add_sphere(
        name + "_Body",
        (0, 0, 1.0),
        (0.55, 0.42, 0.75),
        fur,
        root
    )

    add_sphere(
        name + "_Clothes",
        (0, -0.02, 1.0),
        (0.57, 0.44, 0.48),
        clothes,
        root
    )

    head = bpy.data.objects.new(name + "_Head", None)
    bpy.context.collection.objects.link(head)
    head.parent = root
    head.location = (0, 0, 1.9)

    add_sphere(
        name + "_HeadShape",
        (0, 0, 0),
        (0.68, 0.55, 0.62),
        fur,
        head
    )

    if species == "elephant":
        for side in (-1, 1):
            add_sphere(
                name + "_Ear",
                (side * 0.65, 0, 0.05),
                (0.43, 0.18, 0.65),
                fur,
                head
            )

        trunk = add_sphere(
            name + "_Trunk",
            (0, -0.48, -0.3),
            (0.2, 0.2, 0.62),
            fur,
            head
        )
        trunk.rotation_euler.x = math.radians(-20)

    elif species in ("rabbit", "fox", "cat", "wolf"):
        for side in (-1, 1):
            ear = add_cone(
                name + "_Ear",
                (side * 0.39, 0, 0.68),
                0.23,
                0.85,
                fur,
                head
            )
            ear.rotation_euler.y = side * math.radians(12)

    elif species == "penguin":
        add_sphere(
            name + "_WhiteChest",
            (0, -0.4, -0.1),
            (0.44, 0.15, 0.48),
            M["white"],
            head
        )

    elif species == "duck":
        add_sphere(
            name + "_Beak",
            (0, -0.6, -0.22),
            (0.32, 0.18, 0.15),
            make_material("Duck beak", (1.0, 0.5, 0.02)),
            head
        )

    eyes = []

    for side in (-1, 1):
        eye = add_sphere(
            name + "_Eye",
            (side * 0.25, -0.49, 0.13),
            (0.105, 0.075, 0.13),
            M["white"],
            head
        )
        eyes.append(eye)

        add_sphere(
            name + "_Pupil",
            (side * 0.25, -0.555, 0.13),
            (0.045, 0.035, 0.075),
            M["black"],
            head
        )

    jaw = bpy.data.objects.new(name + "_Jaw", None)
    bpy.context.collection.objects.link(jaw)
    jaw.parent = head
    jaw.location = (0, -0.4, -0.37)

    add_sphere(
        name + "_Mouth",
        (0, -0.03, 0),
        (0.25, 0.07, 0.12),
        M["black"],
        jaw
    )

    arms = []
    legs = []

    for side in (-1, 1):
        arm = add_sphere(
            name + "_Arm",
            (side * 0.64, 0, 1.1),
            (0.17, 0.18, 0.48),
            fur,
            root
        )
        arms.append(arm)

        leg = add_sphere(
            name + "_Leg",
            (side * 0.25, 0, 0.35),
            (0.20, 0.24, 0.40),
            fur,
            root
        )
        legs.append(leg)

    return {
        "name": name,
        "species": species,
        "root": root,
        "head": head,
        "jaw": jaw,
        "eyes": eyes,
        "arms": arms,
        "legs": legs,
    }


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

def animate_gesture(character, start, end, action):
    head = character["head"]
    arms = character["arms"]
    root = character["root"]

    if action in ("wave", "waving", "greet", "greeting"):
        arm = arms[1]

        for frame, angle in [
            (start, 0),
            (start + 4, -1.1),
            (start + 8, -0.35),
            (start + 12, -1.1),
            (end, 0),
        ]:
            arm.rotation_euler.x = angle
            arm.keyframe_insert(
                "rotation_euler", frame=frame
            )

    elif action in ("nod", "nodding"):
        for frame, angle in [
            (start, 0),
            (start + 5, 0.28),
            (start + 10, -0.1),
            (end, 0),
        ]:
            head.rotation_euler.x = angle
            head.keyframe_insert(
                "rotation_euler", frame=frame
            )

    elif action in ("hop", "jump", "hopping"):
        for frame, height in [
            (start, 0),
            (start + 4, 0.8),
            (start + 8, 0),
            (end, 0),
        ]:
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

    for frame, angle in [
        (start, 0),
        (start + 5, 0.12),
        (start + 10, -0.10),
        (end, 0),
    ]:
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
camera.data.lens = 38
scene.camera = camera
aim_camera(camera, (0, 0, 1.5))

bpy.ops.object.light_add(
    type="AREA",
    location=(0, -8, 14)
)
key_light = bpy.context.object
key_light.name = "Soft sunlight"
key_light.data.energy = 1800
key_light.data.shape = "DISK"
key_light.data.size = 10

bpy.ops.object.light_add(
    type="AREA",
    location=(8, 5, 8)
)
fill_light = bpy.context.object
fill_light.name = "Village fill light"
fill_light.data.energy = 900
fill_light.data.size = 8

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
            for point in curve.keyframe_points:
                point.interpolation = "BEZIER"
    except Exception:
        # Blender 4.2 layered actions may not expose fcurves.
        # Keep their default interpolation.
        pass

# --------------------------------------------------
# RENDER
# --------------------------------------------------

scene.render.filepath = str(
    OUTPUT_DIR / "frame_"
)

print("===================================")
print("ANIMAL STORIES SCENE READY")
print("Blender:", bpy.app.version_string)
print("FPS:", FPS)
print("Resolution:", WIDTH, "x", HEIGHT)
print("Frames:", TOTAL_FRAMES)
print("Scenes:", len(SCENES))
print("Walking destination movement enabled")
print("Dialogue jaw animation enabled")
print("Character reactions enabled")
print("No background music")
print("Rendering frames to:", OUTPUT_DIR)
print("===================================")

bpy.ops.render.render(animation=True)
