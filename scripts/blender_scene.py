#!/usr/bin/env python3
"""Animal Stories procedural 3D scene builder - Blender 4.2+.
Keeps the pipeline contract: timeline.json + frames_dir -> frame_00001.png...
CPU-friendly, original stylized animal-village look. No background music.
"""
import bpy, sys, json, math, os, time, random
from pathlib import Path
from mathutils import Vector

random.seed(19)
args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else sys.argv[1:]
if len(args) < 2:
    raise RuntimeError("Usage: blender -b --python blender_scene.py -- timeline.json frames_dir")
TIMELINE_PATH, OUT = Path(args[0]), Path(args[1])
OUT.mkdir(parents=True, exist_ok=True)
with TIMELINE_PATH.open(encoding="utf-8") as f:
    T = json.load(f)

FPS = int(T.get("fps", T.get("render_fps", 12)))
WIDTH, HEIGHT = int(T.get("width",1280)), int(T.get("height",720))
SCALE = max(10,min(100,int(T.get("scale",100))))
SAMPLES = max(1,int(T.get("samples",6)))
ENGINE = str(T.get("engine","eevee")).lower()
SCENES = T.get("scenes",[])
TOTAL = int(T.get("total_frames",0))
if not SCENES: raise RuntimeError("No scenes found in timeline.")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
if ENGINE == "cycles":
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = SAMPLES
elif ENGINE == "workbench":
    scene.render.engine = "BLENDER_WORKBENCH"
else:
    try: scene.render.engine = "BLENDER_EEVEE_NEXT"
    except Exception: scene.render.engine = "BLENDER_EEVEE"
    try: scene.eevee.taa_render_samples = SAMPLES
    except Exception: pass
scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
scene.render.resolution_percentage = SCALE
scene.render.fps = FPS
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.film_transparent = False
try: scene.view_settings.view_transform = "AgX"
except Exception: pass

def mat(name, color, rough=0.78, metallic=0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    if p:
        p.inputs["Base Color"].default_value=(*color,1)
        p.inputs["Roughness"].default_value=rough
        p.inputs["Metallic"].default_value=metallic
    return m

M={
 "grass":mat("Meadow grass",(0.16,.34,.12)), "road":mat("Warm village path",(.34,.29,.23)),
 "wood":mat("Honey wood",(.27,.13,.065)), "roof":mat("Terracotta roof",(.48,.14,.09)),
 "white":mat("Warm ivory",(.95,.92,.82)), "black":mat("Eye black",(.012,.009,.008)),
 "gold":mat("Brass gold",(.88,.53,.12),.3,.25), "blue":mat("Window blue",(.12,.36,.62)),
 "leaf":mat("Leaf green",(.08,.32,.10)), "stone":mat("Path stone",(.43,.41,.36))
}
COLORS={"elephant":(.42,.49,.62),"fox":(.86,.30,.08),"penguin":(.12,.18,.27),
"duck":(.94,.75,.13),"rabbit":(.76,.64,.63),"bear":(.43,.23,.11),
"lion":(.78,.49,.13),"frog":(.18,.56,.20),"deer":(.57,.34,.17),
"mouse":(.58,.49,.53),"wolf":(.40,.43,.49),"cat":(.70,.54,.39)}

def sphere(name, loc, scale, material, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale; o.data.materials.append(material)
    for p in o.data.polygons: p.use_smooth=True
    if parent: o.parent=parent
    return o

def cube(name, loc, dims, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material); return o

def cone(name, loc, radius, depth, material, parent=None):
    bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=radius, radius2=0, depth=depth, location=loc)
    o=bpy.context.object; o.name=name; o.data.materials.append(material)
    if parent: o.parent=parent
    return o

def cylinder(name, loc, radius, depth, material):
    bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=radius,depth=depth,location=loc)
    o=bpy.context.object; o.name=name; o.data.materials.append(material); return odef build_house(x,y,color):
    wall=mat("House plaster "+str(x),color)
    cube("Village cottage",(x,y,1.15),(3.1,2.5,2.3),wall)
    cone("Cottage roof",(x,y,2.85),2.25,1.45,M["roof"])
    cube("Cottage door",(x,y-1.28,.72),(.65,.12,1.44),M["wood"])
    for dx in (-.9,.9):
        cube("Blue cottage window",(x+dx,y-1.3,1.55),(.55,.1,.55),M["blue"])
        cube("Window crossbar",(x+dx,y-1.37,1.55),(.06,.04,.55),M["white"])
        cube("Window crossbar",(x+dx,y-1.37,1.55),(.55,.04,.06),M["white"])

def build_tree(x,y):
    cylinder("Tree trunk",(x,y,1),.22,2,M["wood"])
    sphere("Tree crown lower",(x,y,2.1),(.95,.9,1.0),M["leaf"])
    sphere("Tree crown upper",(x-.35,y,2.7),(.65,.65,.7),M["leaf"])

def build_village():
    cube("Wide meadow",(0,0,-.35),(200,200,.5),M["grass"])
    cube("Village dirt road",(0,0,-.06),(100,5,.12),M["road"])
    build_house(-8,7,(.78,.55,.35)); build_house(0,8,(.76,.65,.4)); build_house(8,7,(.75,.43,.34))
    for x,y in [(-13,2),(-11,-5),(12,3),(14,-5),(-17,8),(18,8)]:
        build_tree(x,y)
    # Market stall and village furniture
    awning=mat("Market canopy red",(0.78,.22,.12))
    for x in (-2,2): cylinder("Stall support",(x,-5.2,1.35),.08,2.7,M["wood"])
    cube("Market counter",(0,-5.2,.8),(4.3,1,.25),M["wood"])
    cube("Market canopy",(0,-5.2,2.75),(4.8,1.35,.18),awning)
    for x in (-1.3,0,1.3): sphere("Market fruit",(x,-5.65,1.05),(.22,.22,.2),M["gold"])
    for x in (-7,7):
        cube("Village bench",(x,-4.3,.65),(2,.5,.18),M["wood"])
        for dx in (-.7,.7): cube("Bench leg",(x+dx,-4.3,.32),(.13,.13,.65),M["wood"])
    for x in (-10,0,10):
        cylinder("Lantern post",(x,-1.5,1.5),.07,3,M["wood"])
        cube("Golden lantern",(x,-1.5,3.1),(.4,.4,.5),M["gold"])
    for i in range(11): sphere("Stepping stone",(-5+i,-.8,-.02),(.4,.27,.07),M["stone"])
    flowers=[mat("Coral flower",(.9,.2,.24)),mat("Yellow flower",(1,.7,.1)),mat("Purple flower",(.48,.25,.78))]
    for i,x in enumerate((-15,-12,11,15)):
        for j in range(3):
            xx=x+j*.35; yy=-7+(j%2)*.4
            cylinder("Flower stem",(xx,yy,.17),.025,.34,M["leaf"])
            sphere("Flower head",(xx,yy,.36),(.12,.12,.1),flowers[(i+j)%3])
    cube("Village notice board",(5,-3,1.5),(2,.15,1.5),M["wood"])
    cylinder("Bell stand",(-4,-2,1.5),.12,3,M["wood"])
    sphere("Village bell",(-4,-2,3.1),(.42,.4,.42),M["gold"])

build_village()

def make_character(name,species,x,y):
    species=str(species).lower(); fur=mat(name+" fur",COLORS.get(species,(.6,.4,.3)))
    cloth=mat(name+" tunic",(.12,.35,.72))
    root=bpy.data.objects.new(name+"_Root",None); bpy.context.collection.objects.link(root); root.location=(x,y,0)
    sphere(name+"_Body",(0,0,1),(.55,.42,.72),fur,root)
    sphere(name+"_Tunic",(0,-.025,1),(.57,.44,.47),cloth,root)
    head=bpy.data.objects.new(name+"_Head",None); bpy.context.collection.objects.link(head); head.parent=root; head.location=(0,0,1.88)
    sphere(name+"_HeadShape",(0,0,0),(.66,.54,.61),fur,head)
    if species=="lion":
        mane=mat(name+" mane",(.47,.22,.055))
        sphere(name+"_Mane",(0,.035,.02),(.88,.6,.82),mane,head)
        sphere(name+"_Face",(0,-.42,.02),(.51,.25,.47),fur,head)
    if species=="elephant":
        for side in (-1,1): sphere(name+"_Ear",(side*.65,0,.02),(.43,.18,.62),fur,head)
        trunk=sphere(name+"_Trunk",(0,-.48,-.34),(.19,.2,.62),fur,head); trunk.rotation_euler.x=math.radians(-20)
        sphere(name+"_TuskL",(-.2,-.54,-.4),(.07,.16,.2),M["white"],head)
        sphere(name+"_TuskR",(.2,-.54,-.4),(.07,.16,.2),M["white"],head)
    elif species in ("rabbit","fox","cat","wolf","deer"):
        for side in (-1,1):
            ear=cone(name+"_Ear",(side*.38,0,.68),.22,.82,fur,head); ear.rotation_euler.y=side*math.radians(10)
            if species=="rabbit":
                sphere(name+"_InnerEar",(side*.38,-.13,.68),(.1,.05,.31),mat(name+" pink",(.9,.42,.48)),head)
    elif species=="bear":
        for side in (-1,1): sphere(name+"_RoundEar",(side*.52,0,.47),(.22,.18,.23),fur,head)
    elif species=="penguin":
        sphere(name+"_WhiteChest",(0,-.4,-.1),(.43,.15,.48),M["white"],head)
        cone(name+"_Beak",(0,-.62,-.18),.18,.3,M["gold"],head)
    elif species=="duck":
        sphere(name+"_Beak",(0,-.61,-.22),(.32,.18,.14),M["gold"],head)
    if species in ("fox","wolf","cat","bear","lion","mouse","deer"):
        sphere(name+"_Muzzle",(0,-.52,-.22),(.32,.2,.22),fur,head)
        sphere(name+"_Nose",(0,-.7,-.16),(.09,.07,.07),M["black"],head)
    eyes=[]
    for side in (-1,1):
        sphere(name+"_EyeWhite",(side*.25,-.49,.13),(.11,.075,.13),M["white"],head)
        eyes.append(sphere(name+"_Eye",(side*.25,-.555,.13),(.05,.04,.08),M["black"],head))
        sphere(name+"_Brow",(side*.25,-.52,.34),(.15,.045,.05),fur,head)
    jaw=bpy.data.objects.new(name+"_Jaw",None); bpy.context.collection.objects.link(jaw); jaw.parent=head; jaw.location=(0,-.4,-.37)
    sphere(name+"_Mouth",(0,-.03,0),(.23,.07,.1),M["black"],jaw)
    arms=[]; legs=[]
    for side in (-1,1):
        arms.append(sphere(name+"_Arm",(side*.63,0,1.05),(.17,.18,.45),fur,root))
        legs.append(sphere(name+"_Leg",(side*.24,0,.35),(.2,.23,.36),fur,root))
        sphere(name+"_Foot",(side*.24,-.12,.12),(.25,.32,.13),fur,root)
    if species in ("fox","cat","wolf"):
        tail=sphere(name+"_Tail",(0,.42,.55),(.23,.7,.23),fur,root); tail.rotation_euler.x=math.radians(28)
        if species=="fox": sphere(name+"_TailTip",(0,.88,.72),(.24,.25,.24),M["white"],root)
    return {"name":name,"species":species,"root":root,"head":head,"jaw":jaw,"eyes":eyes,"arms":arms,"legs":legs}

def scene_frames(d):
    a=int(d.get("start_frame",d.get("frame_start",1))); b=int(d.get("end_frame",d.get("frame_end",0)))
    if b<=a: b=a+max(1,int(float(d.get("duration_sec",10))*FPS))
    return a,b

def specs(d):
    ch=d.get("characters",[])
    if isinstance(ch,dict): return [dict(v,name=k) for k,v in ch.items() if isinstance(v,dict)]
    return ch if isinstance(ch,list) else []

def key_visibility(ch,start,end):
    for o in [ch["root"]]+list(ch["root"].children_recursive):
        o.hide_render=True; o.keyframe_insert("hide_render",frame=0)
        o.hide_render=False; o.keyframe_insert("hide_render",frame=start)
        o.hide_render=True; o.keyframe_insert("hide_render",frame=end+1)

def gesture(ch,start,end,action):
    head,arms,root=ch["head"],ch["arms"],ch["root"]
    if action in ("wave","waving","greet","greeting"):
        arm=arms[1]
        vals=[(start,0),(min(end,start+4),-1.0),(min(end,start+8),-.3),(min(end,start+12),-1.0),(end,0)]
        for f,v in vals: arm.rotation_euler.x=v; arm.keyframe_insert("rotation_euler",frame=f)
    elif action in ("nod","nodding"):
        for f,v in [(start,0),(min(end,start+5),.25),(min(end,start+10),-.08),(end,0)]:
            head.rotation_euler.x=v; head.keyframe_insert("rotation_euler",frame=f)
    elif action in ("hop","jump","hopping"):
        for f,v in [(start,0),(min(end,start+4),.65),(min(end,start+8),0),(end,0)]:
            root.location.z=v; root.keyframe_insert("location",frame=f)
    elif action in ("dance","dancing"):
        for f in range(start,end+1,6):
            root.rotation_euler.z=math.sin(f*.15)*.25; root.keyframe_insert("rotation_euler",frame=f)
    elif action in ("swim","idle","standing","stand"):
        passdef animate_character(ch,start,end,action="idle",dialogue=False):
    gesture(ch,start,end,action)
    root=ch["root"]
    for f in range(start,end+1,8):
        if action in ("walk","walking","run","running"):
            phase=(f-start)*.35
            root.location.x=math.sin(phase)*.45
            root.keyframe_insert("location",frame=f)
            for i,leg in enumerate(ch["legs"]):
                leg.rotation_euler.x=math.sin(phase+i*math.pi)*.65
                leg.keyframe_insert("rotation_euler",frame=f)
            for i,arm in enumerate(ch["arms"]):
                arm.rotation_euler.x=math.sin(phase+i*math.pi+math.pi)*.4
                arm.keyframe_insert("rotation_euler",frame=f)
        ch["head"].rotation_euler.z=math.sin(f*.07)*.035
        ch["head"].keyframe_insert("rotation_euler",frame=f)
    if dialogue:
        for f in range(start,end+1,4):
            ch["jaw"].scale.z=.6 if (f//4)%2 else 1.0
            ch["jaw"].keyframe_insert("scale",frame=f)
    for eye in ch["eyes"]:
        for f in range(start,end+1,48):
            eye.scale.z=.01; eye.keyframe_insert("scale",frame=f)
            eye.scale.z=1; eye.keyframe_insert("scale",frame=min(end,f+2))

def setup_camera(start,end):
    bpy.ops.object.camera_add(location=(0,-23,11))
    cam=bpy.context.object; cam.name="Animal Stories Camera"
    direction=Vector((0,0,1.5))-cam.location
    cam.rotation_euler=direction.to_track_quat('-Z','Y').to_euler()
    cam.data.lens=38
    bpy.context.scene.camera=cam
    cam.keyframe_insert("location",frame=start)
    cam.location.x=1.5
    cam.keyframe_insert("location",frame=end)

def setup_lighting():
    world=bpy.context.scene.world
    world.color=(.18,.18,.18)
    world.use_nodes=True
    world.node_tree.nodes["Background"].inputs["Color"].default_value=(.28,.38,.52,1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value=.5
    bpy.ops.object.light_add(type="AREA",location=(-7,-10,14))
    key=bpy.context.object; key.name="Warm sunlight"
    key.data.energy=1800; key.data.shape="DISK"; key.data.size=9
    bpy.ops.object.light_add(type="AREA",location=(8,3,9))
    fill=bpy.context.object; fill.name="Soft village fill"
    fill.data.energy=900; fill.data.size=8
    bpy.ops.object.light_add(type="AREA",location=(0,5,12))
    rim=bpy.context.object; rim.name="Character rim light"
    rim.data.energy=1300; rim.data.size=7

def build_scene(data):
    start,end=scene_frames(data)
    characters=[]
    for i,item in enumerate(specs(data)):
        if not isinstance(item,dict): continue
        name=str(item.get("name",f"Character {i+1}"))
        species=str(item.get("species",item.get("animal","fox"))).lower()
        x=float(item.get("x",(-3+i*3)))
        y=float(item.get("y",-2))
        ch=make_character(name,species,x,y)
        action=str(item.get("action","idle")).lower()
        dialogue=bool(item.get("dialogue",item.get("speaking",False)))
        animate_character(ch,start,end,action,dialogue)
        key_visibility(ch,start,end)
        characters.append(ch)
    if not characters:
        ch=make_character("Rusty","fox",0,-2)
        animate_character(ch,start,end,"wave",True)
        key_visibility(ch,start,end)
        characters.append(ch)
    setup_camera(start,end)
    setup_lighting()
    return start,end,characters

def render_scene():
    scene=bpy.context.scene
    scene.render.resolution_x=1920
    scene.render.resolution_y=1080
    scene.render.resolution_percentage=67
    scene.render.fps=FPS
    scene.render.image_settings.file_format="PNG"
    scene.render.film_transparent=False
    scene.render.engine="CYCLES" if USE_CYCLES else "BLENDER_EEVEE_NEXT"
    if USE_CYCLES:
        scene.cycles.samples=6
        scene.cycles.device="CPU"
    else:
        scene.eevee.taa_render_samples=6
    scene.render.filepath=str(FRAMES_DIR/"frame_")
    scene.frame_start=START_FRAME
    scene.frame_end=END_FRAME
    FRAMES_DIR.mkdir(parents=True,exist_ok=True)
    for frame in range(START_FRAME,END_FRAME+1):
        output=FRAMES_DIR/f"frame_{frame:05d}.png"
        if output.exists():
            continue
        scene.frame_set(frame)
        scene.render.filepath=str(output)
        bpy.ops.render.render(write_still=True)
    stats={"frames":END_FRAME-START_FRAME+1,"resolution":"1920x1080","render_percentage":67,"engine":scene.render.engine,"fps":FPS}
    (FRAMES_DIR/"blender_stats.json").write_text(json.dumps(stats,indent=2))

def main():
    if not TIMELINE_PATH.exists():
        raise FileNotFoundError(f"Timeline file missing: {TIMELINE_PATH}")
    data=json.loads(TIMELINE_PATH.read_text())
    start,end,_=build_scene(data)
    global START_FRAME,END_FRAME
    START_FRAME=int(data.get("start_frame",start))
    END_FRAME=int(data.get("end_frame",end))
    render_scene()

if __name__=="__main__":
    main()